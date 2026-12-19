// Package firmware validates B1 Pro 071A application images. The bootloader's
// CURRENT.UF2 can cover other regions; only Snapshot accepts that input.
package firmware

import (
	"bytes"
	"encoding/binary"
	"errors"
)

const (
	Start    = 0x1000
	Limit    = 0xD4000 // Exclusive. Settings and the bootloader follow.
	flashEnd = 0x100000
	Family   = 0xADA52840
	Block    = 512
	Payload  = 256
	MaxSize  = (Limit - Start) / Payload * Block

	magic0     = 0x0A324655
	magic1     = 0x9E5D5157
	magicEnd   = 0x0AB16F30
	familyFlag = 0x2000
)

var (
	descriptor = []byte{0x12, 1, 0, 2, 0, 0, 0, 0x40, 0x34, 0x34, 0x1a, 0x07}
	invalid    = errors.New("B1 Pro 071A용 UF2 블록, 주소 범위 또는 실행 정보가 올바르지 않습니다.")
)

// Snapshot requires the whole application and rebuilds the headers and padding
// so bytes from the MBR, settings and other flash areas cannot escape.
func Snapshot(current []byte) ([]byte, error) {
	code, err := decode(current, true)
	if err != nil || len(code) != Limit-Start {
		return nil, invalid
	}
	return Encode(code)
}

// Validate allows a shorter application for builds. A backup must be a
// complete, normalized snapshot, including zero padding on every block.
func Validate(image []byte, backup bool) error {
	if backup && len(image) != MaxSize {
		return invalid
	}
	code, err := decode(image, false)
	if err != nil {
		return err
	}
	if backup {
		canonical, err := Encode(code)
		if err != nil || !bytes.Equal(canonical, image) {
			return invalid
		}
	}
	return nil
}

func decode(image []byte, snapshot bool) ([]byte, error) {
	if len(image) == 0 || len(image)%Block != 0 || len(image) > flashEnd/Payload*Block {
		return nil, invalid
	}
	le := binary.LittleEndian
	base := int(le.Uint32(image[12:]))
	count := len(image) / Block
	// This 071A bootloader reports a different ID in CURRENT.UF2 only.
	// Require the observed geometry and the same ID on every block.
	family := uint32(Family)
	if snapshot && base == Start && base+count*Payload == 0xEA000 && le.Uint32(image[28:]) == 0x239A0029 {
		family = 0x239A0029
	}
	if base%Payload != 0 || base > Start || base+count*Payload > flashEnd ||
		(!snapshot && (base != Start || base+count*Payload > Limit)) {
		return nil, invalid
	}
	code := make([]byte, 0, count*Payload)
	for i := range count {
		b := image[i*Block:][:Block]
		addr := base + i*Payload
		if le.Uint32(b) != magic0 || le.Uint32(b[4:]) != magic1 || le.Uint32(b[508:]) != magicEnd ||
			le.Uint32(b[8:]) != familyFlag || le.Uint32(b[12:]) != uint32(addr) ||
			le.Uint32(b[16:]) != Payload || le.Uint32(b[20:]) != uint32(i) ||
			le.Uint32(b[24:]) != uint32(count) || le.Uint32(b[28:]) != family {
			return nil, invalid
		}
		if addr >= Start && addr < Limit {
			code = append(code, b[32:32+Payload]...)
		}
	}
	if len(code) < 8 || !bytes.Contains(code, descriptor) {
		return nil, invalid
	}
	stack, reset := le.Uint32(code), le.Uint32(code[4:])
	if stack <= 0x20000000 || stack > 0x20040000 || stack%4 != 0 ||
		reset&1 == 0 || reset < Start || reset >= uint32(Start+len(code)) {
		return nil, invalid
	}
	// A different Keychron PID anywhere in the same image is ambiguous.
	for rest := code; ; {
		i := bytes.Index(rest, descriptor[:10])
		if i < 0 {
			break
		}
		if !bytes.HasPrefix(rest[i:], descriptor) {
			return nil, invalid
		}
		rest = rest[i+len(descriptor):]
	}
	return code, nil
}

// Encode constructs a contiguous application UF2. Validate it before use.
func Encode(code []byte) ([]byte, error) {
	if len(code) == 0 || len(code)%Payload != 0 || len(code) > Limit-Start {
		return nil, invalid
	}
	count := len(code) / Payload
	image := make([]byte, count*Block)
	for i := range count {
		b := image[i*Block:][:Block]
		header := [...]uint32{magic0, magic1, familyFlag, uint32(Start + i*Payload), Payload, uint32(i), uint32(count), Family}
		for j, v := range header {
			binary.LittleEndian.PutUint32(b[j*4:], v)
		}
		copy(b[32:32+Payload], code[i*Payload:])
		binary.LittleEndian.PutUint32(b[508:], magicEnd)
	}
	return image, nil
}
