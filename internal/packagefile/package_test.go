package packagefile

import (
	"bytes"
	"crypto/ed25519"
	"crypto/sha256"
	"encoding/binary"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/firmware"
)

func build(t *testing.T) ([]byte, ed25519.PrivateKey) {
	t.Helper()
	_, key, err := ed25519.GenerateKey(nil)
	if err != nil {
		t.Fatal(err)
	}
	payload := make([]byte, 512)
	binary.LittleEndian.PutUint32(payload, 0x20040000)
	binary.LittleEndian.PutUint32(payload[4:], 0x1081)
	copy(payload[64:], []byte{0x12, 1, 0, 2, 0, 0, 0, 0x40, 0x34, 0x34, 0x1a, 0x07})
	image, err := firmware.Encode(payload)
	if err != nil {
		t.Fatal(err)
	}
	return TestRelease(image, key, Classic), key
}

func TestSignedManifest(t *testing.T) {
	data, key := build(t)
	pub := key.Public().(ed25519.PublicKey)
	raw, image, sig, err := members(data)
	if err != nil {
		t.Fatal(err)
	}
	p, err := Parse(data, pub)
	if err != nil || !bytes.Equal(image, p.Image) || p.Kind != Release || p.Digest != sha256.Sum256(data) {
		t.Fatalf("valid package rejected: %v", err)
	}
	for _, badKey := range []ed25519.PublicKey{nil, pub[:1], make([]byte, 32)} {
		if _, err := Parse(data, badKey); err == nil {
			t.Fatal("accepted untrusted signature")
		}
	}
	reject := func(raw, image, sig []byte) {
		t.Helper()
		bad, err := archive(raw, image, sig)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := Parse(bad, pub); err == nil {
			t.Errorf("accepted invalid package with manifest %s", raw)
		}
	}
	reject(raw, image, nil)
	reject(raw, image, sig[:63])
	reject(raw, image, bytes.Repeat([]byte{1}, 64))
	for _, patch := range [][2]string{
		{`"sebeolsik390"`, `"other"`}, {`"sebeolsik390"`, `"snapshot"`},
		{`"n-version"`, `"sebeolsik390-standalone"`},
		{`"071A"`, `"0711"`}, {`"ANSI"`, `"ISO"`}, {`"nRF52840"`, `"nRF52833"`},
		{`"schema_version":1`, `"schema_version":2`},
		{`"block_count":2`, `"block_count":true`}, {`"version":null`, `"version":""`},
		{`"0x00001000"`, `"0x00000000"`}, {`"0x00001200"`, `"0x000D5000"`},
		{`"build":`, `"extra":1,"build":`}, {`"build":`, `"build":{},"build":`},
		{`"2026-12-17T00:00:00Z"`, `"2026-13-17T00:00:00Z"`},
	} {
		changed := bytes.ReplaceAll(raw, []byte(patch[0]), []byte(patch[1]))
		if bytes.Equal(raw, changed) {
			t.Fatalf("invalid test: %q", patch)
		}
		reject(changed, image, ed25519.Sign(key, changed))
	}
	image[200] ^= 1
	reject(raw, image, sig)
}

func TestArchive(t *testing.T) {
	data, key := build(t)
	pub := key.Public().(ed25519.PublicKey)
	for _, bad := range [][]byte{
		nil, data[:len(data)-1], append([]byte{0}, data...), make([]byte, MaxSize+1),
		bytes.ReplaceAll(data, []byte("manifest.sig"), []byte("firmware.uf2")),
		bytes.ReplaceAll(data, []byte("manifest.sig"), []byte("../manifest.")),
	} {
		if _, err := Parse(bad, pub); err == nil {
			t.Fatal("accepted malformed ZIP")
		}
	}
	for _, pos := range []int{0, 6, 8, 12, 14, 18, 22, 26, 30, len(data) - 12, len(data) - 8, len(data) - 1} {
		bad := bytes.Clone(data)
		bad[pos] ^= 1
		if _, err := Parse(bad, pub); err == nil {
			t.Errorf("accepted ZIP damage at byte %d", pos)
		}
	}
}

func TestLoadRegularFilesOnly(t *testing.T) {
	dir := t.TempDir()
	data, key := build(t)
	pub := key.Public().(ed25519.PublicKey)
	path := filepath.Join(dir, "한글 펌웨어.B1FW")
	if err := os.WriteFile(path, data, 0600); err != nil {
		t.Fatal(err)
	}
	if _, err := Load(path, pub); err != nil {
		t.Fatal(err)
	}
	invalid := []string{path + ".bad", path + ".missing.b1fw", dir}
	link := filepath.Join(dir, "link.b1fw")
	if err := os.Symlink(path, link); err == nil {
		invalid = append(invalid, link)
	}
	oversized := filepath.Join(dir, "large.b1fw")
	if err := os.WriteFile(oversized, make([]byte, MaxSize+1), 0600); err != nil {
		t.Fatal(err)
	}
	for _, name := range append(invalid, oversized) {
		if _, err := Load(name, pub); err == nil || strings.Contains(err.Error(), dir) {
			t.Errorf("file rejected incorrectly: %v", err)
		}
	}
}
