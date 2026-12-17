//go:build darwin || linux

package cli

import (
	"golang.org/x/sys/unix"
	"os"
)

func lock() (func(), bool) {
	// Use a fixed name across sessions and never follow an attacker-controlled link.
	f, err := os.OpenFile("/tmp/b1fw-3434-071a.lock", os.O_RDONLY|os.O_CREATE|unix.O_NOFOLLOW|unix.O_NONBLOCK, 0644)
	if err != nil {
		return nil, false
	}
	fi, err := f.Stat()
	if err != nil || !fi.Mode().IsRegular() || unix.Flock(int(f.Fd()), unix.LOCK_EX|unix.LOCK_NB) != nil {
		f.Close()
		return nil, false
	}
	return func() { f.Close() }, true
}
func keepWindow() {}
