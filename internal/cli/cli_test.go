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
