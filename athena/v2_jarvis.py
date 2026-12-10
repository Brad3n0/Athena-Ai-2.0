"""Chat-facing orchestration of existing Athena services.

No shell execution, arbitrary paths, network access or new permissions.
Studio uses the existing queue and GameGuard; a queued job is not a file.
"""
from __future__ import annotations

import json
import re

from . import store


def _service():
    from . import v2_service
    return v2_service


async def queue_document(args, ctx):
    service = _service()
    req = service.JobRequest(
        kind="studio",
        title=args.get("title", ""),
        text=args.get("content", ""),
        format=args.get("format", "docx"),
        theme=args.get("theme", "default"),
    )
    ident = await service.current().submit(req)
    return studio_status({"job_id": ident})


def studio_status(args):
    ident = str(args.get("job_id") or "")
    if not re.fullmatch(r"[0-9a-f]{32}", ident):
        return {"error": "Use the job ID returned when the Studio task was queued."}
    service = _service().current()
    job = service.queue.get(ident)
    if not job:
        return {"error": "Job not found"}
    payload = json.loads(job["payload"])
    if payload.get("kind") not in {"studio", "draft"}:
        return {"error": "Not a Studio document job"}
    view = service.job_view(job)
    result = view["result"] or {}
    out = {"job_id": ident, "status": job["status"], "title": payload["title"],
           "format": payload.get("format", result.get("format", "text")),
           "message": view.get("reason") or result.get("message", "Waiting for completion")}
    if view.get("download"):
        out.update(download=view["download"], file_path=view["file_path"])
    elif job["status"] == "done" and result.get("file"):
        out["status"] = "missing"
    if not out.get("download"):
        out["next"] = "Open Studio for the current status. Do not claim a file is ready."
    return out


def assistant_status(args):
    """Lightweight snapshot; no new model call or expensive hardware poll."""
    service = _service()
    settings = store.get_settings()
    current = service.current()
    context = service.app_context()
    return {"profile": context.get("profile"), "gameguard": {
        "gaming": current.resources.gaming, "voice_call": current.resources.voice_call,
        "cpu_percent": current.resources.cpu_percent, "ram_percent": current.resources.ram_percent,
        "free_vram_gb": current.resources.free_vram_gb},
        "echo_jobs": current.queue.counts(), "echo_active": bool(current.active),
        "background_paused": bool(settings.get("custom_v2_pause_background", False)),
        "voice_active": service.voice_active(),
        "permissions": {k: bool(settings.get(k)) for k in
                        ("pc_enabled", "screen_enabled", "files_enabled", "memory_enabled", "web_enabled")},
        "note": "Last GameGuard sample; unknown GPU measurements are not estimates."}

def open_document(ident):
    """Open only a verified Studio artifact. Do not use a guessed path."""
    import os,sys,subprocess
    from pathlib import Path
    if not store.get_settings().get("pc_enabled",True):
        raise ValueError("Computer control is disabled in Capabilities")
    result=studio_status({"job_id":ident})
    if not result.get("download"):
        raise ValueError(result.get("error") or "No verified document is ready. Open Studio to check its status.")
    path=Path(result["file_path"])
    if sys.platform.startswith("win"):
        # Prefer the installed Office executable rather than a broken Windows file association.
        app={"docx":"WINWORD.EXE","pptx":"POWERPNT.EXE","xlsx":"EXCEL.EXE"}.get(result["format"])
        if app:
            import winreg
            for root in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
                for view in (0,winreg.KEY_WOW64_64KEY,winreg.KEY_WOW64_32KEY):
                    try:
                        with winreg.OpenKey(root,r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"+chr(92)+app,0,winreg.KEY_READ|view) as key:
                            exe=Path(winreg.QueryValueEx(key,None)[0].strip('"'))
                        if exe.is_file() and exe.name.lower()==app.lower():
                            subprocess.Popen([str(exe),str(path)])
                            return {**result,"opened":True,"message":"Sent the verified file to Microsoft Office."}
                    except OSError:pass
            # Do not hand an Office file to Media Player or another unrelated default.
            subprocess.Popen(["explorer.exe","/select,",str(path)])
            return {**result,"opened":False,"message":"Office app not found. The verified file is selected in File Explorer; use Open with Word, PowerPoint or Excel."}
        os.startfile(str(path))
    else:
        raise ValueError("Open on PC is available on Windows; use Download instead.")
    return {**result,"opened":True,"message":"Sent the verified file to the default PDF viewer."}


def downloads_directory():
    """Resolve the Windows Downloads known folder, including redirected folders."""
    import os,sys
    from pathlib import Path
    if sys.platform.startswith("win"):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                value=winreg.QueryValueEx(key,"{374DE290-123F-4565-9164-39C4925E467B}")[0]
            return Path(os.path.expandvars(value)).resolve()
        except OSError:
            pass
    return (Path.home()/"Downloads").resolve()

def save_to_downloads(ident):
    """Copy a verified Studio file to Downloads; never overwrite an existing file."""
    import os,shutil,tempfile
    from pathlib import Path
    from .v2_studio import valid_artifact
    if not store.get_settings().get("files_enabled",True):
        raise ValueError("File access is disabled in Capabilities")
    out=studio_status({"job_id":ident})
    if not out.get("download"):
        raise ValueError(out.get("error") or "No verified document is ready. Check Studio.")
    source=Path(out["file_path"])
    fmt=out["format"]
    folder=downloads_directory()
    folder.mkdir(parents=True,exist_ok=True)
    name=re.sub(r"[^A-Za-z0-9 _.-]","_",out["title"]).strip(" .")[:75] or "Document"
    name="Athena - "+name
    fd,tmp=tempfile.mkstemp(dir=folder,suffix="."+fmt)
    os.close(fd)
    try:
        shutil.copyfile(source,tmp)
        if not valid_artifact(tmp,fmt):
            raise ValueError("The copied file failed validation")
        for i in range(1000):
            target=folder/(name+(" ("+str(i)+")" if i else "")+"."+fmt)
            try:
                os.link(tmp,target)
                return {**out,"saved_to":str(target),"message":"Saved a verified file to "+str(target)}
            except FileExistsError:
                continue
        raise ValueError("Too many files with the same name in Downloads")
    finally:
        Path(tmp).unlink(missing_ok=True)
