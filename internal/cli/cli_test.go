package cli

import (
	"bufio"
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/device"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/manager"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/menu"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
)

func TestArguments(t *testing.T) {
	for _, bad := range []string{
		"install --yes", "restore", "backup --force", "install x --yes", "backup --output", "verify a b", "unknown",
		"install-dev", "install-dev --yes", "install-dev x --yes", "install-dev x --force", "install-dev x --backup-dir",
		"install-dev x --backup-dir --yes", "install-dev x --backup-dir dir --force", "install-dev x --output dir",
	} {
		if _, ok := parse(strings.Fields(bad)); ok {
			t.Error(bad)
		}
	}
	for _, action := range []string{"install", "install-dev"} {
		r, ok := parse([]string{action, "파일.b1fw"})
		if !ok || r.Action != action || r.Source != "파일.b1fw" || r.Folder != "" {
			t.Fatal(r)
		}
		r, ok = parse([]string{action, "\"새 파일.b1fw\"", "--backup-dir", "내 백업"})
		if !ok || r.Action != action || r.Source != "새 파일.b1fw" || r.Folder != "내 백업" {
			t.Fatal(r)
		}
	}
	if !strings.Contains(help, "install-dev 파일.b1fw [--backup-dir 폴더]") {
		t.Fatal(help)
	}
}
func TestLock(t *testing.T) {
	unlock, ok := lock()
	if !ok {
		t.Fatal("failed to acquire")
	}
	defer unlock()
	if release, ok := lock(); ok {
		release()
		t.Fatal("double acquisition")
	}
}

type offline struct{ device.Device }

func (offline) Scan() (device.Scan, error) { return device.Scan{}, nil }
func TestMenuAndVerify(t *testing.T) {
	dir := t.TempDir()
	data, err := packagefile.Snapshot(testfixture.Synthetic(2), "nRF52840-test")
	path := filepath.Join(dir, "한글 경로.b1fw")
	if err != nil || os.WriteFile(path, data, 0600) != nil {
		t.Fatal(err)
	}
	var out bytes.Buffer
	c := &menu.Console{Context: t.Context(), In: bufio.NewReader(strings.NewReader("invalid\n4\n1\n0\n")), Out: &out}
	a := app{Console: c, exeDir: dir, manager: manager.Manager{Device: offline{}}}
	if code := a.interactive(); code != 0 || !strings.Contains(out.String(), "출처 미인증") {
		t.Fatal(code, out.String())
	}
	if !strings.Contains(out.String(), "관리자 v1.1.0") {
		t.Fatal(out.String())
	}
	for action, want := range map[string]string{"version": "b1fw 1.1.0", "help": "관리자 v1.1.0"} {
		out.Reset()
		if a.execute(manager.Request{Action: action}) != 0 || !strings.Contains(out.String(), want) {
			t.Fatal(out.String())
		}
	}
	c.Saved(path)
	if strings.Contains(out.String(), dir) || !strings.Contains(out.String(), filepath.Base(path)) {
		t.Fatal("redirected log path")
	}
	c.TerminalOutput = true
	if c.FileLabel(path) != path {
		t.Fatal("missing interactive path")
	}
	if code := a.execute(manager.Request{Action: "verify", Source: path}); code != 0 {
		t.Fatal(code)
	}
	if code := a.execute(manager.Request{Action: "restore", Source: path}); code != 6 {
		t.Fatal("non-terminal", code)
	}
}

// Drive the real console from the two polling boundaries. No USB discovery.
type portSwitch struct {
	device.Device
	boot   bool
	writes int
	visits int
}

func (d *portSwitch) Scan() (device.Scan, error) {
	if d.boot {
		return device.Scan{Boots: []device.Boot{{
			VID: 0x239a, PID: 0x29, Token: "boot-token", Serial: "SAMPLE123", Port: "boot-port",
			Root: "virtual-volume", BoardID: "nRF52840-test",
		}}}, nil
	}
	return device.Scan{Keyboards: []device.Keyboard{{
		VID: 0x3434, PID: 0x071a, Token: "normal-token", Serial: "SAMPLE123", Port: "normal-port",
	}}}, nil
}
func (d *portSwitch) ScanForBoot(device.Keyboard) (device.Scan, error) {
	d.boot = true
	d.visits++
	return d.Scan()
}
func (d *portSwitch) ScanForReturn(device.Boot) (device.Scan, error) {
	d.boot = false
	return d.Scan()
}
func (d *portSwitch) IsBootVolume(device.Boot, string) (bool, error) { return false, nil }
func (d *portSwitch) Read(device.Boot) ([]byte, error)               { return testfixture.Synthetic(2), nil }
func (d *portSwitch) Write(_ device.Boot, _ []byte, guard func() error) error {
	if err := guard(); err != nil {
		return err
	}
	d.writes++
	return nil
}

func TestDevelopmentInstall(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "이름 바꾼 파일.b1fw")
	for _, tc := range []struct {
		mode, variant, answer string
		code, writes          int
	}{
		{"menu", packagefile.Classic, "1\n", 0, 1},
		{"path", packagefile.Standalone, "1\r\n", 0, 1},
		{"command", packagefile.Classic, "1\n", 0, 1},
		{"command", packagefile.Standalone, "1\n", 0, 1},
		{"menu", packagefile.Standalone, "", 6, 0}, // Only a pasted 1 in the menu buffer.
		{"command", packagefile.Classic, "\n", 6, 0},
		{"path", packagefile.Standalone, "0\n", 6, 0},
	} {
		t.Run(tc.mode+"/"+tc.variant, func(t *testing.T) {
			data := packagefile.TestDevelopment(testfixture.Synthetic(3), tc.variant)
			if err := os.WriteFile(path, data, 0600); err != nil {
				t.Fatal(err)
			}
			folder, err := filepath.EvalSymlinks(t.TempDir())
			if err != nil {
				t.Fatal(err)
			}
			input := "6\n1\n\n1\n"
			if tc.mode == "path" {
				input = "6\n8\n\"" + path + "\"\n" + folder + "\n"
			}
			var out strings.Builder
			d := &portSwitch{}
			c := &menu.Console{Context: t.Context(), In: bufio.NewReader(strings.NewReader(input)), Out: &out, TerminalOutput: true}
			prompts := 0
			c.ResetInput = func() error {
				prompts++
				if d.boot || d.visits != 1 || d.writes != 0 || !strings.Contains(out.String(), "백업 완료 · "+folder) {
					t.Fatal("approval before backup and normal return", out.String())
				}
				if tc.answer != "" {
					c.In.Reset(strings.NewReader(tc.answer))
				}
				return nil
			}
			a := app{Console: c, exeDir: dir, manager: manager.Manager{Device: d}}
			var code int
			if tc.mode == "command" {
				r, ok := parse([]string{"install-dev", path, "--backup-dir", folder})
				if !ok {
					t.Fatal("parse")
				}
				code = a.execute(r)
			} else {
				if tc.mode == "menu" {
					a.defaultFolder = folder
				}
				code = a.interactive()
				if !strings.Contains(out.String(), "6. 개발용 펌웨어 설치") {
					t.Fatal(out.String())
				}
			}
			if code != tc.code || prompts != 1 || d.visits != 1+tc.writes || d.writes != tc.writes ||
				strings.Count(out.String(), "개발용 펌웨어 설치를 승인하시겠습니까?") != 1 {
				t.Fatalf("code %d, prompts %d, visits %d, writes %d\n%s", code, prompts, d.visits, d.writes, out.String())
			}
		})
	}
}

func TestDevelopmentRestrictions(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "release.b1fw")
	if err := os.WriteFile(path, packagefile.TestDevelopment(testfixture.Synthetic(3), packagefile.Standalone), 0600); err != nil {
		t.Fatal(err)
	}
	var out strings.Builder
	d := &portSwitch{}
	c := &menu.Console{Context: t.Context(), Out: &out}
	a := app{Console: c, defaultFolder: dir, manager: manager.Manager{Device: d}}
	if code := a.execute(manager.Request{Action: "verify", Source: path}); code != 0 || !strings.Contains(out.String(), "개발용 · 미서명") {
		t.Fatal(code, out.String())
	}
	if code := a.execute(manager.Request{Action: "install-dev", Source: path}); code != 6 {
		t.Fatal("non-terminal", code)
	}
	c.ResetInput = func() error { t.Fatal("unexpected approval"); return nil }
	if code := a.execute(manager.Request{Action: "install", Source: path}); code != 4 || !strings.Contains(out.String(), "공개키") {
		t.Fatal(code, out.String())
	}
	backup, err := packagefile.Snapshot(testfixture.Synthetic(2), "nRF52840-test")
	if err != nil || os.WriteFile(path, backup, 0600) != nil {
		t.Fatal("backup fixture")
	}
	c.In = bufio.NewReader(strings.NewReader("6\n8\n" + path + "\n\n"))
	if code := a.interactive(); code != 4 || d.visits != 0 || d.writes != 0 {
		t.Fatal(code, out.String())
	}
}

func TestPortChangeConsole(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "backup.b1fw")
	data, err := packagefile.Snapshot(testfixture.Synthetic(2), "nRF52840-test")
	if err != nil || os.WriteFile(path, data, 0600) != nil {
		t.Fatal("fixture")
	}
	for _, mode := range []string{"menu", "command"} {
		t.Run(mode, func(t *testing.T) {
			var out strings.Builder
			d := &portSwitch{}
			c := &menu.Console{Context: t.Context(), In: bufio.NewReader(strings.NewReader("3\n1\n")), Out: &out}
			prompts := 0
			c.ResetInput = func() error {
				if d.boot || prompts >= 2 {
					t.Fatal("unexpected prompt")
				}
				prompts++ // Own-backup check, then one write approval.
				c.In.Reset(strings.NewReader("1\n"))
				return nil
			}
			a := app{Console: c, exeDir: dir, manager: manager.Manager{Device: d}}
			var code int
			if mode == "menu" {
				code = a.interactive()
			} else {
				code = a.execute(manager.Request{Action: "restore", Source: path})
			}
			output := out.String()
			if code != 0 || prompts != 2 || d.writes != 1 || strings.Count(output, "복원을 승인") != 1 ||
				strings.Count(output, "일련번호가 일치") != 4 {
				t.Fatalf("code %d, prompts %d, writes %d", code, prompts, d.writes)
			}
			for _, secret := range []string{"normal-port", "boot-port", "normal-token", "boot-token", "virtual-volume", "SAMPLE123"} {
				if strings.Contains(output, secret) {
					t.Fatal("device identifier in console output")
				}
			}
		})
	}
}
