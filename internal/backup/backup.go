// Package backup keeps a handle to the chosen directory across USB remounts.
package backup

import (
	"bytes"
	"context"
	"errors"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"time"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
)

type Folder struct {
	root     *os.Root
	identity os.FileInfo
}

var errBackup = errors.New("백업 폴더의 위치, 쓰기 권한과 여유 공간을 확인하세요.")

func Open(path string) (*Folder, error) {
	if path == "" {
		return nil, errBackup
	}
	path, err := filepath.Abs(path)
	if err != nil {
		return nil, errBackup
	}
	path, err = filepath.EvalSymlinks(path)
	if err != nil {
		return nil, errBackup
	}
	root, err := os.OpenRoot(path)
	if err != nil {
		return nil, errBackup
	}
	id, err := root.Stat(".")
	if err != nil {
		root.Close()
		return nil, errBackup
	}
	return &Folder{root, id}, nil
}
func (f *Folder) Close()       { f.root.Close() }
func (f *Folder) Path() string { return f.root.Name() }
func (f *Folder) Valid() bool {
	id, err := os.Lstat(f.Path())
	return err == nil && id.IsDir() && os.SameFile(f.identity, id)
}

func (f *Folder) matches(name string, original []byte) bool {
	info, err := f.root.Lstat(name)
	if err != nil || !info.Mode().IsRegular() || info.Size() != int64(len(original)) {
		return false
	}
	file, err := f.root.Open(name)
	if err != nil {
		return false
	}
	defer file.Close()
	id, err := file.Stat()
	if err != nil || !os.SameFile(info, id) {
		return false
	}
	b, err := io.ReadAll(io.LimitReader(file, int64(len(original))+1))
	return err == nil && bytes.Equal(b, original)
}

// Save publishes a fully synced, re-read package using a no-replace hard link.
// On filesystems without hard links fail closed instead of risking an overwrite.
func (f *Folder) Save(ctx context.Context, raw []byte) (string, error) {
	return f.save(ctx, raw, (*os.File).Write)
}

func (f *Folder) save(ctx context.Context, raw []byte, write func(*os.File, []byte) (int, error)) (string, error) {
	pkg, err := packagefile.Parse(raw, nil)
	if err != nil || pkg.Kind != "backup" || !f.Valid() {
		return "", errBackup
	}
	existing, err := fs.Glob(f.root.FS(), "B1Pro-071A-Backup-*.b1fw")
	if err != nil {
		return "", errBackup
	}
	name := "B1Pro-071A-Backup-" + time.Now().Format("20060102-150405.000000000")
	if len(existing) == 0 {
		name += "-First"
	}
	name += ".b1fw"
	tmp := "." + name + ".tmp"
	if err := ctx.Err(); err != nil {
		return "", err
	}
	out, err := f.root.OpenFile(tmp, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		return "", errBackup
	}
	defer f.root.Remove(tmp)
	_, err = write(out, raw)
	if err == nil {
		err = out.Sync()
	}
	if closeErr := out.Close(); err != nil || closeErr != nil || !f.matches(tmp, raw) || !f.Valid() {
		return "", errBackup
	}
	if err := ctx.Err(); err != nil {
		return "", err
	}
	if f.root.Link(tmp, name) != nil || !f.matches(name, raw) || !f.Valid() {
		return "", errBackup
	}
	return filepath.Join(f.Path(), name), nil
}
