"""Local application context. No window titles, screenshots, keystrokes, or app content."""
from __future__ import annotations

from .v2_policy import process_name

OFFICE = {"winword","powerpnt","excel","onenote","soffice","libreoffice"}
DEVELOPER = {"code","code - insiders","devenv","pycharm64","idea64","webstorm64","rider64","cursor","zed","notepad++"}
BROWSERS = {"chrome","msedge","firefox","brave","opera","vivaldi","arc"}
# Known games supplement fullscreen and the user's custom executable list.
GAMES = {"cyberpunk2077","bf6","bf2042","cod","blackops7","helldivers2","rocketleague",
         "forzahorizon5","forzahorizon6","spacemarine2","vrchat","rdr2","gta5","minecraft.windows","fortniteclient-win64-shipping"}

def classify(foreground, idle, gaming=False, discord=False):
    if gaming: return "gaming"
    if discord: return "quiet"
    if idle is not None and idle >= 300: return "autonomous"
    name=process_name(foreground)
    if name in OFFICE: return "productivity"
    if name in DEVELOPER: return "developer"
    if name in BROWSERS: return "assistant"
    return "assistant"

class Transition:
    """Protect immediately; only leave protected modes after a stable observation."""
    def __init__(self):
        self.mode="assistant"
        self.pending=None
        self.since=0.0
    def update(self, candidate, now):
        if candidate in ("gaming","quiet") or candidate==self.mode:
            self.mode=candidate; self.pending=None
        elif self.pending!=candidate:
            self.pending=candidate; self.since=now
        elif now-self.since >= (15 if self.mode in ("gaming","quiet") else 6):
            self.mode=candidate; self.pending=None
        return self.mode

def observe():
    import sys
    if not sys.platform.startswith("win"):
        return "",None
    import ctypes
    from ctypes import wintypes
    import psutil
    user=ctypes.windll.user32
    # HWND is pointer-sized on 64-bit Windows.
    user.GetForegroundWindow.restype=wintypes.HWND
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    pid=wintypes.DWORD()
    foreground=""
    try:
        hwnd=user.GetForegroundWindow()
        if hwnd:
            user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            if pid.value:
                foreground=psutil.Process(pid.value).name()
    except (OSError,psutil.Error):
        pass
    class LastInput(ctypes.Structure):
        _fields_=[("cbSize",wintypes.UINT),("dwTime",wintypes.DWORD)]
    info=LastInput()
    info.cbSize=ctypes.sizeof(info)
    idle=None
    try:
        if user.GetLastInputInfo(ctypes.byref(info)):
            tick=ctypes.windll.kernel32.GetTickCount() & 0xffffffff
            idle=((tick-info.dwTime)&0xffffffff)/1000
    except OSError:
        pass
    return foreground,idle
