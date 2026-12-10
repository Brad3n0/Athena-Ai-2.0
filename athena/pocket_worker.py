"""Optional local Pocket TTS worker. Isolated from Athena's core Python dependencies."""
import base64
import contextlib
import io
import json
import os
import sys
import wave
from pathlib import Path

VOICES = ("eve", "jane", "mary")
ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "models" / "pocket-voice"
os.environ["HF_HOME"] = str(PACK / "hf")
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")

def load():
    import torch
    from pocket_tts import TTSModel
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    model = TTSModel.load_model(language="english")
    states = {voice: model.get_state_for_audio_prompt(voice) for voice in VOICES}
    return model, states

def synthesize(model, states, text, voice):
    import numpy as np
    if voice not in states or not text.strip() or len(text) > 2000:
        raise ValueError("Invalid voice or speech text")
    samples = model.generate_audio(states[voice], text, copy_state=True).detach().cpu().numpy().reshape(-1)
    pcm = (np.clip(samples, -1, 1)*32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(model.sample_rate)); w.writeframes(pcm)
    return buf.getvalue()

def main():
    preparing = "--prepare" in sys.argv
    if preparing:
        os.environ.pop("HF_HUB_OFFLINE", None)
    else:
        os.environ["HF_HUB_OFFLINE"] = "1"
    out = sys.stdout
    with contextlib.redirect_stdout(sys.stderr):
        model, states = load()
        if preparing:
            for voice in VOICES:
                if len(synthesize(model, states, "Hello, I'm Athena.", voice)) <= 44:
                    raise RuntimeError("Empty voice output")
            (PACK / "ready").write_text("4.0.1", encoding="utf-8")
            return
    for line in sys.stdin:
        try:
            req = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                wav = synthesize(model, states, req["text"], req["voice"])
            result = {"audio": base64.b64encode(wav).decode("ascii")}
        except Exception:
            result = {"error": "Local voice synthesis failed."}
        print(json.dumps(result), file=out, flush=True)

if __name__ == "__main__":
    main()
