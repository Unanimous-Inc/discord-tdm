// XChaCha20-Poly1305 through Go's x/crypto, which shares no code with libsodium.
//
// It reads the fixture's XChaCha packets as JSON on stdin and writes the sealed
// bodies it computes as JSON on stdout. It is a second opinion on the packets in
// voice/fixtures/rtp-packets.json, nothing more: no part of the library depends
// on it and no workflow runs it.
//
//   cd voice/tools/crosscheck_xchacha && go mod download
//   python3 voice/tools/rtp_fixture.py --verify --go voice/tools/crosscheck_xchacha
package main

import (
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"

	"golang.org/x/crypto/chacha20poly1305"
)

type packet struct {
	Mode         string `json:"mode"`
	KeyHex       string `json:"key_hex"`
	NonceHex     string `json:"nonce_hex"`
	HeaderHex    string `json:"header_hex"`
	PlaintextHex string `json:"plaintext_hex"`
}

type sealed struct {
	Body string `json:"body"`
}

func main() {
	raw, err := io.ReadAll(os.Stdin)
	if err != nil {
		fail("reading stdin: %v", err)
	}
	var packets []packet
	if err := json.Unmarshal(raw, &packets); err != nil {
		fail("parsing packets: %v", err)
	}
	out := make([]sealed, 0, len(packets))
	for _, p := range packets {
		key, err := hex.DecodeString(p.KeyHex)
		if err != nil {
			fail("key: %v", err)
		}
		nonce, err := hex.DecodeString(p.NonceHex)
		if err != nil {
			fail("nonce: %v", err)
		}
		header, err := hex.DecodeString(p.HeaderHex)
		if err != nil {
			fail("header: %v", err)
		}
		plaintext, err := hex.DecodeString(p.PlaintextHex)
		if err != nil {
			fail("plaintext: %v", err)
		}
		aead, err := chacha20poly1305.NewX(key)
		if err != nil {
			fail("cipher: %v", err)
		}
		out = append(out, sealed{Body: hex.EncodeToString(aead.Seal(nil, nonce, plaintext, header))})
	}
	encoded, err := json.Marshal(out)
	if err != nil {
		fail("encoding: %v", err)
	}
	fmt.Println(string(encoded))
}

func fail(format string, args ...any) {
	fmt.Fprintf(os.Stderr, format+"\n", args...)
	os.Exit(1)
}
