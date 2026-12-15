"""Offline, CPU-only streaming keyword detection. No audio is saved or uploaded."""
from collections import deque
from pathlib import Path
import shutil
import tarfile
import tempfile
import urllib.request

MODEL = "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/" + MODEL + ".tar.bz2"
FILES = ("tokens.txt", "bpe.model", *(
    part + "-epoch-12-avg-2-chunk-16-left-64.int8.onnx"
    for part in ("encoder", "decoder", "joiner")
))


def model_dir():
    from . import store
    return store.DATA_DIR / "wake-model" / MODEL


def ready(root):
    return all((root / name).is_file() and (root / name).stat().st_size > 0 for name in FILES)


def install():
    """Run only during setup; extract only the expected regular model files."""
    root = model_dir()
    if not ready(root):
        root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root.parent) as directory:
            stage = Path(directory)
            archive = stage / "model.tar.bz2"
            with urllib.request.urlopen(URL, timeout=60) as response, archive.open("wb") as out:
                shutil.copyfileobj(response, out)
            with tarfile.open(archive, "r:bz2") as bundle:
                for name in FILES:
                    member = bundle.getmember(MODEL + "/" + name)
                    if not member.isfile() or not 0 < member.size < 32 * 1024 * 1024:
                        raise ValueError("Invalid wake model file: " + name)
                    with bundle.extractfile(member) as source, (stage / name).open("wb") as out:
                        shutil.copyfileobj(source, out)
            root.mkdir(parents=True, exist_ok=True)
            for name in FILES:
                (stage / name).replace(root / name)
    KeywordDetector(root)


class KeywordDetector:
    def __init__(self, root=None):
        import sherpa_onnx
        import sentencepiece
        root = Path(root) if root is not None else model_dir()
        if not ready(root):
            raise RuntimeError("Dedicated wake model missing; run install-voice.bat")
        sp = sentencepiece.SentencePieceProcessor(model_file=str(root / "bpe.model"))
        pieces = sp.encode("HEY ATHENA", out_type=str)
        symbols = {line.rsplit(maxsplit=1)[0] for line in
                   (root / "tokens.txt").read_text(encoding="utf-8").splitlines() if line.strip()}
        if not pieces or any(p not in symbols or p == "<unk>" for p in pieces):
            raise RuntimeError("Wake phrase could not be tokenized")
        keywords = root / "athena-keywords.txt"
        keywords.write_text(" ".join(pieces) + " @HEY_ATHENA\n", encoding="utf-8")
        self.spotter = sherpa_onnx.KeywordSpotter(
            tokens=str(root / FILES[0]), encoder=str(root / FILES[2]),
            decoder=str(root / FILES[3]), joiner=str(root / FILES[4]),
            keywords_file=str(keywords), num_threads=1, provider="cpu",
            keywords_threshold=0.30, keywords_score=1.2,
        )
        self.reset()

    def reset(self):
        self.stream = self.spotter.create_stream()

    def feed(self, samples, rate):
        self.stream.accept_waveform(rate, samples)
        while self.spotter.is_ready(self.stream):
            self.spotter.decode_stream(self.stream)
            if self.spotter.get_result(self.stream):
                self.spotter.reset_stream(self.stream)
                return True
        return False


class WakeCapture:
    """Bounded pre-roll plus post-wake command audio. Feed 30ms native mic blocks."""
    def __init__(self, detector):
        self.detector = detector
        self.reset()

    def reset(self):
        self.detector.reset()
        self.history = deque(maxlen=100)
        self.captured = None
        self.after = self.quiet = 0
        self.noise = 0.00035

    def feed(self, chunk, rate):
        import numpy as np
        chunk = np.nan_to_num(np.asarray(chunk, dtype=np.float32), copy=True)
        rms = float(np.sqrt(np.mean(chunk * chunk))) if chunk.size else 0.0
        threshold = max(0.00035, min(0.018, self.noise * 2.2))
        if self.captured is None:
            self.history.append(chunk)
            if rms < threshold:
                self.noise = 0.97 * self.noise + 0.03 * rms
            if not self.detector.feed(chunk, rate):
                return None
            self.captured = list(self.history)
            self.after = self.quiet = 0
            return None
        self.captured.append(chunk)
        self.after += 1
        self.quiet = self.quiet + 1 if rms < threshold else 0
        if (self.after >= 16 and self.quiet >= 15) or self.after >= 150:
            audio = np.concatenate(self.captured)
            self.reset()
            return audio
        return None
