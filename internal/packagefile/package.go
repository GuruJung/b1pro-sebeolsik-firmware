// Package packagefile reads and writes byte-compatible .b1fw v1 packages.
// No member is extracted to disk.
package packagefile

import (
	"archive/zip"
	"bytes"
	"crypto/ed25519"
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"hash/crc32"
	"io"
	"time"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/b1fw/profiles"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/firmware"
)

const (
	Release         = "release"
	Development     = "development"
	Backup          = "backup"
	Classic         = "sebeolsik390"
	Standalone      = "sebeolsik390-standalone"
	SnapshotVariant = "snapshot"
	MaxSize         = firmware.MaxSize + 16384
)

var invalid = errors.New("패키지 형식, 기기 사양 또는 무결성 검사를 통과하지 못했습니다. 원본 .b1fw 파일을 확인하세요.")

type Package struct {
	Kind, Variant, BoardID, Version, CreatedAt, Commit string
	Image                                              []byte
	Digest                                             [sha256.Size]byte
}

func PublicKey() ed25519.PublicKey {
	key := profiles.ReleaseKey()
	if len(key) != ed25519.PublicKeySize {
		return nil
	}
	return ed25519.PublicKey(key)
}

func Snapshot(raw []byte, board string) ([]byte, error) {
	image, err := firmware.Snapshot(raw)
	if err != nil {
		return nil, err
	}
	p := Package{Kind: Backup, Variant: SnapshotVariant, BoardID: board, Image: image, CreatedAt: time.Now().UTC().Format(timestamp)}
	data, err := p.manifest()
	if err != nil {
		return nil, err
	}
	return archive(data, image, nil)
}

func testManifest(image []byte, kind, variant string) ([]byte, error) {
	p := Package{Kind: kind, Variant: variant, Commit: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", CreatedAt: "2026-12-17T00:00:00Z", Image: image}
	return p.manifest()
}

// TestDevelopment generates an unsigned, versionless fixture for the simulated device.
func TestDevelopment(image []byte, variant string) []byte {
	data, err := testManifest(image, Development, variant)
	if err != nil {
		return nil
	}
	result, _ := archive(data, image, nil)
	return result
}

// TestRelease generates a signed in-memory fixture for the simulated device.
// The key is supplied by the self-test and never added to the trust store.
func TestRelease(image []byte, key ed25519.PrivateKey, variant string) []byte {
	data, err := testManifest(image, Release, variant)
	if err != nil || len(key) != ed25519.PrivateKeySize {
		return nil
	}
	result, _ := archive(data, image, ed25519.Sign(key, data))
	return result
}

func Parse(data []byte, key ed25519.PublicKey) (*Package, error) {
	raw, image, sig, err := members(data)
	if err != nil {
		return nil, err
	}
	p, err := parseManifest(raw, image)
	if err != nil {
		return nil, err
	}
	if p.Kind == Release {
		if len(key) != ed25519.PublicKeySize {
			return nil, errors.New("배포자 공개키가 없어 설치 파일의 서명을 확인할 수 없습니다.")
		}
		if !ed25519.Verify(key, raw, sig) {
			return nil, errors.New("배포자 전자서명이 올바르지 않습니다.")
		}
	} else if sig != nil {
		return nil, invalid
	}
	p.Digest = sha256.Sum256(data)
	return p, nil
}

var names = [...]string{"manifest.json", "firmware.uf2", "manifest.sig"}

// CreateRaw leaves the data descriptor flag unset. These ZIP values match
// Python's ZipInfo with a Unix creator, 0600 mode and the DOS epoch.
func archive(raw, image, sig []byte) ([]byte, error) {
	var buf bytes.Buffer
	zw := zip.NewWriter(&buf)
	for i, body := range [][]byte{raw, image, sig} {
		if i == 2 && body == nil {
			break
		}
		h := zip.FileHeader{Name: names[i], CreatorVersion: 3<<8 | 20, ReaderVersion: 20,
			ModifiedDate: 33, ExternalAttrs: 0600 << 16, CRC32: crc32.ChecksumIEEE(body),
			CompressedSize64: uint64(len(body)), UncompressedSize64: uint64(len(body))}
		w, err := zw.CreateRaw(&h)
		if err != nil {
			return nil, err
		}
		if _, err = w.Write(body); err != nil {
			return nil, err
		}
	}
	if err := zw.Close(); err != nil {
		return nil, err
	}
	return buf.Bytes(), nil
}

// Bound input and member sizes before reading. Re-encoding rejects comments,
// extra members, duplicate names and differences between local/central headers.
func members(data []byte) (raw, image, sig []byte, err error) {
	if len(data) < 22 || len(data) > MaxSize {
		return nil, nil, nil, invalid
	}
	end := data[len(data)-22:]
	n := int(binary.LittleEndian.Uint16(end[10:]))
	size := int(binary.LittleEndian.Uint32(end[12:]))
	offset := binary.LittleEndian.Uint32(end[16:])
	if string(end[:4]) != "PK\x05\x06" || (n != 2 && n != 3) || size > 512 ||
		int(offset)+size != len(data)-22 || !bytes.Equal(end[20:], []byte{0, 0}) {
		return nil, nil, nil, invalid
	}
	zr, e := zip.NewReader(bytes.NewReader(data), int64(len(data)))
	if e != nil || len(zr.File) != n {
		return nil, nil, nil, invalid
	}
	limits := [...]uint64{8192, firmware.MaxSize, ed25519.SignatureSize}
	var bodies [3][]byte
	for i, f := range zr.File {
		if f.Name != names[i] || f.Method != zip.Store || f.Flags != 0 || f.UncompressedSize64 == 0 ||
			f.CompressedSize64 != f.UncompressedSize64 || f.UncompressedSize64 > limits[i] {
			return nil, nil, nil, invalid
		}
		r, e := f.OpenRaw()
		if e != nil {
			return nil, nil, nil, invalid
		}
		bodies[i], e = io.ReadAll(io.LimitReader(r, int64(limits[i])+1))
		if e != nil || uint64(len(bodies[i])) != f.UncompressedSize64 {
			return nil, nil, nil, invalid
		}
	}
	canonical, e := archive(bodies[0], bodies[1], bodies[2])
	if e != nil || !bytes.Equal(data, canonical) {
		return nil, nil, nil, invalid
	}
	return bodies[0], bodies[1], bodies[2], nil
}
