"""Explicit short, local-only microphone diagnostic and push-to-speak.
No audio is written to disk. No background recording or browser permission override.
"""
from __future__ import annotations
import queue
import threading
import time
from . import store, wake, speech

_lock=threading.Lock()

def capture(device=None, seconds=5, *, until_silence=False, cancel_event=None):
    if cancel_event is not None and cancel_event.is_set():
        return {"text": "", "cancelled": True}
    if not _lock.acquire(blocking=False):
        raise RuntimeError("A Windows microphone capture is already running")
    was_paused=wake.paused()
    try:
        wake.set_paused(True)
        # Allow the background listener to release its stream.
        deadline=time.monotonic()+2.0
        while wake.state.get("stream_open") and time.monotonic()<deadline:
            if cancel_event is not None and cancel_event.is_set():
                return {"text": "", "cancelled": True}
            time.sleep(0.05)
        if wake.state.get("stream_open"):
            raise RuntimeError("Wake listener is still releasing the microphone. Try Speak again.")
        import numpy as np
        import sounddevice as sd
        selected,rate,channels=wake.input_config_channels(sd,device)
        info=sd.query_devices(selected,"input")
        frames=queue.Queue(maxsize=300)
        def cb(indata,count,t,status):
            try:frames.put_nowait(indata.copy())
            except queue.Full:pass
        chunks=[]
        from .voice_endpoint import SpeechEndpoint
        endpoint=SpeechEndpoint(rate)
        deadline=time.monotonic()+seconds
        with sd.InputStream(device=selected,samplerate=rate,channels=channels,dtype="float32",blocksize=int(rate*.05),callback=cb):
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                if cancel_event is not None and cancel_event.is_set():
                    return {"text":"","cancelled":True}
                try:
                    chunk=frames.get(timeout=min(.2,max(.01,deadline-time.monotonic())))
                except queue.Empty:
                    continue
                chunks.append(chunk)
                if until_silence:
                    signal=wake.strongest_channel(chunk)
                    rms=float(np.sqrt(np.mean(signal*signal))) if signal.size else 0.0
                    if endpoint.frame(rms,len(signal)):
                        break
                    if not endpoint.spoke and len(chunks)>10:
                        chunks=chunks[-10:]
        if cancel_event is not None and cancel_event.is_set():
            return {"text":"","cancelled":True}
        if until_silence and not endpoint.spoke:
            return {"text":"","silent":True,"device":str(info["name"])}
        raw=wake.strongest_channel(np.concatenate(chunks,axis=0)) if chunks else np.zeros(0,dtype=np.float32)
        raw=np.nan_to_num(raw,nan=0.0,posinf=0.0,neginf=0.0)
        peak=float(np.max(np.abs(raw))) if raw.size else 0.0
        rms=float(np.sqrt(np.mean(raw*raw))) if raw.size else 0.0
        result={"device":str(info["name"]),"peak":peak,"rms":rms,"samples":int(raw.size),"channels":channels,"rate":rate,"text":""}
        if not raw.size or peak<.0001 or rms<.00001:
            return {**result,"error":"No usable signal from "+str(info["name"])+". Check its Windows Sound input meter, mute and microphone privacy; select another native input in Voice settings if needed."}
        # Improve quiet but real signals, never amplify silence into a transcription.
        audio=raw*min(12.0,0.15/max(peak,1e-8)) if peak<0.03 else raw
        if rate!=16000:
            audio=np.interp(np.arange(int(len(audio)*16000/rate))*rate/16000,np.arange(len(audio)),audio).astype(np.float32)
        if not speech.available():
            return {**result,"error":"Microphone works, but offline speech recognition is missing. Run install-voice.bat."}
        if cancel_event is not None and cancel_event.is_set():
            return {"text": "", "cancelled": True}
        settings=store.get_settings()
        started = time.monotonic()
        try:
            out=speech.transcribe_full(audio,settings.get("whisper_model","base.en"),"cpu",settings.get("language") or "en")
        except Exception as exc:
            return {**result,"error":"Windows captured audio, but Whisper failed: "+str(exc)[:250]}
        if cancel_event is not None and cancel_event.is_set():
            return {"text": "", "cancelled": True}
        return {**result,"text":out["text"],"transcribe_ms":round((time.monotonic()-started)*1000)}
    finally:
        if not was_paused:
            wake.set_paused(False)
        _lock.release()
