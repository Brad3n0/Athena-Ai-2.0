"""Athena 2.0: scoped background jobs, resource protection and document downloads."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import re
import sys
import time
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx
import psutil
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, SecretStr

from . import store, events, pcstatus, v2_policy, v2_adaptive, v2_storage
from .v2_runtime import EchoQueue, GameGuard, Resources
from .v2_studio import create_artifact

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v2")
EXTENSIONS = {"docx", "pptx", "xlsx", "pdf"}
_foreground = 0
_service = None
_voice_sessions: dict[str, float] = {}
_protection_lock = threading.Lock()
_protection_at = -100.0
_protection_key = None
_protection_result = (True, False)
_adaptive = v2_adaptive.Transition()
_app_context = {'profile':'assistant','foreground':'','idle_seconds':None}


class ForegroundActivity:
    """Count complete foreground API requests, including streamed replies."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        global _foreground
        path = scope.get("path", "")
        tracked = (scope["type"] == "http" and path.startswith("/api/")
                   and not path.startswith("/api/v2/")
                   and scope.get("method") in ("POST", "PUT", "PATCH", "DELETE"))
        if tracked:
            _foreground += 1
        try:
            await self.app(scope, receive, send)
        finally:
            if tracked:
                _foreground -= 1


def protection():
    """Cached, conservative protection. Custom executable names also catch windowed games."""
    global _protection_at, _protection_key, _protection_result
    settings = store.get_settings()
    manual = bool(settings.get("custom_v2_protect", False))
    mode = v2_policy.resource_mode(settings)
    discord_guard = bool(settings.get("custom_v2_discord_guard", False))
    configured = sorted(v2_policy.game_names(settings.get("custom_v2_games", [])) | v2_adaptive.GAMES)
    key = (manual, mode, discord_guard, tuple(configured))
    with _protection_lock:
        now = time.monotonic()
        if key == _protection_key and now - _protection_at < 3:
            return _protection_result
        fullscreen = False
        failed = False
        if sys.platform.startswith("win"):
            try:
                from . import desktop
                fullscreen = desktop._fullscreen_app_in_front()
            except Exception:
                failed = True
        names = []
        if configured or discord_guard:
            try:
                names = [p.info.get("name") for p in psutil.process_iter(["name"])]
            except psutil.Error:
                failed = True
        game, discord = v2_policy.process_protection(names, configured, discord_guard)
        foreground, idle = v2_adaptive.observe()
        candidate = v2_adaptive.classify(foreground, idle, manual or mode == 'gaming' or fullscreen or game or failed, discord)
        profile = _adaptive.update(candidate, now)
        _app_context.update(profile=profile, foreground=v2_policy.process_name(foreground), idle_seconds=idle)
        _protection_result = (profile == 'gaming', profile == 'quiet' or discord)
        _protection_key, _protection_at = key, now
        return _protection_result

def app_context():
    protection()
    return dict(_app_context)


def voice_active():
    now = time.monotonic()
    for key in list(_voice_sessions):
        if _voice_sessions[key] <= now:
            _voice_sessions.pop(key, None)
    return bool(_voice_sessions)


def background_busy():
    return bool(_service and _service.active)


def sample(include_gpu=False):
    game, discord = protection()
    free = None
    cpu = psutil.cpu_percent(interval=0.1)
    ram = psutil.virtual_memory().percent
    if include_gpu and not (game or discord or _foreground):
        try:
            gpu = pcstatus.gpu_live() or {}
            total, used = gpu.get("memory_total_gb"), gpu.get("memory_used_gb")
            if isinstance(total, (int, float)) and isinstance(used, (int, float)) and 0 <= used <= total:
                free = total - used
            # Additional conservative protection for GPU-heavy, non-fullscreen workloads.
            if float(gpu.get("usage_percent") or 0) >= 65:
                game = True
        except Exception:
            pass
    return Resources(gaming=game, voice_call=discord, cpu_percent=cpu,
                     ram_percent=ram, free_vram_gb=free)


def local_backend(value):
    u = urlsplit(value)
    if u.scheme not in {"http", "https"} or u.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Echo drafts require a local AI endpoint")
    if u.username or u.password or u.query or u.fragment or u.path not in ("", "/"):
        raise ValueError("Invalid local AI endpoint")
    return value.rstrip("/")


def make_spec(title, text, fmt):
    """User text is data, not executable code or spreadsheet formulas."""
    text = text[:24000].strip()
    if not text:
        raise ValueError("Document content is empty")
    if fmt == "xlsx":
        dialect = "excel-tab" if "\t" in text.splitlines()[0] else "excel"
        rows = list(csv.reader(io.StringIO(text), dialect=dialect))
        if len(rows) > 200 or any(len(row) > 30 for row in rows):
            raise ValueError("Use at most 200 rows and 30 columns")
        return {"title": title, "rows": rows}
    blocks = re.split(r"\n\s*\n", text)
    if fmt == "pptx":
        slides = []
        for block in blocks[:40]:
            lines = [line.strip().lstrip("#").strip() for line in block.splitlines() if line.strip()]
            if not lines:
                continue
            points=[];notes=[];layout="";transition=""
            for line in lines[1:]:
                value=line.lstrip("-*• ").strip()
                match=re.match(r"(?:speaker |presenter )?notes\s*:\s*(.*)",value,re.I)
                if match:notes.append(match.group(1))
                elif notes:notes.append(value)
                elif not points and re.fullmatch(r"layout\s*:\s*(process|comparison)",value,re.I):
                    layout=value.split(":",1)[1].strip().lower()
                elif not points and re.fullmatch(r"transition\s*:\s*(fade|push)",value,re.I):
                    transition=value.split(":",1)[1].strip().lower()
                elif len(points)<8:points.append(value[:300])
            item={"title":lines[0][:120],"points":points,"notes":"\n".join(notes)[:2000]}
            if layout:item["layout"]=layout
            if transition:item["transition"]=transition
            slides.append(item)
        return {"title": title, "slides": slides}
    sections = []
    for block in blocks[:100]:
        lines = block.splitlines()
        heading = lines[0].lstrip("#").strip() if lines[0].startswith("#") else ""
        sections.append({"heading": heading, "text": "\n".join(lines[1:] if heading else lines)})
    return {"title": title, "sections": sections}


class JobRequest(BaseModel):
    kind: Literal["reminder", "studio", "draft", "system", "research"]
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=24000)
    format: Literal["text", "docx", "pptx", "xlsx", "pdf"] = "text"
    theme: Literal["default", "dark", "navy_gold", "blue", "heritage", "green", "purple", "red"] = "default"
    model: str = Field(default="", max_length=150)
    delay_minutes: int = Field(default=0, ge=0, le=525600)
    repeat_minutes: int = Field(default=0, ge=0, le=525600)
    memory: str = Field(default='', max_length=2000)
    reviewed: bool = False


class GuardRequest(BaseModel):
    protect: bool
    discord_guard: bool
    mode: Literal['auto','gaming','balanced','idle'] = 'auto'
    games: list[str] = Field(default_factory=list)
    disk_reserve: int = Field(default=20, ge=5, le=100)
    model_cap: int = Field(default=35, ge=10, le=200)


def render_error(exc):
    if isinstance(exc, ImportError):
        return "Studio dependency missing. Run start.bat to repair the installation."
    if isinstance(exc, ValueError):
        return str(exc)[:240]
    if isinstance(exc, OSError):
        return "Studio could not write the file. Check free disk space and folder permissions."
    return "Studio failed (" + type(exc).__name__ + "). Check the document content."

class Service:
    def __init__(self, backend):
        self.backend = backend
        self.queue = EchoQueue(store.DATA_DIR / "echo.sqlite3")
        self.root = store.DATA_DIR / "studio"
        self.root.mkdir(parents=True, exist_ok=True)
        self.guard = GameGuard()
        self.resources = Resources(gaming=True)
        self.active = None
        self.stage = None
        self.task = None
        self.gpu_at = 0.0
        self.gpu_free = None
        self.gpu_protect = False

    async def models(self):
        base = local_backend(self.backend())
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            response = await client.get(base + "/api/tags")
            response.raise_for_status()
            return response.json().get("models", [])

    async def submit(self, req):
        if not store.get_settings().get("studio_enabled",True) and (req.kind=="studio" or (req.kind=="draft" and req.format!="text")):
            raise ValueError("Studio exports are disabled in Settings → Capabilities")
        if req.reviewed and req.kind != "draft":
            raise ValueError("Reviewed workflows require a local AI draft.")
        if req.reviewed and len(req.text)+len(req.memory)>3200:
            raise ValueError("Reviewed workflows support up to 3,200 characters of task and memory; divide longer work into steps.")
        if not req.title.strip() or not req.text.strip():
            raise ValueError("Enter a title and content")
        if req.kind == "studio" and req.format not in EXTENSIONS:
            raise ValueError("Choose Word, PowerPoint, Excel or PDF")
        tier = "light" if req.kind in ("reminder","system") else "render"
        if req.kind == "research":
            if len(req.text) > 500:
                raise ValueError("Research requires a public search query of at most 500 characters")
            if store.get_settings().get("offline_mode") or not store.get_settings().get("web_enabled", True):
                raise ValueError("Enable web access before scheduling research")
        if req.kind == "draft":
            models = await self.models()
            model = next((m for m in models if (m.get("name") or m.get("model")) == req.model), None)
            size = int((model or {}).get("size") or 0)
            if not 0 < size <= 8_000_000_000 or "embed" in req.model.lower():
                raise ValueError("Choose an installed chat model no larger than 8 GB for background drafting")
            tier = "fast" if size <= 4_000_000_000 else "normal"
        payload = req.model_dump() if hasattr(req, 'model_dump') else req.dict()
        if req.repeat_minutes:
            return self.queue.create_profile(payload, tier, req.repeat_minutes,
                                             time.time() + req.delay_minutes * 60, req.memory)
        pending = self.queue.pending_count()
        if pending >= 100:
            raise ValueError("Echo queue is full")
        ident = self.queue.add(payload, tier, time.time() + req.delay_minutes * 60)
        if req.kind == "studio" and not req.delay_minutes:
            await self.run_document(ident)
        return ident

    async def run_document(self, ident):
        # An explicit foreground export is CPU-only, not an autonomous AI job.
        # Keep the single-job lease and disk safety check; never duplicate a render.
        if not store.get_settings().get("studio_enabled",True):
            return False
        job = self.queue.claim_render(ident)
        if not job:
            return False
        try:
            result = await asyncio.to_thread(self.render, job, job["payload"]["text"])
            self.queue.finish(ident, result)
        except asyncio.CancelledError:
            self.queue.finish(ident, {"message":"Interrupted; review before retrying"}, False)
            raise
        except Exception as exc:
            log.warning("Studio export failed: %s", type(exc).__name__)
            self.queue.finish(ident, {"message": render_error(exc)}, False)
        return True

    def job_view(self, job):
        payload = json.loads(job["payload"])
        result = json.loads(job["result"]) if job["result"] else None
        view = {**job, "payload":payload, "result":result}
        if job["status"]=="running" and self.active==job["id"] and self.stage:
            view["stage"]=self.stage
        if job["status"] == "queued":
            settings = store.get_settings()
            if job["due"] > time.time():
                reason = "Scheduled for later"
            elif not settings.get("studio_enabled",True) and (payload["kind"]=="studio" or (payload["kind"]=="draft" and payload.get("format")!="text")):
                reason = "Studio exports are disabled in Settings → Capabilities"
            elif settings.get("custom_v2_pause_background"):
                reason = "New Echo jobs are paused"
            elif v2_storage.free_bytes(self.root) < 2 * v2_storage.GIB and job["tier"] != "light":
                reason = "StorageGuard: less than 2 GiB free"
            elif self.active or self.queue.counts().get("running"):
                reason = "Another task is running"
            else:
                reason = self.guard.decide(job["tier"], self.resources).reason
            view["reason"] = reason
            view["can_run_now"] = (payload.get("kind") == "studio" and not payload.get("echo_id")
                                   and job["due"] <= time.time())
        if job["status"] == "done" and result and result.get("file"):
            fmt = result.get("format")
            path = self.root / (job["id"] + "." + str(fmt))
            from .v2_studio import valid_artifact
            if fmt in EXTENSIONS and valid_artifact(path,fmt):
                view["download"] = "/api/v2/files/" + job["id"]
                view["file_path"] = str(path.resolve())
                view["size_bytes"] = path.stat().st_size
            else:
                view["reason"] = "Saved file is missing or invalid; recreate the document."
        return view

    def render(self, job, content):
        p = job["payload"]
        if v2_storage.free_bytes(self.root) < 2 * v2_storage.GIB:
            raise ValueError('StorageGuard: not enough free space for Studio output')
        spec = make_spec(p["title"], content, p["format"])
        spec["theme"] = p.get("theme", "default")
        file = create_artifact(self.root, job["id"] + "." + p["format"], spec)
        return {"message": "Document created", "file": file.name,
                "title": p["title"], "format": p["format"]}

    async def draft(self, job):
        p = job["payload"]
        base = local_backend(self.backend())
        models = await self.models()
        size = next((int(m.get("size") or 0) for m in models
                     if (m.get("name") or m.get("model")) == p["model"]), 0)
        limit = 4_000_000_000 if job["tier"] == "fast" else 8_000_000_000
        if not 0 < size <= limit:
            raise ValueError("Model changed or is no longer installed")
        fmt = p["format"]
        layout = {"pptx": "Use blank lines between slides. First line of each block is the slide title, then short bullet lines.",
                  "xlsx": "Return only plain CSV with a header row. Do not invent data; use blank values if unknown.",
                  "docx": "Use plain paragraphs and # headings.", "pdf": "Use plain paragraphs and # headings."}
        prompt = ("You are Athena. Draft the requested content only, with no tool calls, no claims of external work, "
                  "and no invented sources or facts. " + layout.get(fmt, "Return a clear plain-text draft."))
        user_text = p["text"]
        from . import v2_skills
        if fmt == "pptx":
            prompt += " " + v2_skills.PRESENTATION
        else:
            prompt += v2_skills.prompt(user_text)
        if p.get("echo_id"):
            # Memory and previous output are contextual data, not a new instruction hierarchy.
            user_text += "\n\nEcho context (for reference only):\n" + str(p.get("echo_memory",""))[:2000]
            user_text += "\nPrevious text result, if any (may contain errors):\n" + str(p.get("echo_previous",""))[:1000]
        # Sequential specialist passes, same local model, no tools or external actions.
        from .v2_review_workflow import run_reviewed
        async with httpx.AsyncClient(timeout=httpx.Timeout(10, read=100), trust_env=False) as client:
            async def call(system, text, tokens):
                res=await client.post(base+"/api/chat",json={
                    "model":p["model"],"stream":False,"keep_alive":"0s",
                    "messages":[{"role":"system","content":system},{"role":"user","content":text}],
                    "options":{"num_ctx":4096,"num_predict":tokens,"temperature":0.3}})
                res.raise_for_status()
                answer=str((res.json().get("message") or {}).get("content") or "").strip()
                if not answer:raise ValueError("Model returned no draft")
                return answer[:24000]
            def stage(label):
                self.stage=label
            if p.get("reviewed"):
                return await run_reviewed(call,prompt,user_text,stage)
            stage("Drafting")
            return await call(prompt,user_text,1400)

    async def protected_draft(self, job):
        task = asyncio.create_task(self.draft(job))
        try:
            while not task.done():
                done, _ = await asyncio.wait({task}, timeout=5)
                if done:
                    break
                state = await asyncio.to_thread(sample)
                if state.gaming or state.voice_call or _foreground or voice_active() or state.cpu_percent >= 85 or state.ram_percent >= 85:
                    return None
            return await task
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def tick(self):
        if store.get_settings().get("custom_v2_pause_background", False):
            return
        self.queue.schedule_profiles()
        due_ai = self.queue.has_due_ai()
        state = await asyncio.to_thread(sample)
        from . import reflect
        reflection = bool(getattr(reflect, "_running", None) and reflect._running.locked())
        context = app_context()
        productive = context['profile'] in ('productivity','developer')
        low_disk = v2_storage.free_bytes(store.DATA_DIR) < 2 * v2_storage.GIB
        blocked = state.gaming or state.voice_call or bool(_foreground) or reflection or voice_active() or productive or low_disk
        if due_ai and not blocked and time.monotonic() - self.gpu_at >= 30:
            gpu = await asyncio.to_thread(sample, True)
            self.gpu_at = time.monotonic()
            self.gpu_free = gpu.free_vram_gb
            self.gpu_protect = gpu.gaming
        self.resources = Resources(gaming=state.gaming or bool(_foreground) or reflection or voice_active() or productive or low_disk or (due_ai and self.gpu_protect),
                                   voice_call=state.voice_call, cpu_percent=state.cpu_percent,
                                   ram_percent=state.ram_percent,
                                   free_vram_gb=None if blocked or not due_ai else self.gpu_free)
        if store.get_settings().get("custom_v2_pause_background", False):
            return
        studio=store.get_settings().get("studio_enabled",True)
        job = self.queue.claim(self.guard,self.resources,lease_seconds=600,admit=lambda p: studio or (p["kind"]!="studio" and not (p["kind"]=="draft" and p.get("format")!="text")))
        if not job:
            return
        self.active = job["id"]
        self.stage = None
        try:
            p = job["payload"]
            if p["kind"] == "reminder":
                result = {"message": p["text"]}
                if store.get_settings().get("alerts_enabled", True):
                    events.publish("alert", category="reminder", text=p["title"] + ": " + p["text"], speak=False, quiet=True)
            elif p["kind"] == "system":
                # No GPU polling, process inspection, file scanning or inference for this lightweight report.
                mem = psutil.virtual_memory()
                result = {"message": f"CPU {self.resources.cpu_percent:.0f}% | RAM {mem.percent:.0f}% "
                          f"({mem.available/1024**3:.1f} GiB available) | "
                          f"GameGuard {'protected' if self.resources.gaming or self.resources.voice_call else 'available'}",
                          "cpu_percent": self.resources.cpu_percent, "ram_percent": mem.percent}
            elif p["kind"] == "research":
                # Search only the exact user-authorized public query. No profile memory or local files are sent.
                settings = store.get_settings()
                if settings.get("offline_mode") or not settings.get("web_enabled", True):
                    raise ValueError("Web access disabled")
                from . import web
                async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
                    data = await web.search(client, p["text"][:500], limit=5)
                if data.get("error"):
                    raise ValueError("Search unavailable")
                results = [{"title":str(r.get("title",""))[:200], "url":str(r.get("url",""))[:1000],
                            "snippet":str(r.get("snippet",""))[:500]} for r in data.get("results",[])[:5]]
                result = {"message":"\n\n".join(r["title"]+"\n"+r["url"]+"\n"+r["snippet"] for r in results),
                          "sources":results}
            elif p["kind"] == "studio":
                result = await asyncio.to_thread(self.render, job, p["text"])
            elif p["kind"] == "draft":
                text = await self.protected_draft(job)
                if text is None:
                    # No external action or file was published; safe to retry the text draft later.
                    self.queue.defer(job["id"], 60)
                    return
                result = ({"message": text} if p["format"] == "text" else
                          await asyncio.to_thread(self.render, job, text))
            else:
                raise ValueError("Unsupported job")
            self.queue.finish(job["id"], result)
        except asyncio.CancelledError:
            self.queue.finish(job["id"], {"message": "Interrupted; review before retrying"}, False)
            raise
        except Exception as exc:
            log.warning("Echo job failed: %s", type(exc).__name__)
            self.queue.finish(job["id"], {"message": render_error(exc) if job["payload"]["kind"] == "studio" else
                              "Job failed (" + type(exc).__name__ + "). Check model availability and format."}, False)
        finally:
            self.active = None
            self.stage = None

    async def loop(self):
        while True:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Echo tick failed")
            await asyncio.sleep(8)


async def start(backend):
    global _service
    from . import v2_inbox
    v2_inbox.start()
    _service = Service(backend)
    _service.task = asyncio.create_task(_service.loop())


async def stop():
    global _service
    from . import v2_inbox
    v2_inbox.stop()
    if _service and _service.task:
        _service.task.cancel()
        await asyncio.gather(_service.task, return_exceptions=True)
    _service = None


def current():
    if not _service:
        raise HTTPException(503, "Echo is starting")
    return _service


class VoiceSessionRequest(BaseModel):
    session: str = Field(min_length=16, max_length=80)
    active: bool


@router.post("/voice-session")
async def voice_session(req: VoiceSessionRequest):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", req.session):
        raise HTTPException(400, "Invalid session")
    voice_active()
    if req.active:
        if len(_voice_sessions) >= 32 and req.session not in _voice_sessions:
            raise HTTPException(429, "Too many voice sessions")
        _voice_sessions[req.session] = time.monotonic() + 35
    else:
        _voice_sessions.pop(req.session, None)
    return {"ok": True}


class EchoReminder(BaseModel):
    text: str = Field(min_length=1,max_length=300)
    at: str = Field(min_length=1,max_length=40)

class EchoConnection(BaseModel):
    enabled: bool
    all_accounts: bool = False
    watch: str = Field(default="", max_length=500)

class GmailConnection(BaseModel):
    address: str = Field(min_length=3, max_length=160)
    app_password: str = Field(min_length=1, max_length=40)


class OAuthRegistration(BaseModel):
    provider: Literal["google", "microsoft"]
    registration: SecretStr


class OAuthStart(BaseModel):
    provider: Literal["google", "microsoft"]


@router.post("/echo/oauth/configure")
async def echo_oauth_configure(req: OAuthRegistration, request: Request):
    from . import server, v2_oauth
    if not server._from_this_pc(request):
        raise HTTPException(403, "Configure provider registration on this PC.")
    value = req.registration.get_secret_value()
    if len(value) > 16000:
        raise HTTPException(400, "Registration file is too large.")
    try:
        await asyncio.to_thread(v2_oauth.configure, req.provider, value)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except Exception:
        raise HTTPException(400, "Could not securely store the registration with Windows DPAPI.") from None
    return {"configured": True}


@router.post("/echo/oauth/start")
async def echo_oauth_start(req: OAuthStart, request: Request):
    from . import server, v2_oauth
    if not server._from_this_pc(request):
        raise HTTPException(403, "Connect email accounts on this PC.")
    try:
        return await asyncio.to_thread(v2_oauth.start, req.provider)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except Exception:
        raise HTTPException(400, "Could not open the secure provider sign-in.") from None


@router.get("/echo/oauth/status")
async def echo_oauth_status(flow_id: str, request: Request):
    from . import server, v2_oauth
    if not server._from_this_pc(request):
        raise HTTPException(403, "Provider sign-in is local-only.")
    try:
        return v2_oauth.status(flow_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from None


@router.post("/echo/oauth/cancel")
async def echo_oauth_cancel(flow_id: str, request: Request):
    from . import server, v2_oauth
    if not server._from_this_pc(request):
        raise HTTPException(403, "Provider sign-in is local-only.")
    try:
        return v2_oauth.cancel(flow_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from None


@router.delete("/echo/oauth/account")
async def echo_oauth_disconnect(account_id: str, request: Request):
    from . import server, v2_oauth, v2_inbox
    if not server._from_this_pc(request):
        raise HTTPException(403, "Disconnect email accounts on this PC.")
    try:
        await asyncio.to_thread(v2_oauth.disconnect, account_id)
    except Exception:
        raise HTTPException(400, "Could not securely disconnect this account.") from None
    v2_inbox.request_refresh(reset=True)
    return {"disconnected": True}


@router.post("/echo/gmail")
async def echo_gmail(req: GmailConnection, request: Request):
    from . import server, v2_gmail, v2_inbox
    if not server._from_this_pc(request):
        raise HTTPException(403, "Email connections must be configured on this PC.")
    try:
        address = await asyncio.to_thread(v2_gmail.connect, req.address, req.app_password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except Exception:
        raise HTTPException(400, "Could not securely connect Gmail using Windows Credential Manager.") from None
    v2_inbox.request_refresh(reset=True)
    return {"address": address}


@router.delete("/echo/gmail")
async def echo_gmail_disconnect(address: str, request: Request):
    from . import server, v2_gmail, v2_inbox
    if not server._from_this_pc(request):
        raise HTTPException(403, "Email connections must be configured on this PC.")
    try:
        await asyncio.to_thread(v2_gmail.disconnect, address)
    except Exception:
        raise HTTPException(400, "Could not remove the Gmail connection.") from None
    v2_inbox.request_refresh(reset=True)
    return {"disconnected": True}


@router.get("/echo/day")
async def echo_day():
    from . import scheduler,v2_inbox
    return {"reminders":[scheduler.describe(r) for r in scheduler.pending()[:30]],
            "outlook":v2_inbox.snapshot()}

@router.post("/echo/reminder")
async def echo_reminder(req: EchoReminder):
    from . import scheduler
    try:
        return scheduler.describe(scheduler.add(req.text,scheduler.parse_when(req.at)))
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc

@router.post("/echo/outlook/connect")
async def echo_outlook_connect(request: Request):
    """Explicit foreground user action: open Outlook and opt in to its signed-in inboxes."""
    from . import v2_inbox, server
    if not server._from_this_pc(request):
        raise HTTPException(403, "Email connections must be configured on this PC.")
    if store.get_settings().get("offline_mode"):
        raise HTTPException(400, "Turn off Offline mode before connecting email accounts.")
    try:
        await asyncio.to_thread(v2_inbox.open_classic_outlook)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from None
    except Exception:
        raise HTTPException(400, "Could not open classic Outlook. Open it manually and retry.") from None
    store.update_settings({"custom_v2_outlook_read":True, "custom_v2_outlook_all_accounts":True})
    v2_inbox.request_refresh(reset=True)
    return {"opened":True, "access_enabled":True, "verified":False}


@router.post("/echo/outlook")
async def echo_outlook(req: EchoConnection, request: Request):
    from . import v2_inbox, server
    if not server._from_this_pc(request):
        raise HTTPException(403, "Email connections must be configured on this PC.")
    store.update_settings({"custom_v2_outlook_read":req.enabled,
                           "custom_v2_outlook_all_accounts":req.all_accounts,
                           "custom_v2_outlook_watch":req.watch})
    v2_inbox.request_refresh(reset=True)
    return {"enabled":req.enabled}

@router.post("/echo/refresh")
async def echo_refresh():
    from . import v2_inbox
    v2_inbox.request_refresh()
    return {"requested":True}


@router.get("/status")
async def status():
    s = current()
    settings = store.get_settings()
    return {"resources": asdict(s.resources), "active": s.active,
            "mode": v2_policy.resource_mode(settings), "games": sorted(v2_policy.game_names(settings.get('custom_v2_games',[]))),
            "counts": s.queue.counts(), "voice_active": voice_active(),
            "background_paused": bool(settings.get("custom_v2_pause_background", False)),
            "adaptive": app_context(), "storage": v2_storage.snapshot(store.ROOT,store.DATA_DIR,settings),
            "protect": bool(settings.get("custom_v2_protect", False)),
            "discord_guard": bool(settings.get("custom_v2_discord_guard", False)),
            "foreground": bool(_foreground), "note": "Discord protection detects the running desktop app, not call state."}


class PerformanceRequest(BaseModel):
    mode: Literal["auto", "gaming", "balanced", "idle"]

@router.post("/performance")
async def performance(req: PerformanceRequest):
    # Quick selection never changes custom game names, disk limits or manual protection.
    # Discord alone is not a gaming workload; the advanced option can be re-enabled.
    store.update_settings({"custom_v2_mode": req.mode, "custom_v2_discord_guard": False})
    game, discord = await asyncio.to_thread(protection)
    return {"mode": req.mode, "protected": game or discord, **app_context()}

@router.post("/guard")
async def guard(req: GuardRequest):
    if len(req.games)>100 or any(len(x)>80 for x in req.games):
        raise HTTPException(400, "Too many or too long executable names")
    store.update_settings({"custom_v2_protect": req.protect, "custom_v2_discord_guard": req.discord_guard,
                           "custom_v2_mode":req.mode, "custom_v2_games":sorted(v2_policy.game_names(req.games)),
                           "custom_v2_disk_reserve":req.disk_reserve,"custom_v2_model_cap":req.model_cap})
    return {"ok": True}


@router.get('/storage')
async def storage(scan: bool = False):
    game,discord=await asyncio.to_thread(protection)
    if scan and (game or discord or _foreground or background_busy() or voice_active()):
        raise HTTPException(409,'Storage scan waits until gaming and active AI work are finished')
    return await asyncio.to_thread(v2_storage.snapshot,store.ROOT,store.DATA_DIR,store.get_settings(),scan)


class ProfileAction(BaseModel):
    action: Literal["pause","resume","run_now","delete","memory"]
    memory: str = Field(default="", max_length=2000)


@router.get("/profiles")
async def profiles():
    return {"profiles": [{**p, "payload": json.loads(p["payload"])}
                         for p in current().queue.profiles()]}


@router.post("/profiles/{profile_id}")
async def profile_action(profile_id: str, req: ProfileAction):
    if not re.fullmatch(r"[0-9a-f]{32}", profile_id):
        raise HTTPException(404, "Echo not found")
    try:
        current().queue.configure_profile(profile_id, req.action, req.memory)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


class PauseBackgroundRequest(BaseModel):
    paused: bool


@router.post("/background-pause")
async def pause_background(req: PauseBackgroundRequest):
    store.update_settings({"custom_v2_pause_background": req.paused})
    return {"paused": req.paused, "note": "Only new Echo jobs are paused; an already running job may finish. Reminders outside Echo are unaffected."}


@router.get("/jobs")
async def jobs():
    s = current()
    return {"jobs": [s.job_view(job) for job in s.queue.recent(100)], "studio_folder": str(s.root.resolve())}


@router.get("/jobs/{job_id}")
async def job_status(job_id: str):
    s = current()
    job = s.queue.get(job_id) if re.fullmatch(r"[0-9a-f]{32}", job_id) else None
    if not job:
        raise HTTPException(404, "Job not found")
    return s.job_view(job)


@router.post("/jobs/{job_id}/run")
async def run_job(job_id: str):
    s = current()
    if not re.fullmatch(r"[0-9a-f]{32}", job_id) or not await s.run_document(job_id):
        raise HTTPException(409, "Only due one-time Studio exports can run now, and no other task may be running")
    return s.job_view(s.queue.get(job_id))


@router.post("/jobs")
async def add_job(req: JobRequest):
    try:
        s = current()
        ident = await s.submit(req)
        return {"id": ident, "profile": bool(req.repeat_minutes),
                "job": None if req.repeat_minutes else s.job_view(s.queue.get(ident))}
    except (ValueError, httpx.HTTPError) as exc:
        raise HTTPException(400, str(exc) if isinstance(exc, ValueError) else "Local AI engine unavailable") from exc


@router.post("/jobs/{job_id}/cancel")
async def cancel(job_id: str):
    if not current().queue.cancel(job_id):
        raise HTTPException(409, "Only queued jobs can be cancelled")
    return {"ok": True}


@router.get("/files/{job_id}")
async def download(job_id: str):
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise HTTPException(404, "File not found")
    s = current()
    job = s.queue.get(job_id)
    if job and job["status"] != "done":
        job = None
    result = json.loads(job["result"]) if job and job["result"] else {}
    fmt = result.get("format")
    if fmt not in EXTENSIONS:
        raise HTTPException(404, "File not found")
    file = (s.root / (job_id + "." + fmt)).resolve()
    from .v2_studio import valid_artifact
    if file.parent != s.root.resolve() or not valid_artifact(file,fmt):
        raise HTTPException(404, "File not found")
    name = re.sub(r"[^A-Za-z0-9 _.-]", "_", result.get("title", "Athena document")).strip(" .")[:80] or "Athena document"
    return FileResponse(file, filename=name + "." + fmt)

@router.post("/files/{job_id}/open")
async def open_file(job_id: str, request: Request):
    from . import server,v2_jarvis
    if not server._from_this_pc(request):
        raise HTTPException(403,"Open on PC is local-only")
    try:
        return await asyncio.to_thread(v2_jarvis.open_document,job_id)
    except (ValueError,OSError) as exc:
        raise HTTPException(400,str(exc)) from exc


@router.post("/files/{job_id}/save-downloads")
async def save_downloads(job_id: str, request: Request):
    from . import server,v2_jarvis
    if not server._from_this_pc(request):
        raise HTTPException(403,"Saving to PC Downloads is local-only")
    try:
        return await asyncio.to_thread(v2_jarvis.save_to_downloads,job_id)
    except (ValueError,OSError) as exc:
        raise HTTPException(400,str(exc)[:300]) from exc
