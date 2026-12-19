package device

import (
	"context"
	"errors"
	"os/exec"
	"strconv"
	"time"

	"golang.org/x/sys/unix"
	"howett.net/plist"
)

// Only detach the verified firmware volume after the read-only visit.
// Do not eject the USB device, force unmount, or retry against a new path.
func (n Native) UnmountReadOnly(ctx context.Context, b Boot) (bool, error) {
	return unmountReadOnly(ctx, b, n.current, func(ctx context.Context, root string) error {
		return exec.CommandContext(ctx, "/usr/sbin/diskutil", "unmount", root).Run()
	}, func(root string) bool {
		var fs unix.Statfs_t
		err := unix.Statfs(root, &fs)
		return errors.Is(err, unix.ENOENT) || (err == nil && unix.ByteSliceToString(fs.Mntonname[:]) != root)
	})
}

func unmountReadOnly(ctx context.Context, b Boot, current func(Boot) error,
	detach func(context.Context, string) error, detached func(string) bool) (bool, error) {
	if ctx.Err() != nil || current(b) != nil {
		return false, errChanged
	}
	if b.Root != "/Volumes/NRF52BOOT" || b.Serial == "" {
		return false, nil
	}
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	if ctx.Err() != nil || detach(ctx, b.Root) != nil {
		return false, nil
	}
	return detached(b.Root), nil
}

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

func decodeRegistry(data []byte) ([]registryNode, error) {
	// With no USB devices during re-enumeration, ioreg exits successfully
	// with zero bytes instead of an empty plist. Only ioreg does this.
	if len(data) == 0 {
		return nil, nil
	}
	var roots []registryNode
	if _, err := plist.Unmarshal(data, &roots); err != nil {
		return nil, errScan
	}
	return roots, nil
}

func usbRoots(ctx context.Context, media bool) ([]registryNode, error) {
	args := []string{"-a", "-r", "-c", "IOUSBHostDevice"}
	if media {
		// Include the BSD Name on descendant IOMedia nodes.
		args = append(args, "-l")
	}
	data, err := exec.CommandContext(ctx, "/usr/sbin/ioreg", args...).Output()
	if err != nil {
		return nil, errScan
	}
	return decodeRegistry(data)
}

// Listing all descendants of a live HID device can take longer than its
// transition to boot mode. A shallow listing can only prolong the wait.
func (n Native) ScanForBoot(k Keyboard) (Scan, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	roots, err := usbRoots(ctx, false)
	if err != nil || stillNormal(roots, k) {
		return Scan{}, err
	}
	return n.Scan()
}

func stillNormal(roots []registryNode, k Keyboard) bool {
	if len(roots) != 1 {
		return false
	}
	r := roots[0]
	return (r.Class == "IOUSBHostDevice" || r.Class == "AppleUSBDevice") &&
		r.VID == uint64(k.VID) && r.PID == uint64(k.PID) &&
		strconv.FormatUint(r.ID, 10) == k.Token && strconv.FormatUint(r.Location, 10) == k.Port &&
		SerialID(r.Serial) == k.Serial
}

// Finder can unmount and remount the same bootloader with a new BSD name.
// Do not open its disappearing volume while waiting for the normal keyboard.
// A USB-only observation can only keep us waiting, never authorize a return.
func (n Native) ScanForReturn(boot Boot) (Scan, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	roots, err := usbRoots(ctx, true)
	if err != nil {
		return Scan{}, err
	}
	waiting, err := bootStillConnected(roots, boot)
	if err != nil || waiting {
		return Scan{}, err
	}
	return n.Scan()
}

func bootStillConnected(roots []registryNode, boot Boot) (bool, error) {
	seen := map[uint64]bool{}
	waiting := false
	var visit func(registryNode) error
	visit = func(node registryNode) error {
		if node.Class == "IOUSBHostDevice" || node.Class == "AppleUSBDevice" {
			if node.ID == 0 {
				return errScan
			}
			if seen[node.ID] {
				return nil
			}
			seen[node.ID] = true
			port := strconv.FormatUint(node.Location, 10)
			if node.VID == uint64(boot.VID) && node.PID == uint64(boot.PID) {
				if waiting || port != boot.Port || boot.Serial == "" || SerialID(node.Serial) != boot.Serial {
					return errScan
				}
				waiting = true
			}
		}
		for _, child := range node.Children {
			if err := visit(child); err != nil {
				return err
			}
		}
		return nil
	}
	for _, node := range roots {
		if err := visit(node); err != nil {
			return false, err
		}
	}
	return waiting, nil
}

func discover() (Scan, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	roots, err := usbRoots(ctx, true)
	if err != nil {
		return Scan{}, err
	}
	return registryScan(roots, func(name string) (diskInfo, error) {
		var info diskInfo
		data, err := exec.CommandContext(ctx, "/usr/sbin/diskutil", "info", "-plist", "/dev/"+name).Output()
		if err != nil {
			return diskInfo{}, errScan
		}
		if _, err := plist.Unmarshal(data, &info); err != nil {
			return diskInfo{}, errScan
		}
		return info, nil
	}, mountID)
}
