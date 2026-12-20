package manager

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"errors"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/device"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

type scenario struct {
	*simulation
	source                                   string
	status                                   []string
	finalScan                                func() error
	changedOnRead                            Stage
	stageHook                                func(Stage)
	approve                                  func(Summary) bool
	scanHook                                 func(*device.Scan)
	bootVolume, interrupt, unplug, readError bool
}

func (s *scenario) Status(st Stage, message string) {
	s.status = append(s.status, message)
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
	if s.changedOnRead == s.stage {
		return nil, device.ErrChanged
	}
	if s.readError {
		return nil, errors.New("private local path")
	}
	return s.simulation.Read(b)
}
func (s *scenario) Write(b device.Boot, data []byte, guard func() error) error {
	if s.finalScan != nil {
		if err := s.finalScan(); err != nil {
			return err
		}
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
	m := Manager{Device: s, now: func() time.Time { return now }, pause: func(context.Context) { now = now.Add(time.Minute) }}
	var data []byte
	switch action {
	case "install":
		pub, priv, err := ed25519.GenerateKey(rand.Reader)
		if err != nil {
			t.Fatal(err)
		}
		m.Key = pub
		data = testfixture.SignedTestPackage(testfixture.Synthetic(2), priv)
	case "install-dev":
		data = packagefile.TestDevelopment(testfixture.Synthetic(2), packagefile.Classic)
	case "restore":
		var err error
		data, err = packagefile.Snapshot(s.data, s.b.BoardID)
		if err != nil {
			t.Fatal(err)
		}
	}
	if action != "backup" {
		if err := os.WriteFile(s.source, data, 0600); err != nil {
			t.Fatal(err)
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
	for _, mode := range []string{"no serial", "duplicate boot", "both modes"} {
		t.Run(mode, func(t *testing.T) {
			s, m, r := setup(t, "backup")
			if mode == "no serial" {
				s.k.Serial, s.b.Serial = "", ""
			} else {
				s.b.Port = "boot-port"
				s.scanHook = func(v *device.Scan) {
					if s.stage != FirstVisit {
						return
					}
					if mode == "duplicate boot" {
						v.Boots = append(v.Boots, s.b)
					} else {
						v.Keyboards = append(v.Keyboards, s.k)
					}
				}
			}
			f := m.Run(t.Context(), r, s)
			if s.writes != 0 || s.approvals != 0 {
				t.Fatal("unexpected approval or write")
			}
			if mode == "no serial" {
				if f != nil || s.saved == "" || s.reads != 1 {
					t.Fatal(f)
				}
			} else if f != changed || s.reads != 0 || s.saved != "" {
				t.Fatal("accepted ambiguous backup target")
			}
		})
	}
}

func TestFirstVisitIdentity(t *testing.T) {
	const serial = "SAMPLE123"
	for _, tc := range []struct {
		name, normal, boot             string
		sameBackup, movedBackup, write bool
	}{
		{"normalized", " sample123 ", serial, true, true, true},
		{"missing normal", "", serial, true, false, false},
		{"missing boot", serial, "", true, false, false},
		{"both missing", "", "", true, false, false},
		{"default", "DEADBEEF", "deadbeef", true, false, false},
		{"invalid boot", serial, "00000000", true, false, false},
		{"mismatch", serial, "DIFFERENT123", false, false, false},
	} {
		for _, ports := range []struct{ normal, boot string }{
			{"port-one", "port-one"}, {"port-one", "port-two"}, {"", "port-two"}, {"port-one", ""}, {"", ""},
		} {
			for _, action := range []string{"backup", "install", "install-dev", "restore"} {
				t.Run(action+"/"+tc.name+"/"+ports.normal+"-"+ports.boot, func(t *testing.T) {
					s, m, r := setup(t, action)
					s.k.Serial, s.b.Serial = tc.normal, tc.boot
					s.k.Port, s.b.Port = ports.normal, ports.boot
					moved := ports.normal != ports.boot
					allow := tc.write
					if action == "backup" {
						allow = tc.sameBackup && !moved || tc.movedBackup && moved
					}
					f := m.Run(t.Context(), r, s)
					out := strings.Join(s.status, "\n")
					if f != nil {
						out += f.Message
					}
					for _, private := range []string{"port-one", "port-two", serial, "DIFFERENT123", "DEADBEEF", "00000000"} {
						if strings.Contains(strings.ToUpper(out), strings.ToUpper(private)) {
							t.Fatal("USB identifier exposed")
						}
					}
					if !allow || ports.normal == "" || ports.boot == "" {
						if f == nil || f.Code != 3 || s.saved != "" || s.reads != 0 || s.writes != 0 || s.approvals != 0 || strings.Contains(out, "일련번호가 일치") {
							t.Fatalf("unsafe first visit: %v", f)
						}
						return
					}
					writes, notices := 1, 4
					if action == "backup" {
						writes, notices = 0, 1
						if p, err := packagefile.Load(s.saved, nil); err != nil || s.reads != 1 || p.BoardID != s.b.BoardID || !bytes.Equal(p.Image, s.data) {
							t.Fatal("missing or invalid backup", err)
						}
					}
					if !moved {
						notices = 0
					}
					if f != nil || s.writes != writes || s.approvals != writes || strings.Count(out, "일련번호가 일치") != notices {
						t.Fatalf("failure %v, writes %d, approvals %d, output %s", f, s.writes, s.approvals, out)
					}
				})
			}
		}
	}
}

func TestLaterTransitions(t *testing.T) {
	for _, action := range []string{"install", "install-dev", "restore"} {
		for _, tc := range []struct {
			name                    string
			stage                   Stage
			change                  func(*device.Scan)
			code, approvals, writes int
		}{
			{"return on new port", Return, func(v *device.Scan) { v.Keyboards[0].Port = "new normal" }, 0, 1, 1},
			{"return missing port", Return, func(v *device.Scan) { v.Keyboards[0].Port = "" }, 3, 0, 0},
			{"return missing serial", Return, func(v *device.Scan) { v.Keyboards[0].Serial = "" }, 3, 0, 0},
			{"return mismatch", Return, func(v *device.Scan) { v.Keyboards[0].Serial = "OTHER9876" }, 3, 0, 0},
			{"return wrong PID", Return, func(v *device.Scan) { v.Keyboards[0].PID++ }, 3, 0, 0},
			{"return duplicate", Return, func(v *device.Scan) { v.Keyboards = append(v.Keyboards, v.Keyboards[0]) }, 3, 0, 0},
			{"second on new port", SecondVisit, func(v *device.Scan) { v.Boots[0].Port = "new boot" }, 0, 1, 1},
			{"second missing port", SecondVisit, func(v *device.Scan) { v.Boots[0].Port = "" }, 3, 1, 0},
			{"second default serial", SecondVisit, func(v *device.Scan) { v.Boots[0].Serial = "12345678" }, 3, 1, 0},
			{"second mismatch", SecondVisit, func(v *device.Scan) { v.Boots[0].Serial = "OTHER9876" }, 3, 1, 0},
			{"second wrong PID", SecondVisit, func(v *device.Scan) { v.Boots[0].PID++ }, 3, 1, 0},
			{"second duplicate", SecondVisit, func(v *device.Scan) { v.Boots = append(v.Boots, v.Boots[0]) }, 3, 1, 0},
			{"reconnect on new port", Info, func(v *device.Scan) { v.Keyboards[0].Port = "new normal" }, 0, 1, 1},
			{"reconnect missing port", Info, func(v *device.Scan) { v.Keyboards[0].Port = "" }, 8, 1, 1},
			{"reconnect missing serial", Info, func(v *device.Scan) { v.Keyboards[0].Serial = "" }, 8, 1, 1},
			{"reconnect mismatch", Info, func(v *device.Scan) { v.Keyboards[0].Serial = "OTHER9876" }, 8, 1, 1},
			{"reconnect wrong PID", Info, func(v *device.Scan) { v.Keyboards[0].PID++ }, 8, 1, 1},
			{"reconnect duplicate", Info, func(v *device.Scan) { v.Keyboards = append(v.Keyboards, v.Keyboards[0]) }, 8, 1, 1},
		} {
			t.Run(action+"/"+tc.name, func(t *testing.T) {
				s, m, r := setup(t, action)
				s.b.Port = "first boot"
				s.scanHook = func(v *device.Scan) {
					if s.stage != tc.stage || tc.stage == Info && s.writes == 0 {
						return
					}
					tc.change(v)
					// Subsequent checks must see the new connection too.
					if tc.stage == SecondVisit {
						s.b = v.Boots[0]
					} else {
						s.k = v.Keyboards[0]
					}
					s.scanHook = nil
				}
				f := m.Run(t.Context(), r, s)
				if (f == nil) != (tc.code == 0) || f != nil && f.Code != tc.code || s.writes != tc.writes || s.approvals != tc.approvals {
					t.Fatalf("failure %v, writes %d, approvals %d", f, s.writes, s.approvals)
				}
			})
		}
	}
}

func TestSameModeReplacement(t *testing.T) {
	for _, action := range []string{"install", "install-dev"} {
		t.Run(action, func(t *testing.T) { testSameModeReplacement(t, action) })
	}
}

func testSameModeReplacement(t *testing.T, action string) {
	for _, stage := range []Stage{FirstVisit, SecondVisit} {
		for _, field := range []string{"port", "token", "root"} {
			t.Run(map[Stage]string{FirstVisit: "first", SecondVisit: "second"}[stage]+"/"+field, func(t *testing.T) {
				s, m, r := setup(t, action)
				s.b.Port = "boot-port"
				scans := 0
				s.scanHook = func(v *device.Scan) {
					if s.stage != stage {
						return
					}
					scans++
					if scans < 2 {
						return
					}
					b := &v.Boots[0]
					switch field {
					case "port":
						b.Port += "other"
					case "token":
						b.Token += "other"
					case "root":
						b.Root += "other"
					}
				}
				if f := m.Run(t.Context(), r, s); f != changed || s.writes != 0 || stage == FirstVisit && (s.saved != "" || s.approvals != 0) {
					t.Fatalf("failure %v, writes %d", f, s.writes)
				}
			})
		}
	}
}

func TestUSBReenumeration(t *testing.T) {
	for _, action := range []string{"backup", "install", "install-dev", "restore"} {
		t.Run(action, func(t *testing.T) {
			s, m, r := setup(t, action)
			gap := false
			s.stageHook = func(stage Stage) {
				gap = stage == FirstVisit || stage == Return || stage == SecondVisit
			}
			s.scanHook = func(scan *device.Scan) {
				if gap {
					*scan = device.Scan{}
					gap = false
				}
			}
			want := 1
			if action == "backup" {
				want = 0
			}
			if f := m.Run(t.Context(), r, s); f != nil || s.writes != want || s.approvals != want {
				t.Fatalf("failure %v, writes %d, approvals %d", f, s.writes, s.approvals)
			}
		})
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
	for _, fixture := range []string{"install", "install-dev", "restore"} {
		for _, action := range []string{"install", "install-dev", "restore", "unknown"} {
			if action == fixture {
				continue
			}
			t.Run(fixture+"/"+action, func(t *testing.T) {
				s, m, r := setup(t, fixture)
				r.Action = action
				code := 4
				if action == "unknown" {
					code = 2
				}
				if f := m.Run(t.Context(), r, s); f == nil || f.Code != code || s.stage != Info || s.approvals != 0 || s.writes != 0 || s.reads != 0 {
					t.Fatalf("unexpected result: %v, stage %d", f, s.stage)
				}
			})
		}
	}
}
func TestFailClosed(t *testing.T) {
	for _, action := range []string{"install", "install-dev"} {
		t.Run(action, func(t *testing.T) { testFailClosed(t, action) })
	}
}

func testFailClosed(t *testing.T, action string) {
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
		{"first read replacement", 3, func(s *scenario) { s.changedOnRead = FirstVisit }},
		{"second read replacement", 3, func(s *scenario) { s.changedOnRead = SecondVisit }},
		{"pre-transfer replacement", 3, func(s *scenario) { s.finalScan = func() error { return device.ErrChanged } }},
		{"read failed", 5, func(s *scenario) { s.readError = true }},
		{"incomplete", 5, func(s *scenario) { s.data = s.data[:512] }},
		{"cancel", 6, func(s *scenario) { s.approve = func(Summary) bool { return false } }},
		{"move while approving", 3, func(s *scenario) { s.approve = func(Summary) bool { s.k.Port += "other"; return true } }},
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
			s, m, r := setup(t, action)
			s.b.Port = "boot-port"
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
	for _, action := range []string{"install", "install-dev"} {
		t.Run(action, func(t *testing.T) { testChangeAfterApproval(t, action) })
	}
}

func testChangeAfterApproval(t *testing.T, action string) {
	for _, name := range []string{"board", "boot id", "port", "other device", "firmware", "removed backup", "new backup", "new package", "duplicate", "ctrl-c"} {
		t.Run(name, func(t *testing.T) {
			s, m, r := setup(t, action)
			ctx, cancel := context.WithCancel(t.Context())
			defer cancel()
			if name != "port" {
				s.finalScan = func() error {
					t.Fatal("entered device write after a change")
					return nil
				}
			}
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
					// Change just the board or development variant, keeping the image intact.
					data, err := packagefile.Snapshot(s.data, s.b.BoardID+"-other")
					if name == "new package" && action == "install-dev" {
						data = packagefile.TestDevelopment(testfixture.Synthetic(2), packagefile.Standalone)
					}
					if err != nil || os.WriteFile(path, data, 0600) != nil {
						t.Fatal("replace")
					}
				case "duplicate":
					s.scanHook = func(v *device.Scan) { v.Boots = append(v.Boots, s.b) }
				case "ctrl-c":
					cancel()
				}
			}
			f := m.Run(ctx, r, s)
			if name == "port" {
				if f != nil || s.writes != 1 || s.approvals != 1 {
					t.Fatalf("%v wrote %d", f, s.writes)
				}
				return
			}
			if f == nil || s.writes != 0 || s.approvals != 1 {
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
	for _, op := range []struct{ action, target string }{
		{"install", "backup"}, {"install", "source"}, {"install-dev", "backup"}, {"install-dev", "source"}, {"restore", "source"},
	} {
		t.Run(op.action+"/"+op.target, func(t *testing.T) {
			s, m, r := setup(t, op.action)
			s.b.Port = "second-port"
			s.finalScan = func() error {
				path := s.source
				if op.target == "backup" {
					path = s.saved
				}
				if err := os.Remove(path); err != nil {
					t.Fatal(err)
				}
				return nil
			}
			if f := m.Run(t.Context(), r, s); f != fileChanged || s.writes != 0 || s.approvals != 1 {
				t.Fatalf("%v wrote %d", f, s.writes)
			}
		})
	}
}

type remountScenario struct {
	*scenario
	polls int
	fail  bool
}

func (s *remountScenario) ScanForReturn(b device.Boot) (device.Scan, error) {
	s.polls++
	if s.fail || b != s.b {
		return device.Scan{}, errors.New("unexpected device")
	}
	if s.polls == 1 {
		return device.Scan{}, nil
	}
	return s.Scan()
}

func TestWaitDuringEject(t *testing.T) {
	for _, action := range []string{"install", "install-dev", "restore"} {
		for _, mode := range []string{"return", "error", "cancel", "swapped"} {
			t.Run(action+"/"+mode, func(t *testing.T) {
				s, m, r := setup(t, action)
				p := &remountScenario{scenario: s, fail: mode == "error"}
				m.Device = p
				ctx, cancel := context.WithCancel(t.Context())
				defer cancel()
				m.pause = func(context.Context) {
					if mode == "cancel" {
						cancel()
					}
					if mode == "swapped" {
						s.k.Serial = "OTHER9876"
					}
				}
				f := m.Run(ctx, r, s)
				if mode == "return" {
					if f != nil || s.approvals != 1 || s.writes != 1 || p.polls != 3 {
						t.Fatalf("unexpected normal return: %v, polls %d", f, p.polls)
					}
				} else if f == nil || s.approvals != 0 || s.writes != 0 {
					t.Fatal("unsafe approval or write")
				}
			})
		}
	}
}

type transferFailure struct {
	*scenario
	err error
}

func (d *transferFailure) Write(b device.Boot, data []byte, guard func() error) error {
	if err := d.scenario.Write(b, data, guard); err != nil {
		return err
	}
	return d.err
}
func TestUncertainTransferChecksUSBWithoutRetry(t *testing.T) {
	for _, op := range []string{"install", "install-dev", "restore"} {
		for _, cause := range []error{device.ErrTransfer, device.ErrSync, device.ErrClose} {
			for _, state := range []string{"returned", "missing", "swapped"} {
				s, m, r := setup(t, op)
				s.b.Port = "second-port"
				d := &transferFailure{scenario: s, err: cause}
				m.Device = d
				s.unplug = state == "missing"
				s.scanHook = func(scan *device.Scan) {
					if state == "swapped" && s.writes > 0 {
						scan.Keyboards[0].Serial = "OTHER1234"
					}
				}
				f := m.Run(t.Context(), r, d)
				out := strings.Join(d.status, "\n")
				if f == nil || f.Code != 8 || s.writes != 1 || s.approvals != 1 || !strings.Contains(out, cause.Error()) || strings.Contains(out, "파일 전송 완료") {
					t.Fatalf("%s %s: %v writes=%d", op, state, f, s.writes)
				}
				if strings.Contains(f.Message, "USB 재연결을 확인했습니다") != (state == "returned") {
					t.Fatal("wrong reconnect status", state)
				}
				if strings.Contains(f.Message, "재부팅") != (state == "returned" && cause == device.ErrSync) {
					t.Fatal("unexpected reboot guidance", state, cause)
				}
			}
		}
	}
}

type unmountScenario struct {
	*scenario
	calls  int
	result string
	guide  string
}

func (s *unmountScenario) UnmountReadOnly(ctx context.Context, b device.Boot) (bool, error) {
	s.calls++
	if b != s.b || s.approvals != 0 || s.writes != 0 || s.result == "replaced" {
		return false, errors.New("changed")
	}
	return s.result == "success", nil
}
func (s *unmountScenario) Status(st Stage, msg string) {
	if st == Return {
		s.guide = msg
	}
	s.scenario.Status(st, msg)
}
func TestReadOnlyReturnGuide(t *testing.T) {
	for _, action := range []string{"backup", "install", "install-dev", "restore"} {
		for _, result := range []string{"success", "busy", "replaced", "read failed"} {
			if action == "restore" && result == "read failed" {
				continue
			}
			t.Run(action+"/"+result, func(t *testing.T) {
				base, m, r := setup(t, action)
				s := &unmountScenario{scenario: base, result: result}
				s.readError = result == "read failed"
				m.Device = s
				f := m.Run(t.Context(), r, s)
				if result == "read failed" || result == "replaced" {
					if f == nil || s.writes != 0 || s.approvals != 0 || s.guide != "" || s.readError && s.calls != 0 {
						t.Fatal("proceeded after failure")
					}
					return
				}
				want := 1
				if action == "backup" {
					want = 0
				}
				if f != nil || s.calls != 1 || s.writes != want || s.approvals != want ||
					strings.Contains(s.guide, "마운트 해제 완료") != (result == "success") ||
					strings.Contains(s.guide, "디스크 유틸리티") != (result == "busy") ||
					strings.Contains(s.guide, "최종 확인") != (action != "backup") || !strings.Contains(s.guide, "5초간") {
					t.Fatalf("failure=%v calls=%d guide=%s", f, s.calls, s.guide)
				}
			})
		}
	}
}

func TestStandaloneInstall(t *testing.T) {
	for _, mode := range []string{"approved", "cancel", "device changed"} {
		t.Run(mode, func(t *testing.T) {
			s, m, r := setup(t, "install")
			pub, priv, err := ed25519.GenerateKey(rand.Reader)
			if err != nil {
				t.Fatal(err)
			}
			m.Key = pub
			data := packagefile.TestRelease(testfixture.Synthetic(3), priv, packagefile.Standalone)
			if err := os.WriteFile(s.source, data, 0600); err != nil {
				t.Fatal(err)
			}
			prompted := false
			s.approve = func(summary Summary) bool {
				prompted = true
				if summary.Package.Variant != packagefile.Standalone || summary.BackupPath == "" {
					t.Fatal("lost variant or backup")
				}
				if mode == "device changed" {
					s.k.Token = "other"
				}
				return mode != "cancel"
			}
			f := m.Run(t.Context(), r, s)
			if !prompted || (mode == "approved" && (f != nil || s.approvals != 1 || s.writes != 1)) || (mode != "approved" && (f == nil || s.writes != 0)) {
				t.Fatalf("prompt %t, failure %v, writes %d", prompted, f, s.writes)
			}
		})
	}
}

func TestDevelopmentRejectsInvalidFiles(t *testing.T) {
	raw := testfixture.Synthetic(3)
	corrupt := packagefile.TestDevelopment(raw, packagefile.Classic)
	corrupt[len(corrupt)/2] ^= 1
	for _, tc := range []struct {
		name string
		data []byte
	}{
		{"raw.uf2", raw},
		{"renamed.b1fw", raw},
		{"corrupt.b1fw", corrupt},
	} {
		t.Run(tc.name, func(t *testing.T) {
			s, m, r := setup(t, "install-dev")
			r.Source = filepath.Join(r.Folder, tc.name)
			if err := os.WriteFile(r.Source, tc.data, 0600); err != nil {
				t.Fatal(err)
			}
			if f := m.Run(t.Context(), r, s); f == nil || f.Code != 4 || s.stage != Info || s.reads != 0 || s.approvals != 0 || s.writes != 0 {
				t.Fatalf("unexpected result: %v, stage %d", f, s.stage)
			}
		})
	}
}

func TestDevelopmentInstall(t *testing.T) {
	for _, variant := range []string{packagefile.Classic, packagefile.Standalone} {
		t.Run(variant, func(t *testing.T) {
			s, m, r := setup(t, "install-dev")
			if err := os.WriteFile(r.Source, packagefile.TestDevelopment(testfixture.Synthetic(3), variant), 0600); err != nil {
				t.Fatal(err)
			}
			checkDevelopmentInstall(t, s, m, r, variant)
		})
	}
}

func checkDevelopmentInstall(t *testing.T, s *scenario, m Manager, r Request, variant string) {
	t.Helper()
	pkg, err := packagefile.Load(r.Source, nil)
	if err != nil {
		t.Fatal(err)
	}
	s.approve = func(summary Summary) bool {
		p := summary.Package
		if summary.Request != r || p.Kind != packagefile.Development || p.Variant != variant || p.Version != "" || p.Digest != pkg.Digest {
			t.Fatal("wrong approval summary")
		}
		saved, err := packagefile.Load(summary.BackupPath, nil)
		if err != nil || saved.Kind != packagefile.Backup || saved.BoardID != s.b.BoardID || !bytes.Equal(saved.Image, s.data) ||
			s.saved != summary.BackupPath || s.reads != 1 || s.writes != 0 {
			t.Fatal("missing or incorrect backup before approval", err)
		}
		return true
	}
	if f := m.Run(t.Context(), r, s); f != nil || s.approvals != 1 || s.reads != 2 || s.writes != 1 || !bytes.Equal(s.data, pkg.Image) {
		t.Fatalf("failure %v, approvals %d, reads %d, writes %d", f, s.approvals, s.reads, s.writes)
	}
	out := strings.Join(s.status, "\n")
	if !strings.Contains(out, "미서명") || strings.Contains(out, "배포자 서명 확인") ||
		!strings.Contains(out, "실제 입력은 아직 확인되지 않았습니다") || !strings.Contains(out, "mfskgw") {
		t.Fatalf("wrong development guidance: %s", out)
	}
}

func TestPythonCompatibility(t *testing.T) {
	dir := os.Getenv("B1FW_COMPAT")
	if dir == "" {
		t.Skip("run package compatibility script")
	}
	key, err := os.ReadFile(filepath.Join(dir, "test.pub"))
	if err != nil {
		t.Fatal(err)
	}
	for _, tc := range []struct{ name, variant string }{
		{"development", packagefile.Classic}, {"renamed-development", packagefile.Standalone},
	} {
		t.Run(tc.name, func(t *testing.T) {
			s, m, r := setup(t, "install-dev")
			r.Source = filepath.Join(dir, tc.name+".b1fw")
			checkDevelopmentInstall(t, s, m, r, tc.variant)
		})
	}
	for _, tc := range []struct{ action, name string }{
		{"install", "development"}, {"install", "renamed-development"}, {"install", "invalid-unknown"},
		{"install", "invalid-snapshot"}, {"install", "invalid-sebeolsik390-standalone"}, {"restore", "invalid-backup"},
		{"install-dev", "invalid-sebeolsik390-standalone"}, {"install-dev", "renamed-release"}, {"restore", "renamed-development"},
	} {
		t.Run(tc.action+"/"+tc.name, func(t *testing.T) {
			s, m, r := setup(t, tc.action)
			m.Key = key
			r.Source = filepath.Join(dir, tc.name+".b1fw")
			if f := m.Run(t.Context(), r, s); f == nil || f.Code != 4 || s.approvals != 0 || s.writes != 0 || s.reads != 0 {
				t.Fatalf("%s: %v", tc.name, f)
			}
		})
	}
}
