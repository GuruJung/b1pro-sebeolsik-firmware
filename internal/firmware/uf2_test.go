package firmware_test

import (
	"bytes"
	"encoding/binary"
	"testing"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/firmware"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
)

func TestFullFlashReadOnly(t *testing.T) {
	image := testfixture.Synthetic(7)
	const count = 0x100000 / firmware.Payload
	flash := make([]byte, count*firmware.Block)
	secret := []byte("synthetic-private-region")
	for n := range count {
		addr := n * firmware.Payload
		block := flash[n*firmware.Block:][:firmware.Block]
		if addr >= firmware.Start && addr < firmware.Limit {
			copy(block, image[(addr-firmware.Start)*2:])
		} else {
			copy(block, image[:firmware.Block])
			copy(block[32:], secret)
		}
		binary.LittleEndian.PutUint32(block[12:], uint32(addr))
		binary.LittleEndian.PutUint32(block[20:], uint32(n))
		binary.LittleEndian.PutUint32(block[24:], count)
		copy(block[300:], secret)
	}
	if firmware.Validate(flash, false) == nil {
		t.Fatal("accepted full flash for writing")
	}
	saved, err := firmware.Snapshot(flash)
	if err != nil || bytes.Contains(saved, secret) || !bytes.Equal(saved, image) {
		t.Fatalf("failed to isolate application: %v", err)
	}
	if err := firmware.Validate(saved, true); err != nil {
		t.Fatal(err)
	}
	saved[300] = 0xfe
	if firmware.Validate(saved, true) == nil {
		t.Fatal("accepted backup with nonzero padding")
	}
}

func TestMalformedUF2(t *testing.T) {
	image := testfixture.Synthetic(3)
	for _, pos := range []int{0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 96, 508, 512 + 12, len(image) - 512 + 12} {
		image[pos] ^= 1
		if firmware.Validate(image, false) == nil {
			t.Errorf("accepted changed application at %d", pos)
		}
		if _, err := firmware.Snapshot(image); err == nil {
			t.Errorf("accepted changed dump at %d", pos)
		}
		image[pos] ^= 1
	}
	for _, input := range [][]byte{nil, image[:40], image[512:], image[:len(image)-1]} {
		if _, err := firmware.Snapshot(input); err == nil {
			t.Fatal("accepted incomplete dump")
		}
	}
	// A build may be shorter. It can never serve as a complete backup.
	short := bytes.Clone(image[:512])
	binary.LittleEndian.PutUint32(short[24:], 1)
	if err := firmware.Validate(short, false); err != nil {
		t.Fatal(err)
	}
	if _, err := firmware.Snapshot(short); err == nil {
		t.Fatal("accepted short dump")
	}
	if firmware.Validate(short, true) == nil {
		t.Fatal("accepted short backup")
	}
	copy(short[120:], short[96:108])
	short[130] ^= 1
	if firmware.Validate(short, false) == nil {
		t.Fatal("accepted contradictory PID")
	}
	if _, err := firmware.Encode(make([]byte, firmware.Limit)); err == nil {
		t.Fatal("accepted oversized payload")
	}
}

func Test071aBootloaderReadback(t *testing.T) {
	want := testfixture.Synthetic(7)
	const count = (0xEA000 - firmware.Start) / firmware.Payload
	raw := make([]byte, count*firmware.Block)
	for i := range count {
		b := raw[i*firmware.Block:][:firmware.Block]
		if i*firmware.Block < len(want) {
			copy(b, want[i*firmware.Block:])
		} else {
			copy(b, want[:firmware.Block])
			copy(b[32:], "private-region-test")
		}
		binary.LittleEndian.PutUint32(b[12:], firmware.Start+uint32(i)*firmware.Payload)
		binary.LittleEndian.PutUint32(b[20:], uint32(i))
		binary.LittleEndian.PutUint32(b[24:], count)
		binary.LittleEndian.PutUint32(b[28:], 0x239A0029)
	}
	got, err := firmware.Snapshot(raw)
	if err != nil || !bytes.Equal(got, want) {
		t.Fatal("expected only the canonical application", err)
	}
	for _, offset := range []int{28, 96 + 10, len(raw) - firmware.Block + 28} {
		raw[offset] ^= 1
		if _, err := firmware.Snapshot(raw); err == nil {
			t.Fatalf("accepted corruption at %d", offset)
		}
		raw[offset] ^= 1
	}
	// Even with correct code coverage, the alternate ID is never writable
	// and is accepted for reads only at the observed CURRENT.UF2 length.
	short := raw[:len(want)]
	for i := range len(short) / firmware.Block {
		binary.LittleEndian.PutUint32(short[i*firmware.Block+24:], uint32(len(short)/firmware.Block))
	}
	if _, err := firmware.Snapshot(short); err == nil || firmware.Validate(short, false) == nil || firmware.Validate(short, true) == nil {
		t.Fatal("alternate ID escaped the read-only geometry")
	}
}
