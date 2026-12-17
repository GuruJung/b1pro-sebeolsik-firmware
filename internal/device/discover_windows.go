package device

import (
	"encoding/binary"
	"os"
	"strconv"
	"strings"
	"syscall"
	"unicode/utf16"
	"unsafe"

	"golang.org/x/sys/windows"
)

var (
	cfg         = windows.NewLazySystemDLL("cfgmgr32.dll")
	getParent   = cfg.NewProc("CM_Get_Parent")
	getProperty = cfg.NewProc("CM_Get_DevNode_PropertyW")
	// DEVPKEY_Device_LocationPaths, Capabilities and LastArrivalDate.
	location     = windows.DEVPROPKEY{FmtID: windows.DEVPROPGUID{Data1: 0xa45c254e, Data2: 0xdf1c, Data3: 0x4efd, Data4: [8]byte{0x80, 0x20, 0x67, 0xd1, 0x46, 0xa8, 0x50, 0xe0}}, PID: 37}
	capabilities = windows.DEVPROPKEY{FmtID: location.FmtID, PID: 17}
	lastArrival  = windows.DEVPROPKEY{FmtID: windows.DEVPROPGUID{Data1: 0x83da6326, Data2: 0x97a6, Data3: 0x4088, Data4: [8]byte{0x94, 0x53, 0xa1, 0x92, 0x3f, 0x57, 0x3b, 0x29}}, PID: 102}
	diskClass    = windows.GUID{Data1: 0x53f56307, Data2: 0xb6bf, Data3: 0x11d0, Data4: [8]byte{0x94, 0xf2, 0x00, 0xa0, 0xc9, 0x1e, 0xfb, 0x8b}}
)

func property(id uint32, key *windows.DEVPROPKEY, want windows.DEVPROPTYPE) ([]byte, error) {
	var kind windows.DEVPROPTYPE
	buf := make([]byte, 8192)
	size := uint32(len(buf))
	status, _, _ := getProperty.Call(uintptr(id), uintptr(unsafe.Pointer(key)), uintptr(unsafe.Pointer(&kind)),
		uintptr(unsafe.Pointer(&buf[0])), uintptr(unsafe.Pointer(&size)), 0)
	if status != 0 || kind != want || size == 0 || size > uint32(len(buf)) {
		return nil, errScan
	}
	return buf[:size], nil
}

func identity(dev usbNode, id uint32) (Keyboard, error) {
	path, err := property(id, &location, windows.DEVPROP_TYPE_STRING_LIST)
	if err != nil || len(path)%2 != 0 {
		return Keyboard{}, errScan
	}
	units := make([]uint16, len(path)/2)
	for i := range units {
		units[i] = binary.LittleEndian.Uint16(path[2*i:])
	}
	arrival, err := property(id, &lastArrival, windows.DEVPROP_TYPE_FILETIME)
	if err != nil || len(arrival) != 8 {
		return Keyboard{}, errScan
	}
	caps, err := property(id, &capabilities, windows.DEVPROP_TYPE_UINT32)
	if err != nil || len(caps) != 4 {
		return Keyboard{}, errScan
	}
	return dev.keyboard(id, string(utf16.Decode(units)), binary.LittleEndian.Uint64(arrival), binary.LittleEndian.Uint32(caps))
}

func parent(id uint32) (uint32, error) {
	var p uint32
	status, _, _ := getParent.Call(uintptr(unsafe.Pointer(&p)), uintptr(id), 0)
	if status != 0 {
		return 0, errScan
	}
	return p, nil
}

func enumerate(guid *windows.GUID, enumerator string, flags windows.DIGCF, visit func(uint32, string) error) error {
	set, err := windows.SetupDiGetClassDevsEx(guid, enumerator, 0, windows.DIGCF_PRESENT|flags, 0, "")
	if err != nil {
		return errScan
	}
	defer set.Close()
	for i := 0; ; i++ {
		dev, err := set.EnumDeviceInfo(i)
		if err == windows.ERROR_NO_MORE_ITEMS {
			return nil
		}
		if err != nil {
			return errScan
		}
		name, err := set.DeviceInstanceID(dev)
		if err != nil {
			return errScan
		}
		if err = visit(uint32(dev.DevInst), name); err != nil {
			return err
		}
	}
}

// Zero desired access suffices for IOCTL_STORAGE_GET_DEVICE_NUMBER.
func storageNumber(path string) (uint32, bool) {
	p, err := windows.UTF16PtrFromString(path)
	if err != nil {
		return 0, false
	}
	h, err := windows.CreateFile(p, 0, windows.FILE_SHARE_READ|windows.FILE_SHARE_WRITE, nil, windows.OPEN_EXISTING, 0, 0)
	if err != nil {
		return 0, false
	}
	defer windows.CloseHandle(h)
	var info [12]byte
	var used uint32
	if windows.DeviceIoControl(h, 0x002d1080, nil, 0, &info[0], 12, &used, nil) != nil || used != 12 ||
		binary.LittleEndian.Uint32(info[:]) != 7 {
		return 0, false
	} // FILE_DEVICE_DISK
	n := binary.LittleEndian.Uint32(info[4:])
	return n, n != 0xffffffff
}

func volumeDevice(number uint32, usb map[uint32]usbNode) (uint32, error) {
	var disks []uint32
	err := enumerate(&diskClass, "", windows.DIGCF_DEVICEINTERFACE, func(node uint32, name string) error {
		paths, err := windows.CM_Get_Device_Interface_List(name, &diskClass, windows.CM_GET_DEVICE_INTERFACE_LIST_PRESENT)
		if err != nil {
			return errScan
		}
		for _, path := range paths {
			if n, ok := storageNumber(path); ok && n == number {
				disks = append(disks, node)
			}
		}
		return nil
	})
	if err != nil {
		return 0, err
	}
	return usbParent(disks, usb, parent)
}

func discover() (Scan, error) {
	usb := make(map[uint32]usbNode)
	err := enumerate(nil, "USB", windows.DIGCF_ALLCLASSES, func(id uint32, name string) error {
		if dev, ok := parseUSB(name); ok {
			usb[id] = dev
		}
		return nil
	})
	if err != nil {
		return Scan{}, err
	}

	var out Scan
	var bootID uint32
	mask, err := windows.GetLogicalDrives()
	if err != nil {
		return Scan{}, errScan
	}
	for i := range 26 {
		if mask&(1<<i) == 0 {
			continue
		}
		drive := []uint16{uint16('A' + i), ':', '\\', 0}
		if windows.GetDriveType(&drive[0]) != windows.DRIVE_REMOVABLE {
			continue
		}
		var volume, label, fs [256]uint16
		if windows.GetVolumeNameForVolumeMountPoint(&drive[0], &volume[0], 256) != nil ||
			windows.GetVolumeInformation(&volume[0], &label[0], 256, nil, nil, nil, &fs[0], 256) != nil ||
			windows.UTF16ToString(label[:]) != "NRF52BOOT" {
			continue
		}
		root := windows.UTF16ToString(volume[:])
		number, ok := storageNumber(strings.TrimSuffix(root, "\\"))
		format := windows.UTF16ToString(fs[:])
		if !ok || (format != "FAT" && format != "FAT32") || len(out.Boots) > 0 {
			return Scan{}, errScan
		}
		bootID, err = volumeDevice(number, usb)
		if err != nil {
			return Scan{}, err
		}
		dev, err := identity(usb[bootID], bootID)
		if err != nil {
			return Scan{}, err
		}
		out.Boots = append(out.Boots, Boot{Port: dev.Port, Token: dev.Token + ":" + strconv.FormatUint(uint64(number), 10), Serial: dev.Serial, Root: root, VID: dev.VID, PID: dev.PID})
	}
	for id, node := range usb {
		if node.vid != 0x3434 || (len(out.Boots) > 0 && bootID == id) {
			continue
		}
		dev, err := identity(node, id)
		if err != nil {
			return Scan{}, err
		}
		out.Keyboards = append(out.Keyboards, dev)
	}
	return out, nil
}

func reparse(info os.FileInfo) bool {
	return info.Sys().(*syscall.Win32FileAttributeData).FileAttributes&windows.FILE_ATTRIBUTE_REPARSE_POINT != 0
}

// Query the final volume GUID by handle, following any mounted folder aliases.
func volumeID(f *os.File) (string, error) {
	buf := make([]uint16, 32768)
	n, err := windows.GetFinalPathNameByHandle(windows.Handle(f.Fd()), &buf[0], uint32(len(buf)), 1) // VOLUME_NAME_GUID
	if err != nil || n >= uint32(len(buf)) {
		return "", errFile
	}
	path := windows.UTF16ToString(buf[:n])
	prefix, _, ok := strings.Cut(path, "}\\")
	if !ok || !strings.HasPrefix(prefix, "\\\\?\\Volume{") {
		return "", errFile
	}
	return prefix + "}\\", nil
}

func sameVolume(f *os.File, path string) bool {
	dir, err := os.Open(path)
	if err != nil {
		return false
	}
	defer dir.Close()
	a, err := volumeID(dir)
	if err != nil {
		return false
	}
	b, err := volumeID(f)
	return err == nil && strings.EqualFold(a, b)
}

func (Native) IsBootVolume(b Boot, folder string) (bool, error) {
	dir, err := os.Open(folder)
	if err != nil {
		return false, errFile
	}
	defer dir.Close()
	id, err := volumeID(dir)
	if err != nil {
		return false, err
	}
	return strings.EqualFold(id, b.Root), nil
}
