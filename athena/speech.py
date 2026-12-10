"""Offline speech-to-text using faster-whisper (optional dependency)."""
from __future__ import annotations

import threading

_lock = threading.Lock()
_model = None
_model_key: tuple[str, str] | None = None


def available() -> bool:
    try:
        import faster_whisper  # noqa: F401
    except Exception:
        return False
    return True


def _get_model(name: str, device: str):
    global _model, _model_key
    from faster_whisper import WhisperModel

    key = (name, device)
    if _model is None or _model_key != key:
        compute = "float16" if device == "cuda" else "int8"
        _model = WhisperModel(name, device=device, compute_type=compute, cpu_threads=2, num_workers=1)
        _model_key = key
    return _model


def model_for(model_name: str, language: str) -> str:
    """English-only models (*.en) can't hear other languages, so switch to the multilingual one of the same size."""
    if language and language != "en" and model_name.endswith(".en"):
        return model_name[:-3]
    return model_name



def decode_compatible(path):
    """Decode an audio file using only PyAV's stable public arguments."""
    import av
    import numpy as np

    chunks = []
    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    with av.open(path, mode="r") as container:
        for frame in container.decode(audio=0):
            for converted in resampler.resample(frame):
                chunks.append(converted.to_ndarray().reshape(-1))
        for converted in resampler.resample(None):
            chunks.append(converted.to_ndarray().reshape(-1))
    if not chunks:
        raise ValueError("No audio samples were decoded")
    return np.ascontiguousarray(np.concatenate(chunks), dtype=np.float32)

def transcribe_full(path, model_name: str = "base.en", device: str = "cpu", language: str = "en") -> dict:
    """Returns {"text", "language"}. language: "en", "auto" (detect) or a code like "es"."""
    name = model_for(model_name, language)
    with _lock:  # one transcription at a time keeps memory predictable
        model = _get_model(name, device)
        hint = "en" if name.endswith(".en") else (None if language in ("", "auto") else language)
        kwargs = dict(language=hint, beam_size=1, vad_filter=True,
                      vad_parameters={"threshold":0.35,"min_speech_duration_ms":150})
        try:
            segments, info = model.transcribe(path, **kwargs)
        except TypeError as exc:
            if "metadata_errors" not in str(exc):
                raise
            # Faster-Whisper 1.2.1 passes a keyword removed by PyAV 19.
            # Decode locally to 16 kHz mono and pass samples instead of a filename.
            if not isinstance(path, (str, bytes)) and not hasattr(path, "__fspath__") and not hasattr(path, "read"):
                raise
            segments, info = model.transcribe(decode_compatible(path), **kwargs)
        text = " ".join(seg.text.strip() for seg in segments).strip()
        return {"text": text, "language": hint or getattr(info, "language", None) or "en"}


def transcribe(path: str, model_name: str = "base.en", device: str = "cpu") -> str:
    return transcribe_full(path, model_name, device)["text"]


def preload(model_name: str = "base.en", device: str = "cpu") -> None:
    """Download + load the model now (used by the installer so it works offline later)."""
    with _lock:
        _get_model(model_name, device)
