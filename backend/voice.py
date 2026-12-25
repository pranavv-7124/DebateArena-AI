"""Speech for the cast, made on this computer with the Kokoro voice model.

    python -m backend.voice      downloads the model once (about 200 MB)
"""

import hashlib
import io
import os
import re
import sys
import threading
import urllib.request
import wave
from collections import OrderedDict

from backend.config import ROOT
from backend.debate.people import voice_of

FOLDER = ROOT / "models"
SOURCE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL, VOICES = "kokoro-v1.0.fp16.onnx", "voices-v1.0.bin"
CHECKSUMS = {
    MODEL: "c1610a859f3bdea01107e73e50100685af38fff88f5cd8e5c56df109ec880204",
    VOICES: "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}

_engine = None
_lock = threading.Lock()
_cache: OrderedDict[str, bytes] = OrderedDict()


def available() -> bool:
    try:
        import kokoro_onnx  # noqa: F401
    except ImportError:
        return False
    return all((FOLDER / name).exists() for name in CHECKSUMS)


def download() -> None:
    FOLDER.mkdir(exist_ok=True)
    for name, expected in CHECKSUMS.items():
        target = FOLDER / name
        if target.exists():
            continue
        part = target.with_suffix(".part")

        def show(blocks, size, total, name=name):
            done = min(100, blocks * size * 100 // max(total, 1))
            print(f"\r  {name}: {done}%", end="", flush=True)

        urllib.request.urlretrieve(SOURCE + name, part, show)
        print()
        digest = hashlib.sha256()
        with part.open("rb") as file:
            while chunk := file.read(1 << 20):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            part.unlink()
            raise RuntimeError(f"{name} did not download correctly. Try again.")
        part.rename(target)


def pace(text: str) -> float:
    """People do not say every sentence at one speed."""
    words = len(text.split())
    factor = 1.0
    if text.rstrip().endswith("!"):
        factor *= 1.05
    if words <= 5:
        factor *= 0.93  # short lines land harder when they are given room
    elif words >= 26:
        factor *= 1.04
    return factor


def _load():
    global _engine
    if _engine is None:
        import onnxruntime
        from kokoro_onnx import Kokoro

        # The language model is usually writing the next line at the same time, so leave it most cores.
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = max(2, (os.cpu_count() or 4) // 3)
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        session = onnxruntime.InferenceSession(str(FOLDER / MODEL), options, providers=["CPUExecutionProvider"])
        _engine = Kokoro.from_session(session, str(FOLDER / VOICES))
    return _engine


def say(person: str, text: str) -> bytes:
    """One sentence as a WAV file."""
    voice = voice_of(person)
    if voice is None:
        raise KeyError(person)
    text = re.sub(r"\s+", " ", text).strip()
    key = f"{person}|{text}"
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
        import numpy as np

        engine = _load()
        blend = sum(engine.get_voice_style(name) * share for name, share in voice["blend"].items())
        samples, rate = engine.create(
            text, voice=blend.astype(np.float32), speed=voice["speed"] * pace(text), lang=voice["lang"]
        )
        # Bring every speaker to the same loudness, whatever voice they are built from.
        level = float(np.sqrt(np.mean(samples**2))) or 1.0
        samples = np.clip(samples * min(0.09 / level, 0.95 / (float(np.abs(samples).max()) or 1.0)), -1, 1)
        out = io.BytesIO()
        with wave.open(out, "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(rate)
            file.writeframes((samples * 32767).astype("<i2").tobytes())
        _cache[key] = out.getvalue()
        if len(_cache) > 240:
            _cache.popitem(last=False)
        return _cache[key]


if __name__ == "__main__":
    if available():
        print("The voices are already installed.")
    else:
        try:
            download()
        except Exception as error:
            sys.exit(f"The voices could not be downloaded: {error}")
        print("Voices installed.")
