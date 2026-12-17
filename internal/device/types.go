// Package device identifies the physical keyboard across USB mode changes.
// Identifiers are session data only. Never print them or save them in a package.
package device

import (
	"regexp"
	"strings"
)

type Keyboard struct {
	Port, Token, Serial string
	VID, PID            uint16
}
type Boot struct {
	Port, Token, Serial, Root, BoardID string
	VID, PID                           uint16
}
type Scan struct {
	Keyboards []Keyboard
	Boots     []Boot
}

type Device interface {
	Scan() (Scan, error)
	Read(Boot) ([]byte, error)
	// Write must run the guard after the last device check, before sending any data.
	Write(Boot, []byte, func() error) error
	IsBootVolume(Boot, string) (bool, error)
}

var validSerial = regexp.MustCompile("^[0-9A-Z-]{8,64}$")

func SerialID(value string) string {
	s := strings.ToUpper(strings.TrimSpace(value))
	if !validSerial.MatchString(s) {
		return ""
	}
	switch s {
	case "0123456789", "1234567890", "0123456789ABCDEF", "123456789ABCDEF", "123456789ABC", "000000000001", "DEADBEEF", "12345678":
		return ""
	}
	unique := make(map[rune]bool)
	for _, r := range s {
		unique[r] = true
	}
	if len(unique) < 3 {
		return ""
	}
	return s
}
