"""Start the optional local voice pack on demand, then release it when idle."""
import atexit
import base64
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
from .store import ROOT

PACK = ROOT / "models" / "pocket-voice"
VOICES = {"pocket_eve":"Eve — Pocket TTS (US)", "pocket_jane":"Jane — Pocket TTS (US)", "pocket_mary":"Mary — Pocket TTS (US)"}
_lock = threading.RLock()
_proc = None
_lines = None
_idle = None

def executable():
    return PACK / "venv" / ("Scripts/python.exe" if sys.platform.startswith("win") else "bin/python")

def available():
    try:
        return executable().exists() and (PACK / "ready").read_text(encoding="utf-8").strip()=="4.0.1"
    except OSError:
        return False

def _stop():
    global _proc, _lines, _idle
    with _lock:
        if _idle:
            _idle.cancel()
            _idle = None
        if _proc:
            try:
                _proc.terminate()
                _proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                try: _proc.kill()
                except OSError: pass
            _proc = None
            _lines = None

atexit.register(_stop)

def _start():
    global _proc, _lines
    if _proc is not None and _proc.poll() is None:
        return
    if not available():
        raise RuntimeError("The free voice pack is not ready. Run Athena's normal setup or update.")
    env = dict(os.environ, HF_HUB_OFFLINE="1", HF_HOME=str(PACK/"hf"))
    p = subprocess.Popen([str(executable()), "-u", str(ROOT/"athena"/"pocket_worker.py")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        encoding="utf-8", env=env, cwd=ROOT, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    lines = queue.Queue()
    def reader():
        try:
            for line in p.stdout:
                lines.put(line)
        finally:
            lines.put(None)
    threading.Thread(target=reader,daemon=True).start()
    _proc, _lines = p, lines

def synthesize(text, voice):
    global _idle
    if voice not in VOICES:
        raise ValueError("Unsupported Pocket voice")
    with _lock:
        if _idle:
            _idle.cancel()
            _idle = None
        try:
            _start()
            _proc.stdin.write(json.dumps({"text":text[:2000],"voice":voice.removeprefix("pocket_")})+"\n")
            _proc.stdin.flush()
            line = _lines.get(timeout=100)
            if line is None:
                raise RuntimeError("Pocket voice worker stopped. Restart Athena; normal setup can repair the pack.")
            reply = json.loads(line)
            if "audio" not in reply:
                raise RuntimeError(reply.get("error","Voice synthesis failed"))
            return base64.b64decode(reply["audio"], validate=True)
        except Exception:
            _stop()
            raise
        finally:
            if _proc is not None:
                def expire():
                    with _lock:
                        if _idle is threading.current_thread():
                            _stop()
                _idle = threading.Timer(60, expire)
                _idle.daemon = True
                _idle.start()
