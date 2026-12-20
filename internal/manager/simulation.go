package manager

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"errors"
	"os"
	"path/filepath"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/device"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
)

// simulation never opens USB devices. It models a full application image and
// separate enumerations of the same physical keyboard on each visit.
type simulation struct {
	k                        device.Keyboard
	b                        device.Boot
	stage                    Stage
	data                     []byte
	saved                    string
	reads, writes, approvals int
}

func newSimulation() *simulation {
	k := device.Keyboard{VID: 0x3434, PID: 0x071a, Port: "test", Token: "normal", Serial: "TEST1234"}
	b := device.Boot{VID: 0x239a, PID: 0x29, Port: k.Port, Token: "boot", Serial: k.Serial, BoardID: "nRF52840-test", Root: "virtual"}
	return &simulation{k: k, b: b, data: testfixture.Synthetic(1)}
}
func (s *simulation) Scan() (device.Scan, error) {
	if s.stage == FirstVisit || s.stage == SecondVisit {
		return device.Scan{Boots: []device.Boot{s.b}}, nil
	}
	return device.Scan{Keyboards: []device.Keyboard{s.k}}, nil
}
func (s *simulation) Read(device.Boot) ([]byte, error)               { s.reads++; return s.data, nil }
func (s *simulation) IsBootVolume(device.Boot, string) (bool, error) { return false, nil }
func (s *simulation) Write(b device.Boot, data []byte, guard func() error) error {
	if err := guard(); err != nil {
		return err
	}
	s.writes++
	if s.stage != SecondVisit || s.approvals != s.writes || b != s.b {
		return errors.New("invalid simulated write")
	}
	s.data = bytes.Clone(data)
	s.stage = Info
	s.k.Token += "*"
	return nil
}
func (s *simulation) Status(stage Stage, _ string) {
	// Information such as a port change does not trigger a mode switch.
	if stage == Info {
		return
	}
	if stage == FirstVisit || stage == SecondVisit {
		s.b.Token += "*"
	}
	if stage == Return {
		s.k.Token += "*"
	}
	s.stage = stage
}
func (s *simulation) Saved(path string) { s.saved = path }
func (s *simulation) Confirm(Summary) bool {
	if s.stage != Return {
		return false
	}
	s.approvals++
	return true
}

func SelfTest() error {
	dir, e := os.MkdirTemp("", "b1fw-")
	if e != nil {
		return e
	}
	defer os.RemoveAll(dir)
	pub, priv, e := ed25519.GenerateKey(rand.Reader)
	if e != nil {
		return e
	}
	image := testfixture.Synthetic(2)
	path := filepath.Join(dir, "모의 설치.b1fw")
	for _, tc := range []struct {
		action string
		data   []byte
		key    ed25519.PublicKey
	}{
		{"install", testfixture.SignedTestPackage(image, priv), pub},
		{"install-dev", packagefile.TestDevelopment(image, packagefile.Classic), nil},
		{"install-dev", packagefile.TestDevelopment(image, packagefile.Standalone), nil},
	} {
		if err := os.WriteFile(path, tc.data, 0600); err != nil {
			return err
		}
		s := newSimulation()
		s.b.Port = "boot-port"
		original := s.data
		m := Manager{Device: s, Key: tc.key}
		if f := m.Run(context.Background(), Request{tc.action, path, dir}, s); f != nil {
			return f
		}
		if s.approvals != 1 || s.reads != 2 || s.saved == "" || s.writes != 1 || !bytes.Equal(s.data, image) {
			return errors.New(tc.action)
		}
		if f := m.Run(context.Background(), Request{"restore", s.saved, ""}, s); f != nil {
			return f
		}
		if s.writes != 2 || s.reads != 2 || !bytes.Equal(s.data, original) {
			return errors.New("restore")
		}
	}
	return nil
}
