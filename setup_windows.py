"""Single Windows setup: core dependencies, offline voice, then the normal launcher.

Run with Athena's own virtual-environment Python. Stamps are written only after
successful setup. Unchanged requirements do not invoke pip or download models again.
"""
from pathlib import Path
import hashlib
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"

def fingerprint(*names):
    digest = hashlib.sha256()
    digest.update(f"{sys.version_info.major}.{sys.version_info.minor}".encode())
    for name in names:
        digest.update((ROOT / name).read_bytes())
    return digest.hexdigest()

def matches(path, expected):
    try:
        return path.read_text(encoding="utf-8").strip() == expected
    except OSError:
        return False

def stamp(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(value + "\n", encoding="utf-8")
    temporary.replace(path)

def run(*args):
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)

def install_pocket(force=False):
    """Prepare the free voice pack once. A failure must not prevent Athena starting."""
    pack = ROOT / "models" / "pocket-voice"
    py = pack / "venv" / ("Scripts/python.exe" if sys.platform.startswith("win") else "bin/python")
    ready = pack / "ready"
    attempt = pack / "last-attempt"
    if py.exists() and matches(ready, "4.0.1"):
        return True
    if not force:
        try:
            if time.time() - attempt.stat().st_mtime < 1800:
                return False
        except OSError:
            pass
    try:
        pack.mkdir(parents=True, exist_ok=True)
        attempt.touch()
        ready.unlink(missing_ok=True)
        print("Preparing Athena's free local female voice pack...", flush=True)
        if not py.exists():
            run("-m", "venv", str(pack / "venv"))
        def pocket(*args):
            subprocess.run([str(py), *args], cwd=ROOT, check=True, timeout=900)
        pocket("-m", "pip", "install", "torch", "--index-url", "https://download.pytorch.org/whl/cpu")
        pocket("-m", "pip", "install", "pocket-tts==4.0.1")
        pocket(str(ROOT / "athena" / "pocket_worker.py"), "--prepare")
        # Confirm the worker wrote its readiness marker after generating all three previews.
        if not matches(ready, "4.0.1"):
            raise OSError("Voice smoke test did not finish")
        print("Free Pocket voices are ready.", flush=True)
        return True
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Pocket voice setup incomplete: {exc}. Heart and Nicole remain available.", file=sys.stderr, flush=True)
        return False

def install(voice_only=False):
    core = fingerprint("requirements.txt")
    voice = fingerprint("requirements.txt", "requirements-voice.txt")
    core_stamp = VENV / "athena-core-v2"
    voice_stamp = VENV / "athena-voice-v2"
    if not matches(core_stamp, core):
        print("Installing Athena's core and Studio dependencies...", flush=True)
        run("-m", "pip", "install", "-r", "requirements.txt")
        stamp(core_stamp, core)
    stamp(VENV / "athena-ready", "ok")
    if voice_only or not matches(voice_stamp, voice):
        print("Installing offline voice and wake-word support...", flush=True)
        run("-m", "pip", "install", "-r", "requirements-voice.txt")
        print("Preparing English speech recognition and wake-word models...", flush=True)
        # Download separately so only one speech model is resident at a time.
        for model in ("base.en", "tiny.en"):
            run("-c", "from athena.speech import preload; import sys; preload(sys.argv[1])", model)
        print("Preparing Athena's natural voice...", flush=True)
        run("-c", "from athena.tts import download; download()")
        # Check both voice imports and assets before marking installation complete.
        run("-c", "from athena import speech, tts, wake; assert speech.available() and tts.available() and wake.available()")
        stamp(voice_stamp, voice)
    install_pocket(force=voice_only)
    print("Athena setup is ready.", flush=True)

if __name__ == "__main__":
    try:
        if "--pocket-only" in sys.argv:
            install_pocket(force="--repair-voice" in sys.argv)
        else:
            install(voice_only="--repair-voice" in sys.argv)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Athena setup could not finish: {exc}", file=sys.stderr)
        print("Check your connection and disk space, then run start.bat again.", file=sys.stderr)
        sys.exit(1)
