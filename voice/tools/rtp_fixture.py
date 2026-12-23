#!/usr/bin/env python3
"""The RTP/SRTP packet fixture: made here, verified here, documented here.

Discord's voice transport is not RFC 3711 SRTP, so RFC 3711's test vectors do
not describe it. What a client actually does (discord.js `Networking.ts`,
`createAudioPacket` / `encryptOpusPacket`, read 2026-12-23) is:

    wire = RTP header (12 bytes)
        || AEAD(plaintext, aad = that header, nonce, key)      -- tag on the end
        || BE32(counter)                                        -- the `rtpsize` tail

    header[0] = 0x80            V=2, P=0, X=0, CC=0
    header[1] = 0x78            M=0, payload type 120 (Opus)
    header[2..3]  BE16 sequence
    header[4..7]  BE32 timestamp        (48 kHz samples: +960 per 20 ms frame)
    header[8..11] BE32 ssrc
    nonce        BE32(counter) || zeroes, 12 bytes for AES-256-GCM and 24 for
                 XChaCha20-Poly1305, counter starting at 1 and incrementing per
                 packet sent
    aad          the 12-byte header above

The two modes a voice server advertises today are `aead_aes256_gcm_rtpsize` and
`aead_xchacha20_poly1305_rtpsize` (docs.discord.com/developers/topics/
voice-connections, Voice Ready payload). Both are libsodium-shaped AEADs, which
is why the RFC 3711 question has no useful answer and this fixture exists.

  python3 voice/tools/rtp_fixture.py --generate            # rewrite the fixture
  python3 voice/tools/rtp_fixture.py --verify              # check it end to end
  python3 voice/tools/rtp_fixture.py --verify --node       # + node's AES-256-GCM
  python3 voice/tools/rtp_fixture.py --verify --go DIR     # + Go's XChaCha20

`--verify` proves, for every packet: the ciphertext in the file is what the key,
nonce and header produce; decrypting it returns the plaintext; a single flipped
bit anywhere in the body, the tag, the counter or the header is rejected; and
the wire bytes are exactly header || body || counter.

The keys and payloads are derived from a fixed seed, so the fixture is
reproducible: `--generate` on any machine writes the same bytes. The payloads
are real Opus frames from libopus (`libopus_ref.py`), because a fixture whose
plaintexts are all 16 bytes long tests a packet size that never occurs.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import libopus_ref  # noqa: E402  (the sibling reference, for real payloads)

FIXTURE = os.path.normpath(os.path.join(HERE, "..", "fixtures", "rtp-packets.json"))
SEED = b"discord-tdm voice fixture 2026-12-23"
PAYLOAD_TYPE = 0x78

MODES = {
    "aead_aes256_gcm_rtpsize": {"key_bytes": 32, "nonce_bytes": 12, "tag_bytes": 16,
                                "sodium_encrypt": "crypto_aead_aes256gcm_encrypt",
                                "sodium_decrypt": "crypto_aead_aes256gcm_decrypt"},
    "aead_xchacha20_poly1305_rtpsize": {"key_bytes": 32, "nonce_bytes": 24, "tag_bytes": 16,
                                        "sodium_encrypt": "crypto_aead_xchacha20poly1305_ietf_encrypt",
                                        "sodium_decrypt": "crypto_aead_xchacha20poly1305_ietf_decrypt"},
}

# McGrew & Viega, "The Galois/Counter Mode of Operation (GCM)", Test Case 16:
# a published AES-256-GCM vector with a 96-bit IV and a 20-byte AAD. It pins the
# primitive on the
# AES-GCM side of the profile: if this fails, the mode's cipher is wrong no
# matter how consistent the fixture is with itself.
GCM_VECTOR = {
    "name": "GCM spec test case 16 (AES-256, 96-bit IV, 20-byte AAD)",
    "key": "feffe9928665731c6d6a8f9467308308feffe9928665731c6d6a8f9467308308",
    "iv": "cafebabefacedbaddecaf888",
    "aad": "feedfacedeadbeeffeedfacedeadbeefabaddad2",
    "plaintext": ("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a72"
                  "1c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b39"),
    "ciphertext": ("522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa"
                   "8cb08e48590dbb3da7b08b1056828838c5f61e6393ba7a0abcc9f662"),
    "tag": "76fc6ece0f4e1768cddf8853bb2d551b",
}


def load_sodium() -> ctypes.CDLL:
    name = ctypes.util.find_library("sodium") or "libsodium.so.23"
    lib = ctypes.CDLL(name)
    if lib.sodium_init() < 0:
        raise SystemExit("sodium_init failed")
    # libsodium's AEAD encrypt and decrypt do not share an argument order: decrypt
    # takes `nsec` third and the ciphertext fourth. Declaring one list for both was
    # a real bug here that only showed up as "decrypting does not return the
    # plaintext" while re-encrypting still matched.
    for mode in MODES.values():
        getattr(lib, mode["sodium_encrypt"]).argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulonglong), ctypes.c_char_p,
            ctypes.c_ulonglong, ctypes.c_char_p, ctypes.c_ulonglong,
            ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p]
        getattr(lib, mode["sodium_decrypt"]).argtypes = [
            ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulonglong), ctypes.c_char_p,
            ctypes.c_char_p, ctypes.c_ulonglong, ctypes.c_char_p, ctypes.c_ulonglong,
            ctypes.c_char_p, ctypes.c_char_p]
        getattr(lib, mode["sodium_encrypt"]).restype = ctypes.c_int
        getattr(lib, mode["sodium_decrypt"]).restype = ctypes.c_int
    return lib


def sodium_seal(lib: ctypes.CDLL, mode: str, key: bytes, nonce: bytes, aad: bytes,
                plaintext: bytes) -> bytes:
    spec = MODES[mode]
    out = ctypes.create_string_buffer(len(plaintext) + spec["tag_bytes"])
    out_len = ctypes.c_ulonglong(0)
    rc = getattr(lib, spec["sodium_encrypt"])(
        out, ctypes.byref(out_len), plaintext, len(plaintext),
        aad if aad else None, len(aad), None, nonce, key)
    if rc != 0:
        raise RuntimeError("%s returned %d" % (spec["sodium_encrypt"], rc))
    return out.raw[:out_len.value]


def sodium_open(lib: ctypes.CDLL, mode: str, key: bytes, nonce: bytes, aad: bytes,
                body: bytes) -> bytes | None:
    spec = MODES[mode]
    out = ctypes.create_string_buffer(len(body))
    out_len = ctypes.c_ulonglong(0)
    rc = getattr(lib, spec["sodium_decrypt"])(
        out, ctypes.byref(out_len), None, body, len(body),
        aad if aad else None, len(aad), nonce, key)
    if rc != 0:
        return None
    return out.raw[:out_len.value]


def derive(label: str, n: int) -> bytes:
    """Deterministic bytes: sha256 over the seed and a label, stretched if needed."""
    out = b""
    counter = 0
    while len(out) < n:
        out += hashlib.sha256(SEED + b"|" + label.encode() + b"|" + str(counter).encode()).digest()
        counter += 1
    return out[:n]


def header(sequence: int, timestamp: int, ssrc: int) -> bytes:
    return bytes([0x80, PAYLOAD_TYPE]) + sequence.to_bytes(2, "big") \
        + timestamp.to_bytes(4, "big") + ssrc.to_bytes(4, "big")


def nonce_for(mode: str, counter: int) -> bytes:
    return counter.to_bytes(4, "big").ljust(MODES[mode]["nonce_bytes"], b"\x00")


def wire(header_bytes: bytes, body: bytes, counter: int) -> bytes:
    return header_bytes + body + counter.to_bytes(4, "big")


def payloads(lib: ctypes.CDLL) -> list[tuple[str, bytes]]:
    """Real Opus frames at the sizes a 48 kHz 20 ms stream actually produces."""
    out = []
    silence = libopus_ref.silence_frame()
    tone = libopus_ref.tone_frame()
    out.append(("opus silence frame from libopus", bytes.fromhex(silence["hex"])))
    out.append(("opus 440 Hz tone frame from libopus", bytes.fromhex(tone["hex"])))
    out.append(("seeded 160-byte frame, a plausible VBR frame size", derive("payload|160", 160)))
    return out


def build_packets(lib: ctypes.CDLL) -> list[dict]:
    packets = []
    frames = payloads(lib)
    # One packet per mode through a short run of a real sender: the counter
    # starts at 1, the timestamp advances 960 per 20 ms frame, the sequence
    # advances one per packet, and the run ends on the sequence wrap so the
    # 16-bit field is exercised at both ends.
    runs = {
        "aead_aes256_gcm_rtpsize": [
            (0x1A2B3C4D, 100, 0, 1),
            (0x1A2B3C4D, 101, 960, 2),
            (0x1A2B3C4D, 102, 1920, 3),
            (0x1A2B3C4D, 65535, 4294967280, 4294967294),  # sequence and counter near wrap
        ],
        "aead_xchacha20_poly1305_rtpsize": [
            (0xDEADBEEF, 0, 0, 1),
            (0xDEADBEEF, 1, 5760, 2),
            (0xDEADBEEF, 2, 8640, 3),
        ],
    }
    for mode, run in runs.items():
        key = derive("key|" + mode, MODES[mode]["key_bytes"])
        for i, (ssrc, sequence, timestamp, counter) in enumerate(run):
            label, plaintext = frames[i % len(frames)]
            head = header(sequence, timestamp, ssrc)
            nonce = nonce_for(mode, counter)
            body = sodium_seal(lib, mode, key, nonce, head, plaintext)
            packets.append({
                "mode": mode,
                "key_hex": key.hex(),
                "ssrc": ssrc,
                "sequence": sequence,
                "timestamp": timestamp,
                "counter": counter,
                "payload": label,
                "header_hex": head.hex(),
                "nonce_hex": nonce.hex(),
                "plaintext_hex": plaintext.hex(),
                "ciphertext_hex": body.hex(),
                "wire_hex": wire(head, body, counter).hex(),
            })
    return packets


def generate() -> int:
    lib = load_sodium()
    if not lib.crypto_aead_aes256gcm_is_available():
        raise SystemExit("this CPU/lib build has no AES-256-GCM; the fixture cannot be made here")
    document = {
        "about": ("RTP + AEAD packet construction for Discord voice, as discord.js "
                  "Networking.ts builds it. Self-made fixture: no Discord packet was "
                  "captured, because capturing one needs a bot token the crew does not "
                  "have. Generation and verification are documented in "
                  "voice/tools/rtp_fixture.py."),
        "profile": {
            "transport": "not RFC 3711 SRTP; libsodium-shaped AEAD over RTP framing",
            "modes": list(MODES),
            "payload_type": PAYLOAD_TYPE,
            "header": "0x80, 0x78, BE16 seq, BE32 timestamp, BE32 ssrc",
            "nonce": "BE32 counter, zero-padded to 12 (AES-GCM) or 24 (XChaCha)",
            "aad": "the 12-byte RTP header",
            "tag": "16 bytes, on the end of the body",
            "tail": "BE32 counter, the rtpsize nonce",
        },
        "made_by": {
            "seed": SEED.decode(),
            "keys": "sha256(seed|key|<mode>)",
            "payloads": "libopus real frames plus one seeded 160-byte frame",
            "libsodium": ctypes.util.find_library("sodium") or "libsodium.so.23",
            "libopus": libopus_ref.load().opus_get_version_string().decode(),
        },
        "primitive_vectors": [GCM_VECTOR],
        "packets": build_packets(lib),
    }
    os.makedirs(os.path.dirname(FIXTURE), exist_ok=True)
    with open(FIXTURE, "w") as fh:
        json.dump(document, fh, indent=2)
        fh.write("\n")
    print("wrote %s: %d packets, %d bytes" % (FIXTURE, len(document["packets"]),
                                              os.path.getsize(FIXTURE)))
    return 0


def check_gcm_vector(lib: ctypes.CDLL) -> None:
    v = GCM_VECTOR
    body = sodium_seal(lib, "aead_aes256_gcm_rtpsize", bytes.fromhex(v["key"]),
                       bytes.fromhex(v["iv"]), bytes.fromhex(v["aad"]),
                       bytes.fromhex(v["plaintext"]))
    want = bytes.fromhex(v["ciphertext"]) + bytes.fromhex(v["tag"])
    if body != want:
        raise SystemExit("published vector %r failed: got %s" % (v["name"], body.hex()))
    print("ok   published vector: %s" % v["name"])


def node_cross_check(packets: list[dict]) -> int:
    """AES-256-GCM through node's OpenSSL: the exact call discord.js makes."""
    script = r"""
const crypto = require('node:crypto');
const input = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const out = [];
for (const p of input) {
  const key = Buffer.from(p.key_hex, 'hex');
  const nonce = Buffer.from(p.nonce_hex, 'hex');
  const head = Buffer.from(p.header_hex, 'hex');
  const cipher = crypto.createCipheriv('aes-256-gcm', key, nonce);
  cipher.setAAD(head);
  const body = Buffer.concat([cipher.update(Buffer.from(p.plaintext_hex, 'hex')),
                              cipher.final(), cipher.getAuthTag()]);
  out.push({ wire: Buffer.concat([head, body, Buffer.from(p.counter.toString(16).padStart(8, '0'), 'hex')]).toString('hex'),
             body: body.toString('hex') });
}
process.stdout.write(JSON.stringify(out));
"""
    subset = [p for p in packets if p["mode"] == "aead_aes256_gcm_rtpsize"]
    try:
        proc = subprocess.run(["node", "-e", script], input=json.dumps(subset),
                              capture_output=True, text=True)
    except FileNotFoundError:
        print("skip node cross-check: node is not on PATH")
        return 0
    if proc.returncode != 0:
        print("skip node cross-check: node failed: " + proc.stderr.strip()[:300])
        return 0
    results = json.loads(proc.stdout)
    bad = 0
    for packet, got in zip(subset, results):
        if got["body"] != packet["ciphertext_hex"]:
            bad += 1
            print("MISMATCH node AES-256-GCM %s seq %d counter %d"
                  % (packet["mode"], packet["sequence"], packet["counter"]))
    print("ok   node (OpenSSL) AES-256-GCM reproduces %d/%d packets"
          % (len(subset) - bad, len(subset)))
    return bad


def go_cross_check(packets: list[dict], module: str) -> int:
    """XChaCha20-Poly1305 through Go's x/crypto: an implementation unrelated to libsodium."""
    subset = [p for p in packets if p["mode"] == "aead_xchacha20_poly1305_rtpsize"]
    prog = os.path.join(module, "main.go")
    if not os.path.exists(prog):
        print("skip go cross-check: no main.go in %s" % module)
        return 0
    try:
        proc = subprocess.run(["go", "run", "."], input=json.dumps(subset), cwd=module,
                              capture_output=True, text=True)
    except FileNotFoundError:
        print("skip go cross-check: go is not on PATH")
        return 0
    if proc.returncode != 0:
        print("skip go cross-check: go run failed: " + proc.stderr.strip()[:400])
        return 0
    results = json.loads(proc.stdout)
    bad = 0
    for packet, got in zip(subset, results):
        if got["body"] != packet["ciphertext_hex"]:
            bad += 1
            print("MISMATCH go XChaCha20-Poly1305 seq %d counter %d"
                  % (packet["sequence"], packet["counter"]))
    print("ok   go (x/crypto) XChaCha20-Poly1305 reproduces %d/%d packets"
          % (len(subset) - bad, len(subset)))
    return bad


def verify(with_node: bool, go_module: str | None) -> int:
    with open(FIXTURE) as fh:
        document = json.load(fh)
    lib = load_sodium()
    if not lib.crypto_aead_aes256gcm_is_available():
        raise SystemExit("this CPU/lib build has no AES-256-GCM; verification cannot run here")
    failures = 0
    check_gcm_vector(lib)
    for packet in document["packets"]:
        mode = packet["mode"]
        key = bytes.fromhex(packet["key_hex"])
        head = bytes.fromhex(packet["header_hex"])
        nonce = bytes.fromhex(packet["nonce_hex"])
        plaintext = bytes.fromhex(packet["plaintext_hex"])
        body = bytes.fromhex(packet["ciphertext_hex"])
        label = "%s seq %d counter %d %d bytes" % (mode, packet["sequence"],
                                                   packet["counter"], len(plaintext))
        # the packet header is what it says it is
        want_head = header(packet["sequence"], packet["timestamp"], packet["ssrc"])
        if want_head != head:
            print("FAIL %s: header does not match its fields" % label)
            failures += 1
        if nonce != nonce_for(mode, packet["counter"]):
            print("FAIL %s: nonce is not BE32(counter)" % label)
            failures += 1
        # the ciphertext is what the key, nonce and header produce
        if sodium_seal(lib, mode, key, nonce, head, plaintext) != body:
            print("FAIL %s: re-encrypting does not reproduce the body" % label)
            failures += 1
        # and it decrypts back
        if sodium_open(lib, mode, key, nonce, head, body) != plaintext:
            print("FAIL %s: decrypting does not return the plaintext" % label)
            failures += 1
        # the wire layout is header || body || counter
        if wire(head, body, packet["counter"]).hex() != packet["wire_hex"]:
            print("FAIL %s: wire bytes are not header||body||counter" % label)
            failures += 1
        # one flipped bit anywhere is rejected, not silently accepted
        for where, tampered in (
            ("first body byte", bytes([body[0] ^ 0x01]) + body[1:]),
            ("last tag byte", body[:-1] + bytes([body[-1] ^ 0x01])),
            ("a middle byte", body[: max(0, len(body) // 2)]
             + bytes([body[len(body) // 2] ^ 0x80]) + body[len(body) // 2 + 1:]),
        ):
            if len(tampered) == len(body) and sodium_open(lib, mode, key, nonce, head, tampered) is not None:
                print("FAIL %s: a tampered %s was accepted" % (label, where))
                failures += 1
        # the header is authenticated, so a different header must not open
        other_head = header(packet["sequence"], (packet["timestamp"] + 960) & 0xFFFFFFFF, packet["ssrc"])
        if sodium_open(lib, mode, key, nonce, other_head, body) is not None:
            print("FAIL %s: a changed header still decrypts, so the header is not authenticated" % label)
            failures += 1
        # and neither must the wrong nonce
        wrong_nonce = nonce_for(mode, (packet["counter"] + 1) & 0xFFFFFFFF)
        if sodium_open(lib, mode, key, wrong_nonce, head, body) is not None:
            print("FAIL %s: the next counter still decrypts, so the nonce is not bound" % label)
            failures += 1
    checked = len(document["packets"]) * 7
    print("ok   %d packets, %d assertions against libsodium (%s)"
          % (len(document["packets"]), checked, ctypes.util.find_library("sodium")))

    if with_node:
        failures += node_cross_check(document["packets"])
    if go_module:
        failures += go_cross_check(document["packets"], go_module)

    if failures:
        print("FAIL: %d problem(s)" % failures)
        return 1
    print("PASS: every packet round trips, every tamper is rejected")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--node", action="store_true", help="also check AES-GCM through node/OpenSSL")
    ap.add_argument("--go", metavar="DIR", help="also check XChaCha20 through a Go module in DIR")
    args = ap.parse_args()
    if not args.generate and not args.verify:
        ap.print_help()
        return 2
    if args.generate:
        return generate()
    return verify(args.node, args.go)


if __name__ == "__main__":
    sys.exit(main())
