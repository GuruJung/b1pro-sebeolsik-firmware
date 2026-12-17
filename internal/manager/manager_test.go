package manager

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"errors"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/device"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
	"os"
	"path/filepath"
	"testing"
	"time"
)

type scenario struct {
	*simulation
	source                                   string
	finalScan                                func()
	stageHook                                func(Stage)
	approve                                  func(Summary) bool
	scanHook                                 func(*device.Scan)
	bootVolume, interrupt, unplug, readError bool
}

func (s *scenario) Status(st Stage, message string) {
	s.simulation.Status(st, message)
	if s.stageHook != nil {
		s.stageHook(st)
	}
}
func (s *scenario) Confirm(info Summary) bool {
	if s.stage != Return {
		panic("prompt while keyboard unavailable")
	}
	if s.approve != nil && !s.approve(info) {
		return false
	}
	return s.simulation.Confirm(info)
}
func (s *scenario) Scan() (device.Scan, error) {
	v, e := s.simulation.Scan()
	if s.unplug && s.writes > 0 {
		return device.Scan{}, nil
	}
	if s.scanHook != nil {
		s.scanHook(&v)
	}
	return v, e
}
func (s *scenario) Read(b device.Boot) ([]byte, error) {
	if s.readError {
		return nil, errors.New("private local path")
	}
	return s.simulation.Read(b)
}
func (s *scenario) Write(b device.Boot, data []byte, guard func() error) error {
	if s.finalScan != nil {
		s.finalScan()
	}
	if s.interrupt {
		s.writes++
		return errors.New("short write")
	}
	return s.simulation.Write(b, data, guard)
}
func (s *scenario) IsBootVolume(device.Boot, string) (bool, error) { return s.bootVolume, nil }

func setup(t *testing.T, action string) (*scenario, Manager, Request) {
	t.Helper()
	dir := t.TempDir()
	s := &scenario{simulation: newSimulation(), source: filepath.Join(dir, "내 파일.b1fw")}
	now := time.Now()
	pub, priv, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	m := Manager{Device: s, Key: pub, now: func() time.Time { return now }, pause: func(context.Context) { now = now.Add(time.Minute) }}
	if action != "backup" {
		data := testfixture.SignedTestPackage(testfixture.Synthetic(2), priv)
		if action == "restore" {
			data, err = packagefile.Snapshot(s.data, s.b.BoardID)
		}
		if err != nil || os.WriteFile(s.source, data, 0600) != nil {
			t.Fatal("fixture")
		}
	}
	return s, m, Request{action, s.source, dir}
}
func TestRoundTrip(t *testing.T) {
	if err := SelfTest(); err != nil {
		t.Fatal(err)
	}
}
func TestBackupOnly(t *testing.T) {
	s, m, r := setup(t, "backup")
	s.k.Serial = ""
	s.b.Serial = ""
	if f := m.Run(t.Context(), r, s); f != nil || s.writes != 0 || s.approvals != 0 || s.saved == "" || s.reads != 1 {
		t.Fatal(f)
	}
}
func TestRestoreWithoutCurrent(t *testing.T) {
	s, m, r := setup(t, "restore")
	s.readError = true
	if f := m.Run(t.Context(), r, s); f != nil || s.reads != 0 || s.writes != 1 || s.saved != "" {
		t.Fatal(f)
	}
}
func TestRejectWrongPackage(t *testing.T) {
	for _, action := range []string{"install", "restore"} {
		s, m, r := setup(t, action)
		if action == "install" {
			r.Action = "restore"
		} else {
			r.Action = "install"
		}
		if f := m.Run(t.Context(), r, s); f == nil || f.Code != 4 || s.writes != 0 || s.reads != 0 {
			t.Fatal(f)
		}
	}
}
func TestFailClosed(t *testing.T) {
	for _, tc := range []struct {
		name   string
		code   int
		change func(*scenario)
	}{
		{"wrong PID", 3, func(s *scenario) { s.k.PID++ }},
		{"no serial", 3, func(s *scenario) { s.k.Serial = "" }},
		{"boot only", 3, func(s *scenario) { s.stage = FirstVisit }},
		{"ambiguous", 3, func(s *scenario) { s.scanHook = func(v *device.Scan) { v.Keyboards = append(v.Keyboards, s.k) } }},
		{"boot backup", 5, func(s *scenario) { s.bootVolume = true }},
		{"read failed", 5, func(s *scenario) { s.readError = true }},
		{"incomplete", 5, func(s *scenario) { s.data = s.data[:512] }},
		{"cancel", 6, func(s *scenario) { s.approve = func(Summary) bool { return false } }},
		{"replace while approving", 3, func(s *scenario) { s.approve = func(Summary) bool { s.k.Token = "swapped"; return true } }},
		{"normal timeout", 7, func(s *scenario) {
			s.scanHook = func(v *device.Scan) {
				if s.stage == Return {
					*v = device.Scan{}
				}
			}
		}},
		{"second timeout", 7, func(s *scenario) {
			s.scanHook = func(v *device.Scan) {
				if s.stage == SecondVisit {
					*v = device.Scan{}
				}
			}
		}},
		{"first timeout", 7, func(s *scenario) {
			s.scanHook = func(v *device.Scan) {
				if s.stage == FirstVisit {
					*v = device.Scan{}
				}
			}
		}},
		{"no boot serial", 3, func(s *scenario) { s.b.Serial = "" }},
		{"normal swapped", 3, func(s *scenario) {
			s.stageHook = func(st Stage) {
				if st == Return {
					s.k.Serial = "EXAMPLE999"
				}
			}
		}},
		{"interruption", 8, func(s *scenario) { s.interrupt = true }},
		{"reconnect failed", 8, func(s *scenario) { s.unplug = true }},
	} {
		t.Run(tc.name, func(t *testing.T) {
			s, m, r := setup(t, "install")
			tc.change(s)
			f := m.Run(t.Context(), r, s)
			if f == nil || f.Code != tc.code || s.writes != map[bool]int{true: 1}[tc.code == 8] {
				t.Fatalf("failure %v writes %d", f, s.writes)
			}
			if tc.name == "cancel" {
				if _, err := packagefile.Load(s.saved, nil); err != nil {
					t.Fatal(err)
				}
			}
		})
	}
}
func TestChangeAfterApproval(t *testing.T) {
	for _, name := range []string{"board", "boot id", "port", "other device", "firmware", "removed backup", "new backup", "new package", "duplicate", "ctrl-c"} {
		t.Run(name, func(t *testing.T) {
			s, m, r := setup(t, "install")
			ctx, cancel := context.WithCancel(t.Context())
			defer cancel()
			s.stageHook = func(st Stage) {
				if st != SecondVisit {
					return
				}
				switch name {
				case "board":
					s.b.BoardID += "a"
				case "boot id":
					s.b.VID++
				case "port":
					s.b.Port += "a"
				case "other device":
					s.b.Serial = "SECOND1234"
				case "firmware":
					s.data = testfixture.Synthetic(8)
				case "removed backup":
					if err := os.Remove(s.saved); err != nil {
						t.Fatal(err)
					}
				case "new backup", "new package":
					path := s.saved
					if name == "new package" {
						path = s.source
					}
					data, err := packagefile.Snapshot(testfixture.Synthetic(9), s.b.BoardID)
					if err != nil || os.WriteFile(path, data, 0600) != nil {
						t.Fatal("replace")
					}
				case "duplicate":
					s.scanHook = func(v *device.Scan) { v.Boots = append(v.Boots, s.b) }
				case "ctrl-c":
					cancel()
				}
			}
			if f := m.Run(ctx, r, s); f == nil || s.writes != 0 || s.approvals != 1 {
				t.Fatalf("%v wrote %d", f, s.writes)
			}
		})
	}
}
func TestRestoreBoardMismatch(t *testing.T) {
	s, m, r := setup(t, "restore")
	s.b.BoardID = "other"
	if f := m.Run(t.Context(), r, s); f != changed || s.writes != 0 || s.approvals != 0 {
		t.Fatal(f)
	}
}

func TestFilesRemovedDuringFinalDeviceCheck(t *testing.T) {
	for _, op := range []string{"install-backup", "install-source", "restore-source"} {
		t.Run(op, func(t *testing.T) {
			action := "install"
			if op == "restore-source" {
				action = "restore"
			}
			s, m, r := setup(t, action)
			s.finalScan = func() {
				path := s.source
				if op == "install-backup" {
					path = s.saved
				}
				if err := os.Remove(path); err != nil {
					t.Fatal(err)
				}
			}
			if f := m.Run(t.Context(), r, s); f != fileChanged || s.writes != 0 || s.approvals != 1 {
				t.Fatalf("%v wrote %d", f, s.writes)
			}
		})
	}
}
