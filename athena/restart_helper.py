"""Restart the Athena backend after the previous process has actually exited."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path


def wait_for_exit(pid: int, timeout: float = 30.0) -> bool:
    if sys.platform.startswith("win"):
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not handle:
            return ctypes.get_last_error() == 87  # PID no longer exists
        try:
            return kernel.WaitForSingleObject(handle, int(timeout * 1000)) == 0
        finally:
            kernel.CloseHandle(handle)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        time.sleep(.15)
    return False


def main():
    pid, *cmd = sys.argv[1:]
    if not cmd or not wait_for_exit(int(pid)):
        return 1
    kwargs = {}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = (subprocess.CREATE_NEW_CONSOLE if Path(cmd[0]).name.lower() == "python.exe"
                                   else subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS)
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(cmd, cwd=Path(__file__).resolve().parent.parent, **kwargs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
