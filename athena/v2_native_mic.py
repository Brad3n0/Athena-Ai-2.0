"""Explicit short, local-only microphone diagnostic and push-to-speak.
No audio is written to disk. No background recording or browser permission override.
"""
from __future__ import annotations
import queue
import threading
import time
from . import store, wake, speech

_lock=threading.Lock()

def capture(device=None, seconds=5):
    if not _lock.acquire(blocking=False):
        raise RuntimeError("A Windows microphone capture is already running")
    was_paused=wake.paused()
    try:
        wake.set_paused(True)
        # Allow the background listener to release its stream.
        time.sleep(0.65)
        import numpy as np
        import sounddevice as sd
        selected,rate=wake.input_config(sd,device)
        info=sd.query_devices(selected,"input")
        frames=queue.Queue(maxsize=300)
        def cb(indata,count,t,status):
            try:frames.put_nowait(indata[:,0].copy())
            except queue.Full:pass
        chunks=[]
        deadline=time.monotonic()+seconds
        with sd.InputStream(device=selected,samplerate=rate,channels=1,dtype="float32",blocksize=int(rate*.05),callback=cb):
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                try:chunks.append(frames.get(timeout=min(.2,max(.01,deadline-time.monotonic()))))
                except queue.Empty:pass
        raw=np.concatenate(chunks) if chunks else np.zeros(0,dtype=np.float32)
        peak=float(np.max(np.abs(raw))) if raw.size else 0.0
        result={"device":str(info["name"]),"peak":peak,"samples":int(raw.size),"text":""}
        if not raw.size or peak<.001:
            return {**result,"error":"Windows input produced no usable signal. Check selected input, headset mute and Windows microphone privacy."}
        audio=raw
        if rate!=16000:
            audio=np.interp(np.arange(int(len(raw)*16000/rate))*rate/16000,np.arange(len(raw)),raw).astype(np.float32)
        if not speech.available():
            return {**result,"error":"Microphone works, but offline speech recognition is missing. Run install-voice.bat."}
        settings=store.get_settings()
        try:
            out=speech.transcribe_full(audio,settings.get("whisper_model","base.en"),"cpu",settings.get("language") or "en")
        except Exception as exc:
            return {**result,"error":"Windows captured audio, but Whisper failed: "+str(exc)[:250]}
        return {**result,"text":out["text"]}
    finally:
        if not was_paused:
            wake.set_paused(False)
        _lock.release()
