"""Single Windows setup: core dependencies, offline voice, then the normal launcher.

Run with Athena's own virtual-environment Python. Stamps are written only after
successful setup. Unchanged requirements do not invoke pip or download models again.
"""
from pathlib import Path
import hashlib
import subprocess
import sys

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
        print("Preparing dedicated Hey Athena keyword model...", flush=True)
        try:
            run("-c", "from athena.wake_keyword import install; install()")
        except subprocess.CalledProcessError:
            print("Dedicated wake model unavailable; using offline fallback. Run install-voice.bat to retry.", flush=True)
        print("Preparing Athena's natural voice...", flush=True)
        run("-c", "from athena.tts import download; download()")
        # Check both voice imports and assets before marking installation complete.
        run("-c", "from athena import speech, tts, wake; assert speech.available() and tts.available() and wake.available()")
        stamp(voice_stamp, voice)
    # Independent controller environment; no second model or always-on service.
    from athena import noca_runtime
    noca_runtime.install(repair="--repair-noca" in sys.argv)
    print("Athena setup is ready.", flush=True)

if __name__ == "__main__":
    try:
        # Old running updater may still call this retired setup mode once.
        if "--pocket-only" not in sys.argv:
            install(voice_only="--repair-voice" in sys.argv)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"Athena setup could not finish: {exc}", file=sys.stderr)
        print("Check your connection and disk space, then run start.bat again.", file=sys.stderr)
        sys.exit(1)
