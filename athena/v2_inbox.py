"""Opt-in local Outlook metadata reader. Never sends mail, downloads bodies or starts Outlook."""
from __future__ import annotations
import sys
import time
import threading
from datetime import datetime,timedelta
from . import store,events
_lock=threading.Lock()
_stop=threading.Event()
_refresh=threading.Event()
_thread=None
_state={"status":"Not connected","mail":[],"agenda":[],"checked":None}
_seen=None
on_notice=None

def snapshot():
    enabled=bool(store.get_settings().get("custom_v2_outlook_read",False))
    with _lock:
        return {"enabled":enabled,**(_state if enabled else {"status":"Not connected","mail":[],"agenda":[],"checked":None})}

def request_refresh():
    _refresh.set()

def _read():
    if not sys.platform.startswith("win"):
        raise RuntimeError("Classic Outlook integration is Windows-only")
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        app=win32com.client.GetActiveObject("Outlook.Application")
        ns=app.GetNamespace("MAPI")
        items=ns.GetDefaultFolder(6).Items.Restrict("[Unread] = True")
        items.Sort("[ReceivedTime]",True)
        mail=[]
        for i,item in enumerate(items):
            if i>=20:break
            if getattr(item,"Class",0)!=43:continue
            mail.append({"id":str(item.EntryID),"subject":str(item.Subject or "(No subject)")[:200],"sender":str(item.SenderName or "")[:120],"received":str(item.ReceivedTime)})
        calendar=ns.GetDefaultFolder(9).Items
        calendar.Sort("[Start]")
        calendar.IncludeRecurrences=True
        now=datetime.now()
        end=now+timedelta(days=7)
        fmt="%m/%d/%Y %I:%M %p"
        upcoming=calendar.Restrict("[Start] >= '"+now.strftime(fmt)+"' AND [Start] <= '"+end.strftime(fmt)+"'")
        agenda=[]
        for i,item in enumerate(upcoming):
            if i>=30:break
            agenda.append({"title":str(item.Subject or "(Untitled event)")[:200],"when":str(item.Start)})
        return mail,agenda
    finally:
        pythoncom.CoUninitialize()

def poll():
    global _state,_seen
    if not store.get_settings().get("custom_v2_outlook_read",False):
        with _lock:
            _state={"status":"Not connected","mail":[],"agenda":[],"checked":None}
            _seen=None
        return
    from . import v2_voice
    if v2_voice.protected():
        with _lock:_state={**_state,"status":"Checks paused by GameGuard"}
        return
    try:
        mail,agenda=_read()
    except Exception:
        with _lock:_state={"status":"Classic Outlook unavailable. Open the installed classic Outlook app with your account signed in.","mail":[],"agenda":[],"checked":None}
        return
    if not store.get_settings().get("custom_v2_outlook_read",False):return
    ids={m["id"] for m in mail}
    with _lock:
        new=len(ids-_seen) if _seen is not None else 0
        _seen=ids
        _state={"status":"Connected · classic Outlook","mail":[{k:v for k,v in m.items() if k!="id"} for m in mail],"agenda":agenda,"checked":time.time()}
    if new:
        events.publish("alert",category="email",text=f"{new} new unread email(s). Open Echo to review.",quiet=True,speak=False)
        if on_notice:
            try:on_notice(new)
            except Exception:pass

def _loop():
    while not _stop.is_set():
        _refresh.clear()
        try:poll()
        except Exception:pass
        _refresh.wait(300)

def start():
    global _thread
    if _thread and _thread.is_alive():return
    _stop.clear()
    _thread=threading.Thread(target=_loop,name="athena-echo-inbox",daemon=True)
    _thread.start()

def stop():
    _stop.set()
    _refresh.set()
