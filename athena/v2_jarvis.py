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
    return {
        "job_id": ident, "status": "queued", "title": req.title,
        "format": req.format, "message": "Studio task queued. GameGuard controls when it runs.",
        "next": "Open Athena Studio / Echo for progress, or use studio_status with this job ID. Do not claim the file exists yet.",
    }


def studio_status(args):
    ident = str(args.get("job_id") or "")
    if not re.fullmatch(r"[0-9a-f]{32}", ident):
        return {"error": "Use the job ID returned when the Studio task was queued."}
    job = _service().current().queue.get(ident)
    if not job:
        return {"error": "Job not found"}
    payload = json.loads(job["payload"])
    if payload.get("kind") not in {"studio", "draft"}:
        return {"error": "Not a Studio document job"}
    result = json.loads(job["result"]) if job["result"] else {}
    out = {"job_id": ident, "status": job["status"], "title": payload["title"],
           "message": result.get("message", "Waiting for completion")}
    if job["status"] == "done" and result.get("file") and result.get("format") in _service().EXTENSIONS:
        out["download"] = "/api/v2/files/" + ident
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
