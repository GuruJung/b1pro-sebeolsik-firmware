package device

import (
	"context"
	"testing"
)

func TestRegistryDuringUSBTransition(t *testing.T) {
	if roots, err := decodeRegistry(nil); err != nil || len(roots) != 0 {
		t.Fatal("no class match should keep waiting for the keyboard")
	}
	if _, err := decodeRegistry([]byte("<plist><array>")); err != errScan {
		t.Fatal("truncated data must stop the operation")
	}
	const connected = `<plist version="1.0"><array><dict>
		<key>IOObjectClass</key><string>IOUSBHostDevice</string>
		<key>idVendor</key><integer>0x3434</integer>
		<key>idProduct</key><integer>0x071a</integer>
	</dict></array></plist>`
	roots, err := decodeRegistry([]byte(connected))
	if err != nil || len(roots) != 1 || roots[0].VID != 0x3434 || roots[0].PID != 0x071a {
		t.Fatal("failed to decode the returning device")
	}
}

func TestBootloaderRemountDuringReturn(t *testing.T) {
	b := Boot{Port: "12", VID: 0x239a, PID: 0x29, Serial: "EXAMPLE123", Token: "101:202:303"}
	usb := registryNode{Class: "IOUSBHostDevice", ID: 101, Location: 12, VID: 0x239a, PID: 0x29, Serial: b.Serial}
	for _, bsd := range []string{"disk4", "", "disk5"} {
		usb.Children = []registryNode{{Class: "IOMedia", BSD: bsd}}
		hub := registryNode{Class: "IOUSBHostDevice", ID: 1, Children: []registryNode{usb}}
		if wait, err := bootStillConnected([]registryNode{hub, usb}, b); err != nil || !wait {
			t.Fatalf("volume transition: %v", err)
		}
	}
	for _, name := range []string{"duplicate", "serial", "port", "missing"} {
		other := usb
		other.ID++
		nodes := []registryNode{other}
		switch name {
		case "duplicate":
			nodes = append(nodes, usb)
		case "serial":
			nodes[0].Serial = "OTHER9876"
		case "port":
			nodes[0].Location++
		case "missing":
			nodes[0].Serial = ""
		}
		if _, err := bootStillConnected(nodes, b); err == nil {
			t.Fatalf("accepted %s", name)
		}
	}
	usb.VID, usb.PID = 0x3434, 0x071a
	if wait, err := bootStillConnected([]registryNode{usb}, b); err != nil || wait {
		t.Fatal("must perform full normal-mode check")
	}
}

func TestReadOnlyUnmount(t *testing.T) {
	for _, name := range []string{"success", "busy", "remount", "replaced", "cancel", "unexpected path", "no serial"} {
		t.Run(name, func(t *testing.T) {
			ctx, cancel := context.WithCancel(t.Context())
			defer cancel()
			b := Boot{Root: "/Volumes/NRF52BOOT", Serial: "TEST1234"}
			if name == "unexpected path" {
				b.Root = "/Volumes/NRF52BOOT 1"
			}
			if name == "no serial" {
				b.Serial = ""
			}
			calls := 0
			done, err := unmountReadOnly(ctx, b, func(got Boot) error {
				if got != b {
					t.Fatal("wrong target")
				}
				if name == "replaced" {
					return errChanged
				}
				if name == "cancel" {
					cancel()
				}
				return nil
			}, func(ctx context.Context, root string) error {
				calls++
				if root != b.Root || ctx.Err() != nil {
					t.Fatal("bad unmount")
				}
				if name == "busy" {
					return errFile
				}
				return nil
			}, func(path string) bool { return path == b.Root && name != "remount" })
			want := 0
			if name == "success" || name == "busy" || name == "remount" {
				want = 1
			}
			if calls != want || done != (name == "success") || (err != nil) != (name == "replaced") {
				t.Fatalf("calls=%d done=%v err=%v", calls, done, err)
			}
		})
	}
}

func TestShallowScanOnlyWaitsForSameKeyboard(t *testing.T) {
	k := Keyboard{Token: "101", Port: "12", VID: 0x3434, PID: 0x071a, Serial: "EXAMPLE123"}
	r := registryNode{Class: "IOUSBHostDevice", ID: 101, Location: 12, VID: 0x3434, PID: 0x071a, Serial: "example123"}
	if !stillNormal([]registryNode{r}, k) || stillNormal(nil, k) || stillNormal([]registryNode{r, r}, k) {
		t.Fatal("shallow scan must be unique")
	}
	for _, mutate := range []func(*registryNode){
		func(n *registryNode) { n.ID++ }, func(n *registryNode) { n.Location++ },
		func(n *registryNode) { n.PID++ }, func(n *registryNode) { n.VID++ },
		func(n *registryNode) { n.Serial = "" }, func(n *registryNode) { n.Class = "" }} {
		other := r
		mutate(&other)
		if stillNormal([]registryNode{other}, k) {
			t.Fatal("must check full tree on change")
		}
	}
}
