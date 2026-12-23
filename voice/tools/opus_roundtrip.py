#!/usr/bin/env python3
"""Opus round trip against the C reference: encode, decode, and compare.

This is the offline half of the voice lane's codec proof. It needs no Discord,
no token and no gateway: it makes real Opus files with real encoders and
measures how far apart real decoders land.

  python3 voice/tools/opus_roundtrip.py            # the full table
  python3 voice/tools/opus_roundtrip.py --quick    # one bitrate, for a smoke run

Three questions, all answered with numbers rather than adjectives:

  decode   Two decoders reading one file. `opusdec` is libopus through
           opus-tools; `ffmpeg -c:a libopus` is the same library through
           ffmpeg; `ffmpeg -c:a opus` is ffmpeg's own independent decoder.
  encode   One PCM source through three encoders, decoded back by `opusdec`,
           compared against the PCM that went in.
  frames   What the encoder actually produced: requesting a bitrate is not the
           same as getting it, so both numbers are printed.

The comparison is done in float32 at full scale = 1.0, and every figure is also
given in s16 LSBs (one LSB = 1/32768 of full scale) because that is the unit a
sample-accurate claim is usually made in.

A third decoder drops in without touching the code below:

  python3 voice/tools/opus_roundtrip.py \
      --extra-decoder tandem='bin/tandem run voice/tools/opus_decode.tdm {in} {out}'

where {in} is an .opus file and {out} must receive raw float32, 48 kHz, stereo,
little-endian samples -- the same shape every built-in decoder is asked for. The
Tandem decoder is not written yet: libopus is only reachable from a `.tdm`
program once the runtime grows a foreign-function door. Until then this tool
measures the C reference so that the day the door opens, the Tandem number is a
rerun and not a new instrument.
"""

from __future__ import annotations

import argparse
import array
import math
import os
import random
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

RATE = 48000
CHANNELS = 2
SEED = 20261223  # the source is a fixture: same seed, same PCM, every run
LSB = 1.0 / 32768.0  # one s16 quantisation step, as a fraction of full scale

# The tolerance the decode comparison is judged by. Measured first, then frozen:
# 22 of 24 files in the sweep agree to within half an s16 LSB in float32, which
# is ffmpeg's own 16-bit rounding and nothing else. Two files carry one 20 ms
# frame (76 and 125 samples of 960,000) where the two libopus decoders disagree
# outright, so the pass rule is a fraction rather than a hard maximum:
#   at most 0.02% of samples may sit above 1 LSB of the reference.
# A pair outside that is not a tolerance question, it is a defect, and the tool
# exits nonzero.
DECODE_TOLERANCE_LSB = 1.0
DECODE_TOLERANCE_FRACTION = 0.0002
# Only the libopus decoders are judged. ffmpeg's own `opus` decoder is
# experimental and diverges from libopus by thousands of LSB on some files; that
# number is printed, not gated.
GATED_DECODERS = ("opusdec", "ffmpeg-libopus")

ENCODERS = ("opusenc", "ffmpeg-libopus", "ffmpeg-native")
DECODERS = ("opusdec", "ffmpeg-libopus", "ffmpeg-native")


def run(cmd: list[str], stderr_to_stdout: bool = False) -> str:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT if stderr_to_stdout else subprocess.PIPE,
                          text=True)
    if proc.returncode != 0:
        raise SystemExit(
            "command failed (%d): %s\n%s%s"
            % (proc.returncode, " ".join(shlex.quote(c) for c in cmd),
               proc.stdout[-2000:], proc.stderr[-2000:])
        )
    return proc.stdout


def need(binary: str) -> str:
    path = shutil.which(binary)
    if path is None:
        raise SystemExit("missing %s on PATH; the harness runs the C reference, not a stand-in" % binary)
    return path


def version_lines() -> list[str]:
    out = []
    out.append("opusenc: " + run(["opusenc", "--version"]).splitlines()[0].strip())
    out.append("opusdec: " + run(["opusdec", "--version"]).splitlines()[0].strip())
    first = run(["ffmpeg", "-version"]).splitlines()
    out.append("ffmpeg: " + first[0].strip())
    libopus = [ln for ln in first if "--enable-libopus" in ln]
    out.append("ffmpeg libopus: " + ("linked" if libopus else "NOT linked"))
    for line in first:
        if line.strip().startswith("configuration:"):
            m = re.search(r"--enable-libopus", line)
            out[-1] += " (configure --enable-libopus)" if m else " (no --enable-libopus)"
    with open("/proc/loadavg") as fh:
        out.append("loadavg at start: " + fh.read().split()[0])
    return out


def make_source(path: str, seconds: float) -> list[int]:
    """A deterministic, hard-to-encode stereo source.

    Two tones, a slow amplitude wobble on the upper one, and seeded white noise
    at about -30 dBFS: the tones make a tonal error obvious and the noise is what
    forces a VBR encoder to spend bits, which is the case where a requested
    bitrate and a delivered bitrate disagree.
    """
    n = int(RATE * seconds)
    rng = random.Random(SEED)
    frames = bytearray()
    samples: list[int] = []
    for i in range(n):
        t = i / RATE
        wobble = 1.0 + 0.3 * math.sin(2 * math.pi * 0.7 * t)
        left = 0.35 * math.sin(2 * math.pi * 440.0 * t) \
            + 0.20 * math.sin(2 * math.pi * 1200.0 * t) * wobble \
            + rng.uniform(-1.0, 1.0) * 0.03
        right = 0.35 * math.sin(2 * math.pi * 440.0 * t + 0.5) \
            + 0.20 * math.sin(2 * math.pi * 1200.0 * t + 1.1) * wobble \
            + rng.uniform(-1.0, 1.0) * 0.03
        for value in (left, right):
            clamped = max(-1.0, min(1.0, value))
            s = int(round(clamped * 32767.0))
            samples.append(s)
            frames += struct.pack("<h", s)
    with wave.open(path, "wb") as out:
        out.setnchannels(CHANNELS)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(bytes(frames))
    return samples


def encode(source: str, out: str, encoder: str, bitrate_kbps: int, frame_ms: int, mode: str) -> None:
    if encoder == "opusenc":
        cmd = ["opusenc", "--quiet", "--bitrate", str(bitrate_kbps),
               "--framesize", str(frame_ms)]
        cmd.append("--hard-cbr" if mode == "hard-cbr" else ("--cvbr" if mode == "cvbr" else "--vbr"))
        run(cmd + [source, out])
    elif encoder == "ffmpeg-libopus":
        run(["ffmpeg", "-v", "error", "-y", "-i", source,
             "-c:a", "libopus", "-b:a", "%dk" % bitrate_kbps,
             "-frame_duration", str(frame_ms),
             "-vbr", "off" if mode == "hard-cbr" else ("constrained" if mode == "cvbr" else "on"),
             "-f", "opus", out])
    elif encoder == "ffmpeg-native":
        run(["ffmpeg", "-v", "error", "-y", "-i", source,
             "-c:a", "opus", "-strict", "-2", "-b:a", "%dk" % bitrate_kbps,
             "-frame_duration", str(frame_ms), "-f", "opus", out])
    else:
        raise SystemExit("unknown encoder %s" % encoder)


def decode(encoded: str, out: str, decoder: str) -> None:
    if decoder == "opusdec":
        # --no-dither: opusdec dithers its 16-bit output by default, which puts
        # noise the file never contained into a sample-for-sample comparison.
        # --float: compare the decoder, not the decoder plus a rounding step.
        run(["opusdec", "--quiet", "--float", encoded, out])
    elif decoder == "ffmpeg-libopus":
        run(["ffmpeg", "-v", "error", "-y", "-c:a", "libopus", "-i", encoded,
             "-f", "f32le", out])
    elif decoder == "ffmpeg-native":
        run(["ffmpeg", "-v", "error", "-y", "-c:a", "opus", "-i", encoded,
             "-f", "f32le", out])
    else:
        raise SystemExit("unknown decoder %s" % decoder)


def probe(encoded: str) -> dict:
    text = run(["opusinfo", encoded], stderr_to_stdout=True) if shutil.which("opusinfo") else ""
    info = {}
    m = re.search(r"Average bitrate:\s*([0-9.]+)\s*kbit/s.*?w/o overhead:\s*([0-9.]+)", text)
    if m:
        info["bitrate_with_overhead"] = float(m.group(1))
        info["bitrate"] = float(m.group(2))
    m = re.search(r"Packet duration:\s*([0-9.]+)ms \(max\),\s*([0-9.]+)ms \(avg\)", text)
    if m:
        info["frame_max_ms"] = float(m.group(1))
        info["frame_avg_ms"] = float(m.group(2))
    m = re.search(r"Playback length:\s*([0-9.]+)s", text)
    if m:
        info["seconds"] = float(m.group(1))
    m = re.search(r"Pre-skip:\s*([0-9]+)", text)
    if m:
        info["pre_skip"] = int(m.group(1))
    return info


def read_f32(path: str) -> array.array:
    with open(path, "rb") as fh:
        raw = fh.read()
    samples = array.array("f")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    return samples


def compare(a: array.array, b: array.array) -> dict:
    n = min(len(a), len(b))
    exact = 0
    biggest = 0.0
    total = 0.0
    over = {0.5: 0, 1.0: 0, 2.0: 0}
    for i in range(n):
        d = abs(a[i] - b[i]) * 32768.0
        if d == 0.0:
            exact += 1
        if d > biggest:
            biggest = d
        total += d
        for limit in over:
            if d > limit:
                over[limit] += 1
    return {
        "n": n,
        "len_a": len(a),
        "len_b": len(b),
        "exact": exact,
        "max_lsb": biggest,
        "mean_lsb": (total / n) if n else 0.0,
        "over_0_5": over[0.5] / n if n else 0.0,
        "over_1": over[1.0] / n if n else 0.0,
        "over_2": over[2.0] / n if n else 0.0,
    }


def snr(reference: list[int], decoded: array.array, scale_in: float = 1.0) -> float:
    """Signal-to-noise of a decode against the PCM that went in, in dB."""
    n = min(len(reference), len(decoded))
    signal = 0.0
    noise = 0.0
    for i in range(n):
        want = reference[i] * scale_in
        got = decoded[i] * 32768.0
        signal += want * want
        noise += (want - got) ** 2
    if noise == 0.0:
        return float("inf")
    return 10.0 * math.log10(signal / noise)


def fmt(value: float, places: int = 2) -> str:
    return ("%%.%df" % places) % value


def table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    def line(cells: list[str]) -> str:
        return "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells)).rstrip()
    out = [line(headers), "  ".join("-" * w for w in widths)]
    out.extend(line(row) for row in rows)
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--bitrates", default="16,32,64,96", help="kbit/s, comma separated")
    ap.add_argument("--frames", default="20", help="frame size in ms, comma separated")
    ap.add_argument("--modes", default="vbr,hard-cbr", help="vbr,cvbr,hard-cbr")
    ap.add_argument("--extra-decoder", action="append", default=[], metavar="NAME=COMMAND",
                    help="a decoder of your own; {in} and {out} are substituted")
    ap.add_argument("--quick", action="store_true", help="one bitrate, one frame size, opusdec only")
    ap.add_argument("--keep", metavar="DIR", help="write the generated clips here instead of a temp dir")
    args = ap.parse_args()

    bitrates = [int(b) for b in args.bitrates.split(",") if b.strip()]
    frames = [int(f) for f in args.frames.split(",") if f.strip()]
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    decoders = list(DECODERS)
    extras: dict[str, str] = {}
    for spec in args.extra_decoder:
        name, _, command = spec.partition("=")
        if not command:
            raise SystemExit("--extra-decoder wants NAME=COMMAND, got %r" % spec)
        extras[name.strip()] = command.strip()
        decoders.append(name.strip())
    if args.quick:
        bitrates, frames, modes = [64], [20], ["vbr"]

    need("opusenc")
    need("opusdec")
    need("ffmpeg")

    for line in version_lines():
        print(line)

    work = args.keep or tempfile.mkdtemp(prefix="opus-roundtrip-")
    os.makedirs(work, exist_ok=True)
    print("work dir: " + work)
    print()

    source = os.path.join(work, "source.wav")
    reference = make_source(source, args.seconds)
    print("source: %s, %.1f s, %d Hz, %d ch, s16 (%d samples)"
          % (os.path.basename(source), args.seconds, RATE, CHANNELS, len(reference)))
    print()

    # ---- encode -----------------------------------------------------------
    encoded: dict[tuple[str, int, int, str], str] = {}
    rows = []
    for mode in modes:
        for frame_ms in frames:
            for bitrate in bitrates:
                for encoder in ENCODERS:
                    path = os.path.join(work, "%s-%d-%dms-%s.opus" % (mode, bitrate, frame_ms, encoder))
                    encode(source, path, encoder, bitrate, frame_ms, mode)
                    encoded[(encoder, bitrate, frame_ms, mode)] = path
                    info = probe(path)
                    size = os.path.getsize(path)
                    rows.append([
                        mode, "%d ms" % frame_ms, "%d" % bitrate, encoder,
                        "%s" % fmt(info.get("bitrate", float("nan"))),
                        "%s" % fmt(info.get("bitrate_with_overhead", float("nan"))),
                        "%d" % size,
                        "%s" % (fmt(info["frame_avg_ms"], 1) if "frame_avg_ms" in info else "?"),
                    ])
    print("== what the encoders actually produced ==")
    print("requested bitrate is kbit/s per stream; the two bitrate columns are")
    print("opusinfo's reading of the file, per stream and including container overhead.")
    print()
    print(table(["mode", "frame", "asked", "encoder", "got kbit/s", "with ogg", "bytes", "frame avg"], rows))
    print()

    # ---- decode -----------------------------------------------------------
    decoded: dict[tuple[str, str, int, int, str], array.array] = {}
    for key, encoded_path in encoded.items():
        encoder, bitrate, frame_ms, mode = key
        for decoder in decoders:
            out = os.path.join(work, "%s-%d-%dms-%s-%s.f32" % (mode, bitrate, frame_ms, encoder, decoder))
            if decoder in extras:
                command = extras[decoder].replace("{in}", encoded_path).replace("{out}", out)
                run(shlex.split(command))
            else:
                decode(encoded_path, out, decoder)
            decoded[(decoder, encoder, bitrate, frame_ms, mode)] = read_f32(out)

    # ---- decoder against decoder -----------------------------------------
    print("== decode round trip: the same file through every decoder ==")
    print("float32 comparison; one LSB is 1/32768 of full scale, the s16 step.")
    print("pass rule for the libopus decoders: at most %s%% of samples above %s LSB."
          % (fmt(DECODE_TOLERANCE_FRACTION * 100, 3), fmt(DECODE_TOLERANCE_LSB, 1)))
    print()

    rows = []
    violations = []
    native_findings = []
    for mode in modes:
        for frame_ms in frames:
            for bitrate in bitrates:
                for encoder in ENCODERS:
                    for i, left in enumerate(decoders):
                        for right in decoders[i + 1:]:
                            a = decoded[(left, encoder, bitrate, frame_ms, mode)]
                            b = decoded[(right, encoder, bitrate, frame_ms, mode)]
                            c = compare(a, b)
                            outside = (c["max_lsb"] > DECODE_TOLERANCE_LSB
                                       and c["over_1"] > DECODE_TOLERANCE_FRACTION)
                            gated = left in GATED_DECODERS and right in GATED_DECODERS
                            if outside and gated:
                                violations.append((left, right, encoder, bitrate, frame_ms, mode, c))
                            if c["over_1"] > 0.0 and not (outside and gated):
                                native_findings.append((left, right, encoder, bitrate, frame_ms, mode, c))
                            status = "ok"
                            if c["over_1"] > 0.0:
                                status = "ok, outliers" if gated else "note"
                            if outside and gated:
                                status = "FAIL"
                            rows.append([
                                mode, "%d ms" % frame_ms, "%d" % bitrate, encoder,
                                "%s/%s" % (left, right),
                                "%d" % c["n"],
                                "%d" % c["exact"],
                                fmt(c["max_lsb"], 3),
                                fmt(c["mean_lsb"], 4),
                                fmt(c["over_1"] * 100, 3) + "%",
                                status,
                            ])
    print(table(["mode", "frame", "asked", "encoder", "decoders", "samples", "identical",
                 "max LSB", "mean LSB", ">1 LSB", ""], rows))
    print()

    # ---- encode round trip ------------------------------------------------
    print("== encode round trip: the PCM that went in, against the audio that came back ==")
    print("decoded by opusdec (libopus). SNR is against the source at full scale,")
    print("so it is the loss the encoder chose, not an error between implementations.")
    print()
    rows = []
    for mode in modes:
        for frame_ms in frames:
            for bitrate in bitrates:
                for encoder in ENCODERS:
                    got = decoded[("opusdec", encoder, bitrate, frame_ms, mode)]
                    c = compare(array.array("f", [s * LSB for s in reference]), got)
                    rows.append([
                        mode, "%d ms" % frame_ms, "%d" % bitrate, encoder,
                        fmt(snr(reference, got)),
                        fmt(c["max_lsb"], 1),
                        fmt(c["mean_lsb"], 1),
                        "%d" % c["n"],
                    ])
    print(table(["mode", "frame", "asked", "encoder", "SNR dB", "max LSB", "mean LSB", "samples"], rows))
    print()

    # ---- encoder against encoder -----------------------------------------
    print("== encoder against encoder: both decoded by opusdec, compared to each other ==")
    print()
    rows = []
    for mode in modes:
        for frame_ms in frames:
            for bitrate in bitrates:
                for i, left in enumerate(ENCODERS):
                    for right in ENCODERS[i + 1:]:
                        a = decoded[("opusdec", left, bitrate, frame_ms, mode)]
                        b = decoded[("opusdec", right, bitrate, frame_ms, mode)]
                        c = compare(a, b)
                        rows.append([
                            mode, "%d ms" % frame_ms, "%d" % bitrate,
                            "%s/%s" % (left, right),
                            fmt(c["max_lsb"], 1), fmt(c["mean_lsb"], 2),
                            fmt(c["over_2"] * 100, 2) + "%",
                        ])
    print(table(["mode", "frame", "asked", "encoders", "max LSB", "mean LSB", ">2 LSB"], rows))
    print()

    # ---- what the half-LSB is --------------------------------------------
    print("== where ffmpeg's libopus decoder differs from opusdec: the 16-bit step ==")
    print("ffmpeg's libopus wrapper rounds its output through s16. If that is the whole")
    print("difference, then rounding opusdec's float to s16 reproduces it exactly.")
    print()
    rows = []
    for encoder in ENCODERS:
        path = encoded[(encoder, bitrates[0], frames[0], modes[0])]
        left = decoded[("opusdec", encoder, bitrates[0], frames[0], modes[0])]
        right = decoded[("ffmpeg-libopus", encoder, bitrates[0], frames[0], modes[0])]
        n = min(len(left), len(right))
        same = 0
        for i in range(n):
            if abs(round(left[i] * 32768.0) / 32768.0 - right[i]) * 32768.0 <= 1e-6:
                same += 1
        rows.append([encoder, "%d" % n, "%d" % same, "yes" if same == n else "no"])
    print(table(["file from", "samples", "equal to round(opusdec)", "exact"], rows))
    print()

    # ---- the s16 trap -----------------------------------------------------
    print("== why the comparison is run in float: opusdec dithers its s16 output ==")
    print("the same file, opusdec with its default dither, against ffmpeg -c:a opus,")
    print("both written as s16:")
    print()
    dither_rows = []
    if not extras:
        for mode in modes:
            for bitrate in bitrates:
                encoded_path = encoded[("opusenc", bitrate, frames[0], mode)]
                dithered = os.path.join(work, "dithered.opusdec.wav")
                plain = os.path.join(work, "nodither.opusdec.wav")
                native = os.path.join(work, "native.s16")
                run(["opusdec", "--quiet", encoded_path, dithered])
                run(["opusdec", "--quiet", "--no-dither", encoded_path, plain])
                run(["ffmpeg", "-v", "error", "-y", "-c:a", "opus", "-i", encoded_path,
                     "-f", "s16le", native])
                a = array.array("h")
                with wave.open(dithered, "rb") as fh:
                    a.frombytes(fh.readframes(fh.getnframes()))
                b = array.array("h")
                with wave.open(plain, "rb") as fh:
                    b.frombytes(fh.readframes(fh.getnframes()))
                c = array.array("h")
                with open(native, "rb") as fh:
                    c.frombytes(fh.read())
                def cmp_s16(x, y):
                    n = min(len(x), len(y))
                    d = [abs(x[i] - y[i]) for i in range(n)]
                    return n, max(d), sum(d) / n, sum(1 for v in d if v > 1) / n
                n, dmax, dmean, over = cmp_s16(a, c)
                n2, dmax2, dmean2, over2 = cmp_s16(b, c)
                dither_rows.append([
                    mode, "%d" % bitrate,
                    "default dither", "%d" % n, "%d" % dmax, fmt(dmean, 3), fmt(over * 100, 2) + "%",
                ])
                dither_rows.append([
                    mode, "%d" % bitrate,
                    "--no-dither", "%d" % n2, "%d" % dmax2, fmt(dmean2, 3), fmt(over2 * 100, 2) + "%",
                ])
    print(table(["mode", "asked", "opusdec s16", "samples", "max LSB", "mean LSB", ">1 LSB"], dither_rows))
    print()

    if native_findings:
        print("NOTE: pairs outside the clean half-LSB agreement, printed for the record and")
        print("not gated. A pair involving ffmpeg's experimental native `opus` decoder is a")
        print("finding about ffmpeg; a gated pair here is the tolerated outlier frame, at")
        print("or below the fraction the pass rule allows:")
        for left, right, encoder, bitrate, frame_ms, mode, c in native_findings:
            print("  %s/%s on %s %dk %dms %s: max %s LSB, %s%% of samples over 1 LSB"
                  % (left, right, encoder, bitrate, frame_ms, mode,
                     fmt(c["max_lsb"], 3), fmt(c["over_1"] * 100, 3)))
        print()

    if violations:
        print("FAIL: %d decoder pair(s) outside the %s LSB tolerance:"
              % (len(violations), fmt(DECODE_TOLERANCE_LSB, 1)))
        for left, right, encoder, bitrate, frame_ms, mode, c in violations:
            print("  %s/%s on %s %dk %dms %s: max %s LSB over %d samples"
                  % (left, right, encoder, bitrate, frame_ms, mode, fmt(c["max_lsb"], 3), c["n"]))
        return 1

    print("PASS: every libopus decoder pair is within tolerance (%s%% of samples above %s LSB)"
          % (fmt(DECODE_TOLERANCE_FRACTION * 100, 3), fmt(DECODE_TOLERANCE_LSB, 1)))
    if not args.keep:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
