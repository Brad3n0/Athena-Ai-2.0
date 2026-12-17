"""Opt-in local Outlook metadata reader. Never sends mail, downloads bodies or starts Outlook."""
from __future__ import annotations
import sys
import os
from pathlib import Path
import re
import time
import threading
from datetime import datetime,timedelta
from . import store,events,v2_gmail,v2_oauth
_lock=threading.Lock()
_stop=threading.Event()
_refresh=threading.Event()
_thread=None
_state={"status":"Not connected","mail":[],"agenda":[],"checked":None}
_seen=None
on_notice=None

def snapshot():
    settings=store.get_settings()
    outlook_enabled=bool(settings.get("custom_v2_outlook_read",False))
    gmail_accounts=v2_gmail.accounts()
    oauth = v2_oauth.snapshot()
    enabled=outlook_enabled or bool(gmail_accounts) or bool(oauth["accounts"])
    with _lock:
        return {"enabled":enabled, "outlook_enabled":outlook_enabled, "gmail_accounts":gmail_accounts, "oauth":oauth,"all_accounts":bool(settings.get("custom_v2_outlook_all_accounts",False)),
                "watch":str(settings.get("custom_v2_outlook_watch",""))[:500],
                **(_state if enabled else {"status":"Not connected","mail":[],"agenda":[],"checked":None,"accounts":[]})}

def request_refresh(*, reset=False):
    global _state,_seen
    if reset:
        with _lock:
            _state={"status":"Checking connections…","mail":[],"agenda":[],"checked":None,"accounts":[]}
            _seen=None
    _refresh.set()


def open_classic_outlook():
    """Open only a locally installed, known classic Outlook executable for user sign-in."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("Classic Outlook is supported on Windows only.")
    import winreg
    candidates = []
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\OUTLOOK.EXE",
                                    0, winreg.KEY_READ | view) as key:
                    value = winreg.QueryValue(key, None)
                    candidates.append(Path(str(value).strip('"')))
            except OSError:
                pass
    for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        candidates.extend((Path(root) / "Microsoft Office" / "root" / "Office16" / "OUTLOOK.EXE",
                           Path(root) / "Microsoft Office" / "Office16" / "OUTLOOK.EXE"))
    for candidate in candidates:
        if candidate.name.lower() == "outlook.exe" and candidate.is_file():
            os.startfile(str(candidate))
            return
    raise RuntimeError("Classic Outlook is not installed. Direct personal Gmail is available in Echo, or install classic Outlook for school or Microsoft 365 accounts.")

def _read():
    if not sys.platform.startswith("win"):
        raise RuntimeError("Classic Outlook integration is Windows-only")
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        app=win32com.client.GetActiveObject("Outlook.Application")
        ns=app.GetNamespace("MAPI")
        all_accounts=store.get_settings().get("custom_v2_outlook_all_accounts",False)
        if all_accounts:
            folders=[]
            # Outlook owns authentication. Only stores attached to the signed-in profile are read.
            for account in ns.Accounts:
                try:
                    delivery=account.DeliveryStore
                    if delivery is None:continue
                    label=str(account.SmtpAddress or account.DisplayName or "Outlook")[:160]
                    folders.append((label,delivery.GetDefaultFolder(6),delivery))
                except Exception:
                    continue
            if not folders:
                raise RuntimeError("No accessible Outlook mailboxes")
        else:
            folders=[("Default Outlook",ns.GetDefaultFolder(6),None)]
        mail=[];agenda=[];accounts=[]
        now=datetime.now()
        end=now+timedelta(days=7)
        fmt="%m/%d/%Y %I:%M %p"
        for label,inbox,delivery in folders[:20]:
            try:
                items=inbox.Items.Restrict("[Unread] = True")
                items.Sort("[ReceivedTime]",True)
                accounts.append(label)
                for i,item in enumerate(items):
                    if i>=20:break
                    if getattr(item,"Class",0)!=43:continue
                    mail.append({"id":label+":"+str(item.EntryID),"account":label,"subject":str(item.Subject or "(No subject)")[:200],"sender":str(item.SenderName or "")[:120],"received":str(item.ReceivedTime)})
            except Exception:
                continue
            try:
                calendar=(delivery.GetDefaultFolder(9) if delivery is not None else ns.GetDefaultFolder(9)).Items
                calendar.Sort("[Start]")
                calendar.IncludeRecurrences=True
                upcoming=calendar.Restrict("[Start] >= '"+now.strftime(fmt)+"' AND [Start] <= '"+end.strftime(fmt)+"'")
                for i,item in enumerate(upcoming):
                    if i>=30:break
                    agenda.append({"account":label,"title":str(item.Subject or "(Untitled event)")[:200],"when":str(item.Start)})
            except Exception:
                # Some personal mail providers do not expose an Outlook calendar.
                continue
        if not accounts:
            raise RuntimeError("No accessible Outlook inboxes")
        return mail,agenda,accounts
    finally:
        pythoncom.CoUninitialize()

def poll():
    global _state,_seen
    settings=store.get_settings()
    gmail_accounts=v2_gmail.accounts()
    oauth_accounts=v2_oauth.snapshot()["accounts"]
    outlook_enabled=bool(settings.get("custom_v2_outlook_read",False))
    if not outlook_enabled and not gmail_accounts and not oauth_accounts:
        with _lock:
            _state={"status":"Not connected","mail":[],"agenda":[],"checked":None,"accounts":[]}
            _seen=None
        return
    from . import v2_voice
    if v2_voice.protected() or settings.get("custom_v2_pause_background"):
        with _lock:_state={**_state,"status":"Checks paused by GameGuard"}
        return
    mail=[];agenda=[];connected=[];issues=[]
    if outlook_enabled:
        try:
            m,a,labels=_read()
            mail.extend(m);agenda.extend(a);connected.extend(labels)
        except Exception:
            issues.append("Classic Outlook unavailable. Open classic Outlook with your accounts signed in.")
    for address in gmail_accounts:
        if settings.get("offline_mode"):
            issues.append(address+": offline")
            continue
        try:
            mail.extend(v2_gmail.read_unread(address))
            connected.append(address)
        except Exception:
            issues.append(address+": could not check Gmail. Check your app password or connection.")
    for account in oauth_accounts:
        address = account["address"]
        if settings.get("offline_mode"):
            issues.append(address+": offline")
            continue
        try:
            fresh = v2_oauth.read_unread(account["id"])
            # Prefer the direct OAuth mailbox if it is also in classic Outlook or direct IMAP.
            mail = [m for m in mail if m.get("account","").casefold() != address.casefold()]
            mail.extend(fresh)
            connected.append(address)
        except Exception:
            issues.append(address+": OAuth inbox check failed. Reconnect if consent expired.")
    # Do not publish results from accounts disconnected while the check was running.
    active_gmail=set(v2_gmail.accounts())
    active_oauth={a["address"] for a in v2_oauth.snapshot()["accounts"]}
    original_oauth={a["address"] for a in oauth_accounts}
    outlook_still_enabled=bool(store.get_settings().get("custom_v2_outlook_read",False))
    allowed=set(connected) - ((set(gmail_accounts)-active_gmail) | (original_oauth-active_oauth))
    if not outlook_still_enabled:
        allowed &= active_gmail | active_oauth
    mail=[m for m in mail if m.get("account") in allowed]
    agenda=[a for a in agenda if a.get("account") in allowed]
    connected=list(dict.fromkeys(a for a in connected if a in allowed))
    status=("Connected · "+str(len(connected))+" mailbox(es)" if connected else "No mailbox checked")
    if issues:
        status += " · " + " ".join(issues)
    words=[w.strip().casefold() for w in re.split(r"[,;\n]",str(settings.get("custom_v2_outlook_watch",""))[:500]) if w.strip()]
    ids={m["id"] for m in mail}
    with _lock:
        new_ids=ids-_seen if _seen is not None else set()
        new=len(new_ids)
        _seen=ids
        visible=[]
        for m in mail:
            hit=any(w in (m["subject"]+" "+m["sender"]).casefold() for w in words)
            visible.append({**{k:v for k,v in m.items() if k!="id"},"important":hit})
        visible.sort(key=lambda m:not m["important"])
        matched=sum(1 for m in mail if m["id"] in new_ids and any(w in (m["subject"]+" "+m["sender"]).casefold() for w in words))
        _state={"status":status,"mail":visible,"agenda":agenda,"checked":time.time() if connected else None,"accounts":connected}
    if new:
        events.publish("alert",category="email",text=(f"{matched} watched email(s) and {new-matched} other new unread email(s). Open Echo to review." if matched else f"{new} new unread email(s). Open Echo to review."),quiet=True,speak=False)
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


def briefing():
    """Cached opt-in metadata only; no model call or network operation."""
    from . import scheduler
    state=snapshot()
    def safe(value):
        value=re.sub(r"[\r\n<>]", " ",str(value or ""))[:200]
        return re.sub(r"([\\\x60*_\[\]()#!|])",r"\\\1",value)
    lines=["## Your Echo briefing","", "### Reminders"]
    reminders=[scheduler.describe(r) for r in scheduler.pending()[:12]]
    lines.extend(["- "+safe(r["text"])+" — "+safe(r["when"]) for r in reminders] or ["No pending reminders."])
    lines.extend(["","### Email and calendar",safe(state["status"]),"Unread subjects and senders only; message bodies are not read."])
    if not state["enabled"]:
        lines.append("Connect your accounts in Echo to include unread mail and calendar events.")
        return "\n".join(lines)
    if state.get("checked"):
        lines.append("Last checked "+datetime.fromtimestamp(state["checked"]).strftime("%b %d, %I:%M %p")+". Cached results only.")
    else:lines.append("No successful inbox check yet.")
    for m in state.get("mail",[])[:10]:
        lines.append("- "+("Watched: " if m.get("important") else "")+safe(m["subject"])+" — "+safe(m["sender"])+(" ("+safe(m["account"])+")" if m.get("account") else ""))
    for event in state.get("agenda",[])[:10]:
        lines.append("- Calendar: "+safe(event["title"])+" — "+safe(event["when"]))
    if state.get("checked") and not state.get("mail") and not state.get("agenda"):
        lines.append("No unread messages or upcoming calendar events in the last snapshot.")
    return "\n".join(lines)
