"""Offline wake listener: streaming keyword spotting first, Whisper after activation or as fallback."""
from __future__ import annotations

import queue
from contextlib import ExitStack
import re
import threading
import time
from typing import Any, Callable

from . import events, v2_voice

PATTERN = re.compile(r"^\s*hey[\s,]+(?:athena|athina|atena|athene|atheena|athenna|a thena|at hena)\b[\s,.!?]*(.*)", re.I)
RATE = 16000
BLOCK = 480  # 30 ms

state: dict[str, Any] = {"running": False, "paused": False, "error": "", "last_heard": "", "last_wake": 0.0, "guard_paused": False}
on_wake: list[Callable[[str], None]] = []
_stop = threading.Event()
_thread: threading.Thread | None = None
_pending_lock = threading.Lock()
_pending = None
_pending_screen = None
_pause_until = 0.0

def take_pending():
    """Deliver a fresh wake command once, including when the browser launches cold."""
    global _pending
    with _pending_lock:
        item, _pending = _pending, None
    return item[1] if item and time.monotonic()-item[0] <= 45 else None

def take_screen(question):
    """A fresh, explicitly requested wake screenshot, consumed once for that question."""
    global _pending_screen
    with _pending_lock:
        item=_pending_screen
        if not item:return None
        if time.monotonic()-item[0]>45:
            _pending_screen=None
            return None
        if item[1]!=question.strip().lower().rstrip(" .!?"):return None
        _pending_screen=None
        return item[2]

def paused():
    return state["paused"] and time.monotonic() < _pause_until

def input_devices():
    import sounddevice as sd
    devices=sd.query_devices()
    hostapis=sd.query_hostapis()
    return [{"index":i,"name":d["name"]+" · "+hostapis[d["hostapi"]]["name"]}
            for i,d in enumerate(devices) if d["max_input_channels"]>0]

def input_config_channels(sd, requested=None):
    device = None if requested in (None,"") else int(requested)
    try:
        info = sd.query_devices(device, "input")
    except Exception as exc:
        raise RuntimeError("Selected microphone is unavailable. Select Windows default or another input in Voice settings.") from exc
    maximum = int(info.get("max_input_channels", 0))
    if maximum < 1:
        raise RuntimeError("Selected device has no microphone input")
    # Native rate and multiple channels first; some interfaces expose their mic on channel 2.
    for channels in dict.fromkeys((min(maximum,8),min(maximum,2),1)):
        for rate in dict.fromkeys((int(info["default_samplerate"]),RATE)):
            try:
                sd.check_input_settings(device=device,channels=channels,dtype="float32",samplerate=rate)
                return device,rate,channels
            except Exception:
                continue
    raise RuntimeError("Selected microphone has no supported input format")

def input_config(sd, requested=None):
    # Preserve the original mono API for any older caller.
    device = None if requested in (None,"") else int(requested)
    info = sd.query_devices(device,"input")
    for rate in dict.fromkeys((RATE,int(info["default_samplerate"]))):
        try:
            sd.check_input_settings(device=device,channels=1,dtype="float32",samplerate=rate)
            return device,rate
        except Exception:
            continue
    raise RuntimeError("Selected microphone has no supported input rate")

def strongest_channel(data):
    import numpy as np
    if data.ndim != 2 or not data.shape[1]:
        return data.reshape(-1)
    energy = np.mean(data.astype(np.float32)**2,axis=0) if data.shape[0] else np.zeros(data.shape[1])
    return data[:,int(np.argmax(energy))].copy()


def available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        import sounddevice  # noqa: F401
    except Exception:
        return False
    return True


def match(text: str) -> str | None:
    """Return the command after the wake word ('' if just the name), or None if not addressed."""
    m = PATTERN.match(text or "")
    if not m:
        return None
    return m.group(1).strip(" .,!?")


def start() -> None:
    global _thread
    if not available():
        state["error"] = "Wake word needs the voice add-on — run install-voice."
        return
    if _thread and _thread.is_alive():
        # Re-enabling during the supervisor's stop/retry period must not leave
        # the setting on with a stopped listener.
        _stop.clear()
        return
    _stop.clear()
    _thread = threading.Thread(target=_supervise, daemon=True, name="athena-wake")
    _thread.start()


def stop() -> None:
    _stop.set()


def set_paused(paused: bool) -> None:
    global _pause_until
    state["paused"] = bool(paused)
    _pause_until = time.monotonic()+25 if paused else 0.0


def _fire(command: str) -> None:
    global _pending,_pending_screen
    now = time.time()
    if now - state["last_wake"] < 2:
        return
    state["last_wake"] = now
    state["wake_count"] = state.get("wake_count", 0) + 1
    state["error"] = ""
    screen=None
    try:
        from . import commands,store,pc
        calls=commands.match(command)
        if store.get_settings().get("screen_enabled",True) and calls and len(calls)==1 and calls[0][0]=="look_at_screen":
            # Capture before the desktop overlay can take focus away from the game.
            screen=pc.screenshot()
    except Exception:
        pass
    with _pending_lock:
        _pending = (time.monotonic(),command)
        _pending_screen=(time.monotonic(),command.strip().lower().rstrip(" .!?"),screen) if screen else None
    events.publish("wake")
    for cb in on_wake:
        try:
            cb(command)
        except Exception as exc:
            state["error"] = "Heard Hey Athena but could not open the window: "+str(exc)[:180]


def _supervise() -> None:
    """Restart failed capture/transcription without restarting Athena's AI engine."""
    while not _stop.is_set():
        try:
            _run()
        except Exception as exc:
            state["error"] = "Wake listener error: "+str(exc)[:180]
        finally:
            state.update(running=False, stream_open=False, guard_paused=False)
        if _stop.wait(2):
            break

def _run() -> None:
    import numpy as np
    import sounddevice as sd
    from faster_whisper import WhisperModel

    model = None
    def transcribe(audio):
        nonlocal model
        if model is None:
            model = WhisperModel("tiny.en", device="cpu", compute_type="int8", cpu_threads=2, num_workers=1)
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        if 0.0001 < peak < 0.03:
            audio = audio * min(12.0, 0.15 / peak)
        segments, _ = model.transcribe(audio, language="en", beam_size=1, vad_filter=False,
                                       condition_on_previous_text=False, no_speech_threshold=0.6)
        return " ".join(s.text for s in segments if getattr(s, "no_speech_prob", 0.0) < 0.85).strip()

    try:
        from .wake_keyword import KeywordDetector, WakeCapture
        keyword = WakeCapture(KeywordDetector())
        state.update(detector="Hey Athena (CPU keyword + local speech backup)", detector_warning="")
    except Exception as exc:
        keyword = None
        state.update(detector="Whisper fallback", detector_warning=str(exc)[:180])
    from .wake_health import StreamHealth
    audio_q: queue.Queue = queue.Queue(maxsize=80)
    # Match the working Windows microphone test's native 50ms stream.
    # Feed the detector its original 30ms chunks so wake timing stays unchanged.
    tail = np.empty(0, dtype=np.float32)
    def callback(indata, frames, t, status):
        nonlocal tail
        if paused() or state['guard_paused']:
            tail = np.empty(0, dtype=np.float32)
            return
        data = strongest_channel(indata)
        if tail.size:
            data = np.concatenate((tail, data))
        offset = 0
        while offset + block <= len(data):
            try:
                audio_q.put_nowait(data[offset:offset + block].copy())
            except queue.Full:
                pass
            offset += block
        tail = data[offset:].copy()

    noise, speech, pre_roll = 0.01, [], []
    in_speech, silence = False, 0
    last_policy = -100.0
    protected = False
    try:
        from . import store
        device,rate,channels,block = None,RATE,1,BLOCK
        selected_setting = None
        requested = store.get_settings().get("custom_v2_wake_device") or ""
        with ExitStack() as streams:
            last_retry = -1e9
            health = StreamHealth(time.monotonic())
            def open_stream():
                nonlocal tail
                tail = np.empty(0, dtype=np.float32)
                return streams.enter_context(sd.InputStream(device=device,samplerate=rate, channels=channels, dtype="float32", blocksize=int(rate*.05), callback=callback))
            def reconnect(reason):
                nonlocal suspended, last_retry, speech, in_speech, pre_roll
                streams.close()
                state["stream_open"] = False
                suspended = True
                last_retry = time.monotonic()
                state["reconnects"] = state.get("reconnects", 0) + 1
                state["microphone_health"] = reason + "; reconnecting"
                speech, in_speech, pre_roll = [], False, []
                if keyword is not None:
                    keyword.reset()
                while not audio_q.empty():
                    try: audio_q.get_nowait()
                    except queue.Empty: break
                _stop.wait(.35)
            state.update(running=True, error="", input_rate=rate, stream_open=False)
            suspended=True
            while not _stop.is_set():
                now = time.monotonic()
                if now - last_policy >= 2:
                    protected = v2_voice.protected()
                    state["guard_paused"] = not v2_voice.wake_allowed(protection=protected)
                    requested = store.get_settings().get("custom_v2_wake_device") or ""
                    last_policy = now
                blocked = paused() or state["guard_paused"]
                if blocked:
                    if not suspended:
                        streams.close()
                        state["stream_open"]=False
                        suspended=True
                        if keyword is not None:
                            keyword.reset()
                    speech,in_speech,pre_roll=[],False,[]
                    while not audio_q.empty():
                        try: audio_q.get_nowait()
                        except queue.Empty: break
                    _stop.wait(0.15)
                    continue
                if not suspended and requested!=selected_setting:
                    streams.close()
                    state["stream_open"]=False
                    suspended=True
                    if keyword is not None:
                        keyword.reset()
                    speech,in_speech,pre_roll=[],False,[]
                    while not audio_q.empty():
                        try: audio_q.get_nowait()
                        except queue.Empty: break
                if suspended:
                    try:
                        device,rate,channels=input_config_channels(sd,requested)
                        block=int(rate*0.03)
                        open_stream()
                    except Exception as exc:
                        streams.close()
                        state["error"]="Wake microphone unavailable: "+str(exc)[:180]
                        _stop.wait(2)
                        continue
                    selected_setting=requested
                    speech, in_speech, pre_roll = [], False, []
                    silence = 0
                    noise=0.00035
                    health = StreamHealth(time.monotonic(), last_retry)
                    state.update(stream_open=True,error="",input_rate=rate,input_device=str(sd.query_devices(device,"input").get("name","Default microphone")),
                                 microphone_health="Waiting for microphone audio", input_peak=0.0)
                    suspended=False
                try:
                    chunk = audio_q.get(timeout=0.5)
                except queue.Empty:
                    if not paused() and not state["guard_paused"]:
                        reason = health.reason(time.monotonic())
                        if reason:
                            reconnect(reason)
                    continue
                if paused() or state["guard_paused"]:
                    speech, in_speech, pre_roll = [], False, []
                    continue
                now = time.monotonic()
                peak = float(np.max(np.abs(chunk))) if chunk.size else 0.0
                level = float(np.sqrt(np.mean(chunk * chunk))) if chunk.size else 0.0
                health.frame(now, peak, level)
                state["input_peak"] = round(peak * 100, 4)
                state["microphone_health"] = ("Audio received" if now - health.last_signal < 3
                                              else "No recent microphone signal")
                reason = health.reason(now)
                if reason:
                    reconnect(reason)
                    continue
                if keyword is not None:
                    try:
                        audio = keyword.feed(chunk, rate)
                    except Exception as exc:
                        keyword = None
                        state.update(detector="Whisper fallback", detector_warning=str(exc)[:180])
                        audio = None
                    if audio is not None:
                        if rate != RATE:
                            audio = np.interp(np.arange(int(len(audio)*RATE/rate))*rate/RATE,
                                              np.arange(len(audio)), audio).astype(np.float32)
                        try:
                            command = match(transcribe(audio))
                        except Exception as exc:
                            state["detector_warning"] = "Wake heard; command transcription failed: " + str(exc)[:140]
                            command = None
                        while not audio_q.empty():
                            try: audio_q.get_nowait()
                            except queue.Empty: break
                        speech, in_speech, pre_roll, silence = [], False, [], 0
                        if not _stop.is_set() and not paused() and v2_voice.wake_allowed():
                            state["last_heard"] = "Hey Athena"
                            state["last_wake_source"] = "keyword"
                            _fire(command if command is not None else "")
                        continue
                    # The keyword model can miss names or accents. Feed the same
                    # bounded speech segments to the existing local CPU backup.
                    # No ambient transcript is retained and only an explicit
                    # spoken greeting can activate it.
                rms = level
                threshold = max(0.00035, min(0.018,noise * 2.2))
                if rms > threshold:
                    if not in_speech:
                        in_speech, speech = True, list(pre_roll)
                    speech.append(chunk)
                    silence = 0
                elif in_speech:
                    speech.append(chunk)
                    silence += 1
                    if silence > 12:  # ~360 ms pause = end of phrase
                        audio = np.concatenate(speech)
                        in_speech, speech = False, []
                        dur = len(audio) / rate
                        if rate != RATE:
                            audio = np.interp(np.arange(int(dur*RATE))*rate/RATE,np.arange(len(audio)),audio).astype(np.float32)
                        if 0.35 < dur < 7:
                            # Let a keyword-confirmed utterance finish on its
                            # own; otherwise use the explicit-address backup.
                            if keyword is not None and keyword.captured is not None:
                                continue
                            try:
                                text = transcribe(audio)
                            except Exception as exc:
                                state["detector_warning"] = "Speech backup failed: " + str(exc)[:140]
                                text = ""
                            state["speech_checks"] = state.get("speech_checks", 0) + 1
                            if keyword is not None:
                                keyword.reset()
                            # Drop stale frames accumulated during CPU transcription.
                            for _ in range(80):
                                try:audio_q.get_nowait()
                                except queue.Empty:break
                            pre_roll=[]
                            # Do not retain ambient conversations. Only show recognized addresses.
                            protected = v2_voice.protected()
                            if _stop.is_set() or paused() or not v2_voice.wake_allowed(protection=protected):
                                continue
                            command = match(text)
                            if command is not None and (not protected or v2_voice.strict_address(text)):
                                state["last_heard"] = "Hey Athena"
                                state["last_wake_source"] = "speech backup"
                                _fire(command)
                else:
                    noise = 0.97 * noise + 0.03 * rms
                    pre_roll = (pre_roll + [chunk])[-10:]
                if in_speech and len(speech) > 7 * rate / block:
                    in_speech, speech = False, []  # too long to be a wake phrase
    except Exception as exc:
        state["error"] = f"Microphone error: {exc}"
    finally:
        state["running"] = False
        state["stream_open"] = False
        state["guard_paused"] = False
