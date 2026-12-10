"""Optional xAI speech output. No microphone audio, chat history, or API key leaves Athena except
the selected speech text and Authorization header sent to the official HTTPS endpoint.
Windows credentials are protected by current-user DPAPI; never return them to the browser.
"""
from __future__ import annotations
import os
import sys
import math
import httpx
from . import store

VOICES = {"ara", "eve"}
URL = "https://api.x.ai/v1/tts"
MAX_TEXT = 6000

class VoiceError(Exception):
    pass

def _key_path():
    return store.DATA_DIR / "xai-voice-key.dpapi"

def key():
    if sys.platform.startswith("win") and _key_path().exists():
        try:
            import win32crypt
            return win32crypt.CryptUnprotectData(_key_path().read_bytes(), None, None, None, 0)[1].decode("utf-8")
        except Exception:
            return ""
    return os.environ.get("XAI_API_KEY", "").strip()

def set_key(value):
    value = value.strip()
    if not value or len(value)>512 or any(c.isspace() for c in value):
        raise VoiceError("Enter a valid API key.")
    if not sys.platform.startswith("win"):
        raise VoiceError("Set XAI_API_KEY in your environment on this platform.")
    try:
        import win32crypt
        path = _key_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        encrypted = win32crypt.CryptProtectData(value.encode("utf-8"), "Athena Expressive Voice", None, None, None, 0)
        temp = path.with_suffix(".tmp")
        temp.write_bytes(encrypted)
        temp.replace(path)
    except Exception:
        raise VoiceError("Windows could not securely save the voice key.") from None

def clear_key():
    _key_path().unlink(missing_ok=True)

def payload(text, voice, speed, language):
    if voice not in VOICES:
        raise VoiceError("Choose Ara or Eve.")
    if not text.strip() or len(text)>MAX_TEXT:
        raise VoiceError("Speech text is empty or exceeds the request limit.")
    try:
        speed = float(speed)
    except (ValueError, TypeError):
        speed = 1.0
    if not math.isfinite(speed):
        speed = 1.0
    lang = {"es":"es-MX","pt":"pt-BR","ar":"ar-EG"}.get(language,language)
    if lang not in {"en","auto","ar-EG","ar-SA","ar-AE","bn","zh","fr","de","hi","id","it","ja","ko","pt-BR","pt-PT","ru","es-MX","es-ES","tr","vi"}:
        lang = "auto"
    return {"text":text,"voice_id":voice,"language":lang,"speed":max(.7,min(1.5,speed)),
            "output_format":{"codec":"mp3","sample_rate":24000,"bit_rate":128000}}

async def synthesize(text, voice, speed, language, settings):
    if settings.get("offline_mode") or not settings.get("web_enabled",True):
        raise VoiceError("Expressive voice is unavailable while offline or Web is disabled.")
    if settings.get("tts_engine") != "xai":
        raise VoiceError("Select Athena Expressive in Voice settings first.")
    token = key()
    if not token:
        raise VoiceError("Connect an xAI API key in Voice settings.")
    data = payload(text,voice,speed,language)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(20,connect=5),follow_redirects=False,trust_env=False) as client:
            response = await client.post(URL,headers={"Authorization":"Bearer "+token},json=data)
    except httpx.HTTPError:
        raise VoiceError("Could not reach the expressive voice service.") from None
    if response.status_code in (401,403):
        raise VoiceError("The voice API key was rejected or has no access.")
    if response.status_code in (402,429):
        raise VoiceError("Voice API billing or rate limit reached.")
    if response.status_code != 200 or not response.headers.get("content-type","").startswith("audio/") or not response.content:
        raise VoiceError("The voice service did not return playable audio.")
    return response.content
