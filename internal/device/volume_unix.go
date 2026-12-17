//go:build darwin || linux

package device

import (
	"os"
	"syscall"
)

func reparse(info os.FileInfo) bool { return info.Mode()&os.ModeSymlink != 0 }

func sameVolume(f *os.File, path string) bool {
	a, err := f.Stat()
	if err != nil {
		return false
	}
	b, err := os.Stat(path)
	return err == nil && a.Sys().(*syscall.Stat_t).Dev == b.Sys().(*syscall.Stat_t).Dev
}

func (Native) IsBootVolume(b Boot, folder string) (bool, error) {
	a, err := os.Stat(folder)
	if err != nil {
		return false, errFile
	}
	root, err := os.Stat(b.Root)
	if err != nil {
		return false, errFile
	}
	return a.Sys().(*syscall.Stat_t).Dev == root.Sys().(*syscall.Stat_t).Dev, nil
}
