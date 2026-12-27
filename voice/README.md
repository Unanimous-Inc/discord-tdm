# voice — the offline half of Discord voice

A Discord voice call is an MLS group (DAVE, RFC 9420). The server forwards
ciphertext it cannot read, so a client that cannot join the group is not a
participant in the call. Joining it means calling `libdave`, which means calling
C from Tandem. Tandem has an FFI door (`extern`, `unsafe`, `extern load`), but
this repository has no live voice path: no DAVE implementation, no channel join,
no handshake and no encrypted audio. Nothing here claims otherwise.

What is here is everything about voice that can be measured without a token, and
the numbers that came out of measuring it. Everything in this folder is a
fixture or a tool: nothing in `src/` depends on it, and the bot does not speak
voice.

## What is proven, and by what

| what | how | result |
| --- | --- | --- |
| Opus decode | `opusenc` files through three decoders, compared float32 | libopus agrees with itself to ≤ 0.5 LSB — ffmpeg's own 16-bit rounding and nothing else |
| Opus encode | one PCM source through three encoders, decoded by `opusdec` | SNR 8.6–26.7 dB at 16–96 kbit/s; hard-CBR hits the requested bitrate, VBR overshoots 1.5–1.9× on this source |
| RTP framing | header, nonce, whole datagram, parse | byte-identical to a fixture that libsodium, OpenSSL and Go's x/crypto all reproduce |
| AES-256-GCM primitive | GCM spec test case 16 | passes |
| DAVE | nothing | no live path; see below |

## The profile is not RFC 3711 SRTP

Discord's voice transport is AEAD over RTP with a libsodium shape, so RFC 3711's
test vectors do not describe it. What a client does, from discord.js
`packages/voice/src/networking/Networking.ts` (`createAudioPacket`,
`encryptOpusPacket`, read 2026-12-23):

```
wire = RTP header (12 bytes) || AEAD(plaintext, aad = header, nonce, key) || BE32(counter)

header[0]     0x80   V=2, padding 0, extension 0, CSRC count 0
header[1]     0x78   marker 0, payload type 120 (Opus)
header[2..3]  BE16 sequence
header[4..7]  BE32 timestamp, 48 kHz samples: +960 for a 20 ms frame
header[8..11] BE32 ssrc
nonce         BE32(counter) then zeroes — 12 bytes for AES-256-GCM, 24 for XChaCha20-Poly1305
counter       starts at 1, increments per packet sent, never reused
tail          BE32(counter) again, after the tag — the `rtpsize` in the mode names
```

The two modes a voice server advertises today are `aead_aes256_gcm_rtpsize` and
`aead_xchacha20_poly1305_rtpsize` (docs.discord.com, Voice Ready payload). Both
are libsodium AEADs. The older `xsalsa20_poly1305*` modes are refused by
`voice/rtp.tdm` rather than guessed at, because a wrong nonce width is not a
small error.

## Opus: the round trip

```sh
python3 voice/tools/opus_roundtrip.py                     # the full table, ~6 min
python3 voice/tools/opus_roundtrip.py --quick             # one bitrate, ~40 s
python3 voice/tools/opus_roundtrip.py --bitrates 64 --frames 10,20,60 --modes vbr
```

The source is a deterministic 10 s, 48 kHz stereo file: two tones, a slow wobble
on the upper one, seeded white noise at about -30 dBFS, seed `20261223`, so every
run measures the same audio. Every decoder is asked for raw float32 at 48 kHz
stereo, and every delta is reported in float and in s16 LSBs (1 LSB = 1/32768 of
full scale).

### Decode — the same file through three decoders

`opusenc` files at 16, 32, 64 and 96 kbit/s, VBR and hard-CBR, 20 ms frames
(24 files of 960,000 samples each):

- `opusdec` against `ffmpeg -c:a libopus` — **≤ 0.5 LSB on 22 of 24 files**, and
  the difference is ffmpeg's own 16-bit rounding: for both libopus encoders,
  rounding `opusdec`'s float to s16 reproduces ffmpeg's output on 960,000 of
  960,000 samples, exactly.
- the other 2 files each carry **one 20 ms frame (76 and 125 samples of 960,000)**
  where the two libopus decoders disagree outright — max 630 and 1,773 LSB, and
  agreement everywhere else. Cause not established here; it is the reason the
  pass rule is a fraction rather than a hard maximum.
- `ffmpeg -c:a opus` — ffmpeg's own experimental decoder — **disagrees with
  libopus by up to 13,566 LSB** (8.9% of samples over 1 LSB) on some of the same
  files. It is printed for the record and not gated; it is not a comparator of
  record for this lane.
- `opusdec` **dithers its 16-bit output by default**, which put up to 18 LSB of
  noise into an s16 comparison before `--no-dither` was added. With
  `--no-dither`, s16 `opusdec` against s16 `ffmpeg -c:a opus` is max 1 LSB.

Pass rule, frozen in `DECODE_TOLERANCE_LSB` / `DECODE_TOLERANCE_FRACTION`: at
most 0.02% of samples above 1 LSB of `opusdec`, for pairs of libopus decoders.

### Encode — what the encoders actually produced

| asked | opusenc VBR | ffmpeg-libopus VBR | ffmpeg-native | opusenc hard-CBR |
| --- | --- | --- | --- | --- |
| 16 kbit/s | 24.30 | 23.82 | 16.43 | 16.03 |
| 32 kbit/s | 59.28 | 58.39 | 32.46 | 32.06 |
| 64 kbit/s | 107.10 | 107.00 | 64.53 | 64.13 |
| 96 kbit/s | 147.70 | 147.50 | 96.59 | 96.19 |

Measured by `opusinfo`, per stream, 20 ms frames, 10 s source. A requested
bitrate is a target, not a promise: libopus VBR spends 1.5–1.9× the request on
this source, and hard-CBR lands within 1% of it.

Decoded back by `opusdec` and compared with the PCM that went in: SNR 8.86 dB at
16 kbit/s, 22.82 at 32, 24.86 at 64, 26.68 at 96 (opusenc VBR); ffmpeg-libopus
matches opusenc within 0.02 dB at 16/64/96 for VBR and differs at 32
(20.98 against 22.82); ffmpeg-native is 3–9 dB behind both at every bitrate.

### The Tandem decoder

Not written yet. `libopus` is reachable from a `.tdm` program through Tandem's
FFI (`extern load`), but no Tandem decoder is in this tree and the FFI does not
yet carry the byte-buffer type `opus_decode` needs. `opus_roundtrip.py
--extra-decoder NAME=CMD` takes a decoder of your own; `{in}` is the `.opus`
file and `{out}` must receive raw float32 48 kHz stereo little-endian. When a
Tandem decoder is written, its number is a rerun of this tool and not a new
instrument.

## RTP: the fixture

```sh
python3 voice/tools/rtp_fixture.py --generate
python3 voice/tools/rtp_fixture.py --verify --node --go voice/tools/crosscheck_xchacha
```

No Discord packet was captured — that needs a bot token. `voice/fixtures/rtp-packets.json`
is a self-made fixture of 7 packets (4 AES-256-GCM, 3 XChaCha20-Poly1305 — with
sequence and counter wrapping, and payloads that are real libopus frames of 3,
160 and 399 bytes). Keys and payloads derive from a fixed seed
(`discord-tdm voice fixture 2026-12-23`), so regenerating writes the same bytes.

`--verify` proves, for every packet: the ciphertext is what key + nonce + header
produce; decrypting returns the plaintext; a flipped bit in the body, the tag or
the header is rejected; the wrong nonce is rejected; the wire bytes are exactly
`header || body || BE32(counter)`. It also runs the published AES-256-GCM vector
(McGrew & Viega, test case 16, 96-bit IV, 20-byte AAD).

Two independent implementations reproduce it:

- `--node` — AES-256-GCM through OpenSSL, which is the exact call discord.js
  makes: 4 of 4 packets.
- `--go voice/tools/crosscheck_xchacha` — XChaCha20-Poly1305 through
  `golang.org/x/crypto`, sharing no code with libsodium: 3 of 3 packets. Needs
  `go mod download` once in that directory.

`voice/rtp.tdm` is the Tandem side of the same construction: header, nonce and
datagram assembly and parsing, with arithmetic bit-packing.
`tests/cases/260-voice-rtp.tdm` asserts it against the fixture, byte for byte.
It does not encrypt: the cipher is libsodium's, which Tandem can reach through
FFI, but no encryption code is in this tree. The module is construction only.

## What is not proven, and why

- **DAVE.** A call is an MLS group; joining one is `libdave` (`daveSessionCreate`,
  `daveSessionProcessWelcome`, `daveSessionGetKeyRatchet`, `daveEncryptorEncrypt`).
  `libdave` is a C++20 library with a clean C API and a build that wants mlspp
  and OpenSSL 3. Tandem can call C through its FFI (`extern`, `unsafe`,
  `extern load`), but no DAVE implementation is in this repository.
- **The FFI door has landed**, but it does not yet carry the byte-buffer type
  the Opus and DAVE calls need. `voice/acceptance/` holds the two programs the
  voice lane owes it, neither of them runnable and neither a stub:
  `opus-silence-frame.tdm` (encode 20 ms of silence and a 440 Hz tone, assert
  frame length and sha256 against `voice/tools/libopus_ref.py`) and
  `dave-frame.tdm` (create an encryptor, encrypt one frame, pass-through, since
  a ratchet needs a session and a session needs a live call). Both still use the
  earlier prototype spelling (`handle`, `bytes`, `out`) rather than the landed
  types (`ptr`, `cstring`, `bool`).
- **`libsodium`** through FFI is what would make the RTP packet above encrypt and
  decrypt in Tandem; no encryption code is in this tree yet.
- **The live path**: a channel join, a tone heard on the receiving side, a
  recording. That needs a test-bot token, which is not available, so it is not
  claimed.

## Files

| file | what it is |
| --- | --- |
| `rtp.tdm` | RTP header, nonce and datagram construction and parsing |
| `fixtures/rtp-packets.json` | the self-made, three-way-verified packet fixture |
| `tools/opus_roundtrip.py` | the Opus encode/decode comparison and its tolerance |
| `tools/libopus_ref.py` | libopus through ctypes: the acceptance vectors |
| `tools/rtp_fixture.py` | the fixture generator and verifier |
| `tools/crosscheck_xchacha/` | the Go XChaCha20-Poly1305 second opinion |
| `acceptance/opus-silence-frame.tdm` | first program to run when the byte-buffer FFI type lands |
| `acceptance/dave-frame.tdm` | the smallest program that would get a DAVE frame out |
