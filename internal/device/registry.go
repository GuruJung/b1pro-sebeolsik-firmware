package device

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"
)

// IORegistry nodes can be repeated both under hubs and as top-level results.
// A medium belongs exclusively to its closest USB device ancestor.
type registryNode struct {
	Class    string         `plist:"IOObjectClass"`
	ID       uint64         `plist:"IORegistryEntryID"`
	VID      uint64         `plist:"idVendor"`
	PID      uint64         `plist:"idProduct"`
	Location uint64         `plist:"locationID"`
	Serial   string         `plist:"USB Serial Number"`
	BSD      string         `plist:"BSD Name"`
	Children []registryNode `plist:"IORegistryEntryChildren"`
}

type diskInfo struct {
	VolumeName, DeviceIdentifier, BusProtocol, FilesystemType, MountPoint string
}

var bsdDisk = regexp.MustCompile(`^disk[0-9]+(s[0-9]+)*$`)

func registryScan(roots []registryNode, disk func(string) (diskInfo, error), mount func(string, string) (uint64, error)) (Scan, error) {
	var out Scan
	seen := make(map[uint64]bool)
	var walk func(registryNode, *Keyboard, *bool) error
	walk = func(node registryNode, owner *Keyboard, hasVolume *bool) error {
		if node.Class == "IOUSBHostDevice" || node.Class == "AppleUSBDevice" {
			if node.ID == 0 || node.VID > 65535 || node.PID > 65535 {
				return errScan
			}
			if seen[node.ID] {
				return nil
			}
			seen[node.ID] = true
			dev := Keyboard{Port: strconv.FormatUint(node.Location, 10), Token: strconv.FormatUint(node.ID, 10), Serial: SerialID(node.Serial), VID: uint16(node.VID), PID: uint16(node.PID)}
			boot := false
			for _, child := range node.Children {
				if err := walk(child, &dev, &boot); err != nil {
					return err
				}
			}
			if !boot && dev.VID == 0x3434 {
				if node.Location == 0 || node.PID == 0 {
					return errScan
				}
				out.Keyboards = append(out.Keyboards, dev)
			}
			return nil
		}
		if owner != nil && bsdDisk.MatchString(node.BSD) {
			info, err := disk(node.BSD)
			if err != nil {
				return err
			}
			if info.VolumeName == "NRF52BOOT" {
				*hasVolume = true
				// Disk Arbitration may announce a medium before mounting it.
				if info.MountPoint != "" {
					name, ok := strings.CutPrefix(info.MountPoint, "/Volumes/")
					if !ok || name == "" || strings.Contains(name, "/") || name == "." || name == ".." ||
						owner.Port == "0" || node.ID == 0 || info.DeviceIdentifier != node.BSD || info.BusProtocol != "USB" || info.FilesystemType != "msdos" {
						return errScan
					}
					id, err := mount(info.MountPoint, node.BSD)
					if err != nil {
						return err
					}
					out.Boots = append(out.Boots, Boot{Port: owner.Port, Token: fmt.Sprintf("%s:%d:%d", owner.Token, node.ID, id), Serial: owner.Serial, Root: info.MountPoint, VID: owner.VID, PID: owner.PID})
				}
			}
		}
		for _, child := range node.Children {
			if err := walk(child, owner, hasVolume); err != nil {
				return err
			}
		}
		return nil
	}
	for _, root := range roots {
		if err := walk(root, nil, nil); err != nil {
			return Scan{}, err
		}
	}
	return out, nil
}
