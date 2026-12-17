package device

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"
)

// Windows creates separate PnP nodes for composite interfaces and HID
// collections. Only the physical USB parent can identify a connection.
var physicalUSB = regexp.MustCompile(`^USB\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})\\([^\\]+)$`)

type usbNode struct {
	vid, pid uint16
	instance string
}

func parseUSB(name string) (usbNode, bool) {
	s := physicalUSB.FindStringSubmatch(strings.ToUpper(name))
	if s == nil {
		return usbNode{}, false
	}
	vid, _ := strconv.ParseUint(s[1], 16, 16)
	pid, _ := strconv.ParseUint(s[2], 16, 16)
	return usbNode{uint16(vid), uint16(pid), s[3]}, true
}

func (n usbNode) keyboard(id uint32, locationPaths string, arrival uint64, caps uint32) (Keyboard, error) {
	k := Keyboard{VID: n.vid, PID: n.pid, Token: fmt.Sprintf("%d:%x", id, arrival)}
	if caps&0x10 != 0 { // CM_DEVCAP_UNIQUEID; otherwise Windows synthesizes a port-specific ID.
		k.Serial = SerialID(n.instance)
	}
	for path := range strings.SplitSeq(strings.ToUpper(locationPaths), "\x00") {
		if strings.Contains(path, "#USB(") {
			k.Port = path
			break
		}
	}
	if k.Port == "" || arrival == 0 {
		return Keyboard{}, errScan
	}
	return k, nil
}

// Exactly one disk interface must match the volume's storage device number.
func usbParent(disks []uint32, usb map[uint32]usbNode, parent func(uint32) (uint32, error)) (uint32, error) {
	if len(disks) != 1 {
		return 0, errScan
	}
	node := disks[0]
	for range 64 {
		if _, ok := usb[node]; ok {
			return node, nil
		}
		next, err := parent(node)
		if err != nil {
			return 0, errScan
		}
		node = next
	}
	return 0, errScan
}
