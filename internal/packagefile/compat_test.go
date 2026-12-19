package packagefile_test

import (
	"bytes"
	"os"
	"path/filepath"
	"testing"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
)

// scripts/test-firmware-cli.py owns a fresh working directory and an ephemeral
// key pair. No key or firmware is enrolled or persisted by the CLI.
func TestPythonCompatibility(t *testing.T) {
	dir := os.Getenv("B1FW_COMPAT")
	if dir == "" {
		t.Skip("run scripts/test-firmware-cli.sh --compat or test-firmware-cli.ps1 -Compat")
	}
	key, err := os.ReadFile(filepath.Join(dir, "test.pub"))
	if err != nil {
		t.Fatal(err)
	}
	for _, kind := range []string{packagefile.Backup, packagefile.Release, packagefile.Development} {
		p, err := packagefile.Load(filepath.Join(dir, kind+".b1fw"), key)
		if err != nil || p.Kind != kind {
			t.Fatalf("Python %s: %v", kind, err)
		}
		if kind == packagefile.Backup && !bytes.Equal(p.Image, testfixture.Synthetic(7)) {
			t.Fatal("backup payload changed")
		}
		if kind == packagefile.Release && p.Version != "1.0.2-ZK" {
			t.Fatal("lost build version")
		}
	}
	legacy := os.Getenv("B1FW_OLD_READER") == "1"
	for _, kind := range []string{packagefile.Release, packagefile.Development} {
		p, err := packagefile.Load(filepath.Join(dir, "renamed-"+kind+".b1fw"), key)
		if legacy {
			if err == nil {
				t.Fatal("old reader accepted standalone")
			}
		} else if err != nil || p.Kind != kind {
			t.Fatalf("standalone %s: %v", kind, err)
		} else if p.Commit != "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb" ||
			(kind == packagefile.Release && p.Version != "1.0.0") ||
			(kind == packagefile.Development && p.Version != "") {
			t.Fatal("standalone build metadata mismatch")
		}
	}
	for _, name := range []string{"unknown", "snapshot", "sebeolsik390-standalone", "backup"} {
		if _, err := packagefile.Load(filepath.Join(dir, "invalid-"+name+".b1fw"), key); err == nil {
			t.Fatalf("accepted invalid fixture %s", name)
		}
	}
	if legacy {
		t.Log("Historical reader accepted classic and backup, rejected standalone")
		return
	}
	data, err := packagefile.Snapshot(testfixture.Synthetic(7), "nRF52840-test & <071a>")
	if err != nil {
		t.Fatal(err)
	}
	f, err := os.OpenFile(filepath.Join(dir, "go.b1fw"), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		t.Fatal(err)
	}
	_, err = f.Write(data)
	if closeErr := f.Close(); err != nil || closeErr != nil {
		t.Fatal(err, closeErr)
	}
}
