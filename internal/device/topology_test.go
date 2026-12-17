package device

import (
	"howett.net/plist"
	"testing"
)

func TestRegistryHubAndMount(t *testing.T) {
	const example = `<?xml version="1.0"?><plist version="1.0"><array><dict>
	<key>IOObjectClass</key><string>IOUSBHostDevice</string>
	<key>IORegistryEntryID</key><integer>123</integer>
	<key>idVendor</key><integer>0x3434</integer>
	<key>idProduct</key><integer>1818</integer>
	<key>locationID</key><integer>10</integer>
	<key>USB Serial Number</key><string>abc49301</string>
	</dict></array></plist>`
	var key []registryNode
	if _, err := plist.Unmarshal([]byte(example), &key); err != nil {
		t.Fatal(err)
	}
	boot := registryNode{Class: "IOUSBHostDevice", ID: 234, VID: 0x3434, PID: 0x8888, Location: 11, Serial: "abc49301", Children: []registryNode{{Children: []registryNode{{ID: 404, BSD: "disk2s1"}}}}}
	hub := registryNode{Class: "IOUSBHostDevice", ID: 345, VID: 1, PID: 2, Location: 1, Children: []registryNode{key[0], boot}}
	disk := diskInfo{VolumeName: "NRF52BOOT", DeviceIdentifier: "disk2s1", MountPoint: "/Volumes/NRF52BOOT", BusProtocol: "USB", FilesystemType: "msdos"}
	calls := 0
	scan := func() (Scan, error) {
		return registryScan([]registryNode{hub, key[0], boot}, func(name string) (diskInfo, error) {
			calls++
			if name != "disk2s1" {
				t.Fatal("unexpected lookup")
			}
			return disk, nil
		}, func(path, bsd string) (uint64, error) { return 44, nil })
	}
	out, err := scan()
	if err != nil || calls != 1 || len(out.Keyboards) != 1 || len(out.Boots) != 1 {
		t.Fatalf("unexpected scan %+v, %v", out, err)
	}
	if k := out.Keyboards[0]; k.Port != "10" || k.Serial != "ABC49301" || k.PID != 0x71a {
		t.Fatalf("keyboard %+v", k)
	}
	if b := out.Boots[0]; b.Port != "11" || b.Token != "234:404:44" || b.Serial != "ABC49301" {
		t.Fatalf("boot %+v", b)
	}
	disk.MountPoint = ""
	if out, err = scan(); err != nil || len(out.Boots) != 0 || len(out.Keyboards) != 1 {
		t.Fatal("pending disk misidentified")
	}
	disk.MountPoint = "/Volumes/../elsewhere"
	if _, err = scan(); err == nil {
		t.Fatal("accepted mount traversal")
	}
	disk.MountPoint = "/Volumes/NRF52BOOT"
	disk.DeviceIdentifier = "disk1"
	if _, err = scan(); err == nil {
		t.Fatal("accepted unrelated disk")
	}
}

func TestPnPParentAndIdentity(t *testing.T) {
	if _, ok := parseUSB(`USB\VID_3434&PID_071A&MI_00\ABC49301`); ok {
		t.Fatal("composite child")
	}
	dev, ok := parseUSB(`USB\VID_3434&PID_071A\abc49301`)
	if !ok || dev.vid != 0x3434 || dev.pid != 0x071a {
		t.Fatal("physical USB node")
	}
	usb := map[uint32]usbNode{7: dev}
	parent := func(id uint32) (uint32, error) { return id - 1, nil }
	if n, err := usbParent([]uint32{10}, usb, parent); err != nil || n != 7 {
		t.Fatal("disk parent")
	}
	for _, disks := range [][]uint32{nil, {10, 11}, {6}} {
		if _, err := usbParent(disks, usb, parent); err == nil {
			t.Fatal("ambiguous or missing disk parent")
		}
	}
	const port = "PCIROOT(0)#USBROOT(0)#USB(4)\x00\x00"
	first, err := dev.keyboard(7, port, 111, 0x10)
	if err != nil || first.Serial != "ABC49301" {
		t.Fatal("unique identity")
	}
	next, err := dev.keyboard(7, port, 112, 0)
	if err != nil || next.Serial != "" || next.Token == first.Token || next.Port != first.Port {
		t.Fatal("unreliable identity or stale arrival")
	}
	if _, err = dev.keyboard(7, port, 0, 0x10); err == nil {
		t.Fatal("missing arrival")
	}
	if _, err = dev.keyboard(7, "PCIROOT(0)", 112, 0x10); err == nil {
		t.Fatal("missing location")
	}
}
