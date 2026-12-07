"""Athena.exe: double-click to open Athena. No command windows.

Built from this file by Athena herself (Settings → Privacy & system → Desktop app, or make-athena-exe.bat) with PyInstaller. It lives in
the Athena folder and just starts Athena's desktop app from there; the first time, it runs the normal setup.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
if not (HERE / "athena").is_dir() and (HERE.parent / "athena").is_dir():
    HERE = HERE.parent  # run from launcher/ while testing
NO_WINDOW = 0x08000000
DETACHED = 0x00000008


def main() -> None:
    venv = HERE / ".venv" / "Scripts"
    if not (HERE / ".venv" / "athena-ready").exists() or not (venv / "pythonw.exe").exists():
        # First time: the normal setup (shows its progress), which then opens Athena
        subprocess.Popen(["cmd", "/c", "start", "Athena AI setup", "cmd", "/c", str(HERE / "start.bat")], cwd=HERE)
        return
    # Reuse the same setup; show progress if core/voice requirements changed or setup failed.
    try:
        import hashlib
        version = subprocess.check_output([str(venv / "python.exe"), "-c",
            "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
            cwd=HERE, creationflags=NO_WINDOW, text=True).strip()
        def current(stamp, names):
            digest = hashlib.sha256(version.encode())
            for name in names:
                digest.update((HERE / name).read_bytes())
            return (HERE / ".venv" / stamp).read_text(encoding="utf-8").strip() == digest.hexdigest()
        ready = current("athena-core-v2", ["requirements.txt"]) and current(
            "athena-voice-v2", ["requirements.txt", "requirements-voice.txt"])
    except (OSError, subprocess.SubprocessError):
        ready = False
    if not ready:
        subprocess.Popen(["cmd", "/c", "start", "Athena AI setup", "cmd", "/c",
                          str(HERE / "start.bat"), "--desktop"], cwd=HERE)
        return
    subprocess.Popen([str(venv / "pythonw.exe"), "-m", "athena", "--desktop"], cwd=HERE,
                     creationflags=NO_WINDOW | DETACHED)


if __name__ == "__main__":
    main()
