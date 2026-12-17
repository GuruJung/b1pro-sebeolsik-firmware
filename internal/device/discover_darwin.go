package device

import (
	"context"
	"os/exec"
	"time"

	"golang.org/x/sys/unix"
	"howett.net/plist"
)

// Confirm the current mount against the actual BSD device, including
// the case where an ordinary directory was left at the old mount point.
func mountID(path, bsd string) (uint64, error) {
	var fs unix.Statfs_t
	var st unix.Stat_t
	if unix.Lstat(path, &st) != nil || st.Mode&unix.S_IFMT != unix.S_IFDIR || unix.Statfs(path, &fs) != nil ||
		unix.ByteSliceToString(fs.Mntonname[:]) != path || unix.ByteSliceToString(fs.Mntfromname[:]) != "/dev/"+bsd ||
		unix.ByteSliceToString(fs.Fstypename[:]) != "msdos" {
		return 0, errScan
	}
	return uint64(st.Dev), nil
}

func discover() (Scan, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	query := func(dst any, command string, args ...string) error {
		data, err := exec.CommandContext(ctx, command, args...).Output()
		if err != nil {
			return errScan
		}
		if _, err = plist.Unmarshal(data, dst); err != nil {
			return errScan
		}
		return nil
	}
	var roots []registryNode
	if err := query(&roots, "/usr/sbin/ioreg", "-a", "-r", "-c", "IOUSBHostDevice"); err != nil {
		return Scan{}, err
	}
	return registryScan(roots, func(name string) (diskInfo, error) {
		var info diskInfo
		err := query(&info, "/usr/sbin/diskutil", "info", "-plist", "/dev/"+name)
		return info, err
	}, mountID)
}
