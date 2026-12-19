package device

import (
	"bytes"
	"context"
	"errors"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/firmware"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
)

// All filesystem fixtures are ordinary temporary directories. Do not call
// Native.Scan or OS discovery in tests, even on supported platforms.
func TestBoardID(t *testing.T) {
	for _, test := range []struct{ info, want string }{
		{"Board-ID: nRF52840-Test\r\n", "nRF52840-Test"},
		{"Model: nRF52840\nBoard-ID: ID 1 (beta)\n", "ID 1 (beta)"},
		{"Model: nRF52840", ""},
		{"Board-ID: nRF52833", ""},
		{"Board-ID: nRF52840\nModel: nRF52833", ""},
		{"Board-ID: nRF52840\nBoard-ID: nRF52840", ""},
		{"Board-ID: anRF52840", ""},
		{"Board-ID: nrf528401", ""},
		{"Board-ID: nrf52840\x1b[0m", ""},
		{"Board-ID: nrf52840" + strings.Repeat("x", 100), ""},
	} {
		got, err := boardID([]byte(test.info))
		if got != test.want || (err != nil) != (test.want == "") {
			t.Errorf("%q: %q %v", test.info, got, err)
		}
	}
}

func TestReadSnapshot(t *testing.T) {
	b := Boot{Root: t.TempDir()}
	path := filepath.Join(b.Root, "CURRENT.UF2")
	save := func(data []byte) {
		if err := os.WriteFile(path, data, 0600); err != nil {
			t.Fatal(err)
		}
	}
	save([]byte("first"))
	current := func(Boot) error { return nil }
	got, err := readSnapshot(b, current)
	if err != nil || string(got) != "first" {
		t.Fatalf("read %q: %v", got, err)
	}
	checks := 0
	_, err = readSnapshot(b, func(Boot) error {
		checks++
		if checks == 2 {
			save([]byte("other"))
		}
		return nil
	})
	if err == nil {
		t.Fatal("accepted inconsistent bytes")
	}
	checks = 0
	_, err = readSnapshot(b, func(Boot) error {
		checks++
		if checks == 3 {
			return errChanged
		}
		return nil
	})
	if !errors.Is(err, errChanged) {
		t.Fatal("did not recheck after second read")
	}
	for _, size := range []int{0, (2 << 20) + 1} {
		save(make([]byte, size))
		if _, err = readSnapshot(b, current); err == nil {
			t.Fatalf("bad size %d", size)
		}
	}
	if _, err = readFile(b.Root, "CURRENT.UF2", 4096); err == nil {
		t.Fatal("missing bound")
	}
	if runtime.GOOS != "windows" {
		alias := filepath.Join(b.Root, "INFO_UF2.TXT")
		save([]byte("not allowed"))
		if err = os.Symlink(path, alias); err != nil {
			t.Fatal(err)
		}
		if _, err = readFile(b.Root, "INFO_UF2.TXT", 4096); err == nil {
			t.Fatal("followed symlink")
		}
		if same, err := (Native{}).IsBootVolume(b, filepath.Dir(b.Root)); err != nil || !same {
			t.Fatal("volume alias not detected")
		}
	}
}

func TestExclusiveWrite(t *testing.T) {
	allow := func() error { return nil }
	payload := make([]byte, 256)
	copy(payload, []byte{0, 0, 4, 0x20, 9, 0x10, 0, 0, 0x12, 1, 0, 2, 0, 0, 0, 0x40, 0x34, 0x34, 0x1a, 0x07})
	image, err := firmware.Encode(payload)
	if err != nil {
		t.Fatal(err)
	}
	b := Boot{Root: t.TempDir()}
	current := func(Boot) error { return nil }
	if (Native{}).writeImage(b, make([]byte, 512), allow, current) == nil {
		t.Fatal("wrote invalid data")
	}
	if err = (Native{}).writeImage(b, image, allow, current); err != nil {
		t.Fatal(err)
	}
	if (Native{}).writeImage(b, image, allow, current) == nil {
		t.Fatal("replaced previous image")
	}
	got, err := os.ReadFile(filepath.Join(b.Root, "NEW.UF2"))
	if err != nil || !bytes.Equal(got, image) {
		t.Fatal("wrong image")
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	b.Root = t.TempDir()
	target := filepath.Join(b.Root, "NEW.UF2")
	err = (Native{Context: ctx}).writeImage(b, image, allow, func(Boot) error {
		if _, err := os.Stat(target); err == nil {
			cancel()
		}
		return nil
	})
	info, statErr := os.Stat(target)
	if !errors.Is(err, context.Canceled) || statErr != nil || info.Size() != 0 {
		t.Fatal("did not honor cancellation before transfer")
	}
	for _, at := range []int{1, 2, 3} {
		b.Root = t.TempDir()
		n := 0
		err = (Native{}).writeImage(b, image, allow, func(Boot) error {
			n++
			if n == at {
				return errChanged
			}
			return nil
		})
		if !errors.Is(err, errChanged) {
			t.Fatalf("device replacement at %d: %v", at, err)
		}
		info, err := os.Stat(filepath.Join(b.Root, "NEW.UF2"))
		if at < 3 && !os.IsNotExist(err) || at == 3 && (err != nil || info.Size() != 0) {
			t.Fatalf("wrote after replacement at %d", at)
		}
	}
}

func TestGuardRunsAfterLastUSBScan(t *testing.T) {
	image := testfixture.Synthetic(2)
	b := Boot{Root: t.TempDir()}
	target := filepath.Join(b.Root, "NEW.UF2")
	connected := true
	revoked := errors.New("approval invalidated")
	err := (Native{}).writeImage(b, image, func() error {
		if !connected {
			return revoked
		}
		return nil
	}, func(Boot) error {
		if _, err := os.Stat(target); err == nil {
			connected = false
		}
		return nil
	})
	info, statErr := os.Stat(target)
	if err != revoked || statErr != nil || info.Size() != 0 {
		t.Fatal("last-minute revocation ignored", err, statErr)
	}
}

type transferProbe struct {
	fail  string
	calls string
}

func (p *transferProbe) Write(data []byte) (int, error) {
	p.calls += "W"
	switch p.fail {
	case "short":
		return len(data) - 1, nil
	case "write":
		return 0, errors.New("private file path")
	}
	return len(data), nil
}
func (p *transferProbe) Sync() error {
	p.calls += "S"
	if p.fail == "sync" {
		return errors.New("private file path")
	}
	return nil
}
func (p *transferProbe) Close() error {
	p.calls += "C"
	if p.fail == "close" {
		return errors.New("private file path")
	}
	return nil
}

func TestTransferOnce(t *testing.T) {
	for _, tc := range []struct {
		failure, calls string
		want           error
	}{
		{"", "WSC", nil}, {"write", "WC", ErrTransfer}, {"short", "WC", ErrTransfer},
		{"sync", "WSC", ErrSync}, {"close", "WSC", ErrClose},
	} {
		p := &transferProbe{fail: tc.failure}
		if err := transferOnce(p, []byte("synthetic")); err != tc.want || p.calls != tc.calls {
			t.Fatalf("%q: got %v %s", tc.failure, err, p.calls)
		}
	}
}
