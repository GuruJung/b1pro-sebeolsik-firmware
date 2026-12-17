package backup

import (
	"context"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
)

func TestPreserve(t *testing.T) {
	dir := t.TempDir()
	f, err := Open(dir)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	data, err := packagefile.Snapshot(testfixture.Synthetic(3), "nRF52840-test")
	if err != nil {
		t.Fatal(err)
	}
	a, err := f.Save(t.Context(), data)
	if err != nil || !strings.HasSuffix(a, "-First.b1fw") {
		t.Fatal(err)
	}
	b, err := f.Save(t.Context(), data)
	if err != nil || a == b || strings.HasSuffix(b, "-First.b1fw") {
		t.Fatal(err)
	}
	ctx, cancel := context.WithCancel(t.Context())
	cancel()
	if _, err := f.Save(ctx, data); err == nil {
		t.Fatal("ignored cancellation")
	}
	if files, err := os.ReadDir(dir); err != nil || len(files) != 2 {
		t.Fatal(files, err)
	}
	if err := os.WriteFile(b, []byte("changed"), 0600); err != nil {
		t.Fatal(err)
	}
	if !f.matches(filepath.Base(a), data) || f.matches(filepath.Base(b), data) {
		t.Fatal("readback comparison")
	}
}

func TestDiskFull(t *testing.T) {
	dir := t.TempDir()
	f, err := Open(dir)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	data, err := packagefile.Snapshot(testfixture.Synthetic(3), "nRF52840-test")
	if err != nil {
		t.Fatal(err)
	}
	existing, err := f.Save(t.Context(), data)
	if err != nil {
		t.Fatal(err)
	}
	_, err = f.save(t.Context(), data, func(file *os.File, b []byte) (int, error) {
		n, _ := file.Write(b[:128])
		return n, syscall.ENOSPC
	})
	if err == nil || !f.matches(filepath.Base(existing), data) {
		t.Fatal("expected safe backup failure")
	}
	entries, err := os.ReadDir(dir)
	if err != nil || len(entries) != 1 {
		t.Fatal(entries, err)
	}
}
