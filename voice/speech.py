"""Render deterministic synthetic utterances as 16 kHz mono PCM on Linux."""

import audioop
import ctypes as c
from pathlib import Path

import espeakng_loader as loader

if not __debug__:
    raise SystemExit("Run without -O")

lib = c.CDLL(loader.get_library_path())
rate = lib.espeak_Initialize(2, 0, str(Path(loader.get_data_path()).parent).encode(), 0)
if rate <= 0 or lib.espeak_SetVoiceByName(b"en-us") != 0:
    raise RuntimeError("eSpeak NG initialization failed")
chunks = []


@c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
def collect(samples, count, events):
    if samples and count:
        chunks.append(c.string_at(samples, count * 2))
    return 0


lib.espeak_SetSynthCallback(collect)
for name, phrase in [
    ("first", "Your order is ready."),
    ("next", "Please come to the front desk."),
]:
    chunks.clear()
    data = phrase.encode()
    if lib.espeak_Synth(data, len(data) + 1, 0, 1, 0, 1, None, None) != 0:
        raise RuntimeError("speech synthesis failed")
    pcm, _ = audioop.ratecv(b"".join(chunks), 2, 1, rate, 16000, None)
    assert audioop.rms(pcm, 2) > 100
    pcm += bytes(-len(pcm) % 1280)
    Path(name + ".pcm").write_bytes(pcm)
    print(name, len(pcm), audioop.rms(pcm, 2))
