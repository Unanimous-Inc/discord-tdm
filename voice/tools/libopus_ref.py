#!/usr/bin/env python3
"""libopus through ctypes: the reference the Tandem FFI program will be held to.

Nothing here is Tandem's. This is the C library itself, called the way the
runtime will have to call it -- a 16-bit PCM array in, a byte array out -- so the
expected values it prints are the values the Tandem program must reproduce once
the runtime grows a foreign-function door.

  python3 voice/tools/libopus_ref.py                 # version and a silence frame
  python3 voice/tools/libopus_ref.py --json          # the same, machine-readable

The pinned settings are what Discord sends: 48 kHz, 2 channels, 20 ms frames
(960 samples per channel), OPUS_APPLICATION_AUDIO, and the encoder's own
defaults for everything else. Defaults on purpose: every control the program
would have to set through a variadic FFI call is one more symbol the door has to
carry, and one more thing that can differ between two runs.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import hashlib
import json
import sys

RATE = 48000
CHANNELS = 2
FRAME_SAMPLES = 960          # 20 ms at 48 kHz
OPUS_APPLICATION_AUDIO = 2049
OPUS_OK = 0
MAX_FRAME_BYTES = 4000


def load() -> ctypes.CDLL:
    name = ctypes.util.find_library("opus") or "libopus.so.0"
    lib = ctypes.CDLL(name)
    lib.opus_get_version_string.restype = ctypes.c_char_p
    lib.opus_encoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.c_int,
                                        ctypes.POINTER(ctypes.c_int)]
    lib.opus_encoder_create.restype = ctypes.c_void_p
    lib.opus_encode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int16),
                                ctypes.c_int, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int32]
    lib.opus_encode.restype = ctypes.c_int32
    lib.opus_encoder_destroy.argtypes = [ctypes.c_void_p]
    lib.opus_encoder_destroy.restype = None
    lib.opus_decoder_create.argtypes = [ctypes.c_int32, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    lib.opus_decoder_create.restype = ctypes.c_void_p
    lib.opus_decode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int32,
                                ctypes.POINTER(ctypes.c_int16), ctypes.c_int, ctypes.c_int]
    lib.opus_decode.restype = ctypes.c_int
    lib.opus_decoder_destroy.argtypes = [ctypes.c_void_p]
    lib.opus_decoder_destroy.restype = None
    return lib


class Encoder:
    def __init__(self, lib: ctypes.CDLL, rate: int = RATE, channels: int = CHANNELS,
                 application: int = OPUS_APPLICATION_AUDIO) -> None:
        err = ctypes.c_int(0)
        self.lib = lib
        self.rate = rate
        self.channels = channels
        self.handle = lib.opus_encoder_create(rate, channels, application, ctypes.byref(err))
        if err.value != OPUS_OK or not self.handle:
            raise RuntimeError("opus_encoder_create failed: %d" % err.value)

    def encode(self, pcm: list[int]) -> bytes:
        """One frame. `pcm` is interleaved int16, frame_samples * channels long."""
        buf = (ctypes.c_int16 * len(pcm))(*pcm)
        out = (ctypes.c_ubyte * MAX_FRAME_BYTES)()
        n = self.lib.opus_encode(self.handle, buf, FRAME_SAMPLES, out, MAX_FRAME_BYTES)
        if n < 0:
            raise RuntimeError("opus_encode failed: %d" % n)
        return bytes(out[:n])

    def close(self) -> None:
        if self.handle:
            self.lib.opus_encoder_destroy(self.handle)
            self.handle = None

    def __enter__(self) -> "Encoder":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class Decoder:
    def __init__(self, lib: ctypes.CDLL, rate: int = RATE, channels: int = CHANNELS) -> None:
        err = ctypes.c_int(0)
        self.lib = lib
        self.channels = channels
        self.handle = lib.opus_decoder_create(rate, channels, ctypes.byref(err))
        if err.value != OPUS_OK or not self.handle:
            raise RuntimeError("opus_decoder_create failed: %d" % err.value)

    def decode(self, frame: bytes, frame_samples: int = FRAME_SAMPLES) -> list[int]:
        buf = (ctypes.c_ubyte * len(frame)).from_buffer_copy(frame)
        out = (ctypes.c_int16 * (frame_samples * self.channels))()
        n = self.lib.opus_decode(self.handle, buf, len(frame), out, frame_samples, 0)
        if n < 0:
            raise RuntimeError("opus_decode failed: %d" % n)
        return list(out[:n * self.channels])

    def close(self) -> None:
        if self.handle:
            self.lib.opus_decoder_destroy(self.handle)
            self.handle = None

    def __enter__(self) -> "Decoder":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def silence_frame() -> dict:
    """The acceptance vector: one 20 ms frame of digital silence."""
    lib = load()
    with Encoder(lib) as encoder:
        frame = encoder.encode([0] * (FRAME_SAMPLES * CHANNELS))
    return {
        "rate": RATE,
        "channels": CHANNELS,
        "frame_samples": FRAME_SAMPLES,
        "application": OPUS_APPLICATION_AUDIO,
        "length": len(frame),
        "sha256": hashlib.sha256(frame).hexdigest(),
        "hex": frame.hex(),
        "libopus": lib.opus_get_version_string().decode(),
    }


def tone_frame() -> dict:
    """The second acceptance vector: one 20 ms frame of a 440 Hz tone.

    The PCM is built with sin() and rounded, exactly as the Tandem program will
    build it, and the PCM digest is printed beside the frame digest so a
    mismatch says which side moved.
    """
    import math
    lib = load()
    pcm: list[int] = []
    for i in range(FRAME_SAMPLES):
        value = math.sin(2 * math.pi * 440.0 * i / RATE) * 0.5 * 32767.0
        sample = int(round(value))
        for _ in range(CHANNELS):
            pcm.append(sample)
    with Encoder(lib) as encoder:
        frame = encoder.encode(pcm)
    return {
        "rate": RATE,
        "channels": CHANNELS,
        "frame_samples": FRAME_SAMPLES,
        "application": OPUS_APPLICATION_AUDIO,
        "pcm_sha256": hashlib.sha256(
            b"".join(int(v).to_bytes(2, "little", signed=True) for v in pcm)).hexdigest(),
        "length": len(frame),
        "sha256": hashlib.sha256(frame).hexdigest(),
        "hex": frame.hex(),
        "libopus": lib.opus_get_version_string().decode(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tone", action="store_true", help="the 440 Hz vector instead of silence")
    args = ap.parse_args()
    vector = tone_frame() if args.tone else silence_frame()
    if args.json:
        print(json.dumps(vector, indent=2))
        return 0
    print("libopus: %s" % vector["libopus"])
    print("%d Hz, %d ch, %d samples (%.0f ms), OPUS_APPLICATION_AUDIO"
          % (vector["rate"], vector["channels"], vector["frame_samples"],
             1000.0 * vector["frame_samples"] / vector["rate"]))
    label = "tone frame" if "pcm_sha256" in vector else "silence frame"
    if "pcm_sha256" in vector:
        print("pcm sha256: %s" % vector["pcm_sha256"])
    print("%s: %d bytes, sha256 %s" % (label, vector["length"], vector["sha256"]))
    print("hex: %s" % vector["hex"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
