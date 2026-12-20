"""On-demand diagnostics; never records audio, captures the desktop, or changes settings."""
import asyncio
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
    status = str(result.get("status") or "").lower()
    if status in ("failed", "error", "cancelled", "canceled", "blocked", "denied", "stopped") or result.get("success") is False or result.get("ok") is False:
        return str(result.get("message") or status or "Action failed")[:300]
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
        from .research_view import ResearchView
        # Use the same worker as Research. Windows selector loops cannot launch Playwright directly.
        view = ResearchView(headless=True)
        try:
            await view.start()
            def probe():
                page = view.context.pages[0]
                page.set_content("<main>Athena browser check</main>")
                return page.locator("main").inner_text() == "Athena browser check"
            if not await view._call(probe):
                raise RuntimeError("Browser opened but could not read the test page.")
        finally:
            await view.close()
        add("Watch browser","pass","Launched the research engine and read a local test page. Visible mode and search results were not tested.")
    except Exception as exc:
        add("Watch browser","warning",str(exc)[:200] or type(exc).__name__)
    add("Screen awareness","not tested" if settings.get("screen_enabled",True) else "disabled","No screen captured. Test by asking Athena to look at your screen.")
    add("Wake voice","not tested","No microphone recording made. Say Hey Athena to test.")
    checks.extend(await asyncio.to_thread(export_checks))
    return {"checks":checks}
