"""On-demand diagnostics; never records audio, captures the desktop, or changes settings."""
import asyncio
import importlib.util
import tempfile
from pathlib import Path
from . import v2_studio

def tool_failure(result):
    if not isinstance(result, dict):
        return ""
    if result.get("denied"):
        return "Action declined"
    if result.get("error"):
        return str(result["error"])[:300]
    if result.get("timed_out"):
        return "Action timed out"
    if result.get("exit_code") not in (None, 0):
        return "Command exited with code "+str(result["exit_code"])
    if result.get("status") in ("failed", "error", "cancelled"):
        return str(result.get("message") or result["status"])[:300]
    return ""

def export_checks():
    checks=[]
    with tempfile.TemporaryDirectory(prefix="athena-diagnostics-") as folder:
        for fmt in ("docx","pptx","xlsx","pdf"):
            try:
                spec={"title":"Athena test","sections":[{"heading":"Verification","text":"Test content"}],
                      "slides":[{"title":"Verification","points":["Test content"]}],"rows":[["Test"],[1]]}
                filename="Diagnostic."+fmt
                v2_studio.create_artifact(folder,filename,spec)
                if not v2_studio.valid_artifact(Path(folder)/filename,fmt):
                    raise ValueError("Invalid file format")
                checks.append({"name":fmt.upper()+" export","status":"pass","detail":"Created and validated a temporary file."})
            except Exception as exc:
                checks.append({"name":fmt.upper()+" export","status":"warning","detail":str(exc)[:200]})
    return checks

async def run(client, ollama, settings):
    from . import web
    checks=[]
    def add(name,status,detail):
        checks.append(dict(name=name,status=status,detail=detail))
    try:
        r=await client.get(ollama+"/api/version",timeout=5)
        r.raise_for_status()
        add("Local model engine","pass","Responded: "+str(r.json().get("version","version unknown")))
    except Exception as exc:
        add("Local model engine","warning",str(exc)[:200] or "No response")
    if settings.get("offline_mode") or not settings.get("web_enabled",True) or settings.get("research_mode")=="offline":
        add("Live web search","disabled","Offline or web access disabled; no internet request made.")
    else:
        try:
            result=await asyncio.wait_for(web.search(client,"Python programming language",limit=2),timeout=18)
            add("Live web search","pass" if result.get("results") else "warning",
                str(result.get("provider") or result.get("error") or "No results"))
        except Exception as exc:
            add("Live web search","warning",str(exc)[:200] or "Search timed out")
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            present=Path(pw.chromium.executable_path).is_file()
            add("Watch browser","pass" if present else "warning","Playwright Chromium executable found; launch not tested." if present else "Bundled Chromium not found; system browser may still be available.")
    except Exception as exc:
        add("Watch browser","warning",str(exc)[:200])
    add("Screen awareness","not tested" if settings.get("screen_enabled",True) else "disabled","No screen captured. Test by asking Athena to look at your screen.")
    add("Wake voice","not tested","No microphone recording made. Say Hey Athena to test.")
    checks.extend(await asyncio.to_thread(export_checks))
    return {"checks":checks}
