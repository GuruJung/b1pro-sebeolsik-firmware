package cli

import (
	"bufio"
	"bytes"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/device"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/manager"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/menu"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestArguments(t *testing.T) {
	for _, bad := range []string{"install --yes", "restore", "backup --force", "install x --yes", "backup --output", "verify a b", "unknown"} {
		if _, ok := parse(strings.Fields(bad)); ok {
			t.Error(bad)
		}
	}
	r, ok := parse([]string{"install", "\"새 파일.b1fw\"", "--backup-dir", "내 백업"})
	if !ok || r.Source != "새 파일.b1fw" || r.Folder != "내 백업" {
		t.Fatal(r)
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
	if !strings.Contains(out.String(), "관리자 v1.0.0") {
		t.Fatal(out.String())
	}
	for action, want := range map[string]string{"version": "b1fw 1.0.0", "help": "관리자 v1.0.0"} {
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
	return d.Scan()
}
func (d *portSwitch) ScanForReturn(device.Boot) (device.Scan, error) {
	d.boot = false
	return d.Scan()
}
func (d *portSwitch) Write(_ device.Boot, _ []byte, guard func() error) error {
	if err := guard(); err != nil {
		return err
	}
	d.writes++
	return nil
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
