"""Synthetic PnP graphs and ordinary temporary files. Never enumerate a device."""

import ctypes as c
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch

from b1fw import uf2
from desktop.devices import macos, native, windows
from desktop.devices.base import Boot, Keyboard, Scan


def _usb(token, port, vid, pid, children=()):
    return {"IOObjectClass": "IOUSBHostDevice", "IORegistryEntryID": token,
            "idVendor": vid, "idProduct": pid, "locationID": port,
            "IORegistryEntryChildren": children}


class Topology(unittest.TestCase):
    def test_macos_hub_and_repeated_registry_entries(self):
        keyboard = _usb(123, 10, 0x3434, 0x071A)
        disk = {"IORegistryEntryID": 404, "BSD Name": "disk2s1"}
        boot = _usb(234, 11, 0x3434, 0x8888, [{"IORegistryEntryChildren": [disk]}])
        keyboard["USB Serial Number"] = boot["USB Serial Number"] = "abc49301"
        hub = _usb(345, 1, 0x1111, 0x2222, [keyboard, boot])
        volume = {"VolumeName": "NRF52BOOT", "DeviceIdentifier": "disk2s1",
                  "MountPoint": "/Volumes/NRF52BOOT", "BusProtocol": "USB",
                  "FilesystemType": "msdos"}
        mount = Mock()
        mount.parent = Path("/Volumes")
        mount.resolve.return_value = mount
        mount.stat.return_value.st_dev = 44
        mount.is_symlink.return_value = False

        def fake_path(path):
            return mount if path == "/Volumes/NRF52BOOT" else Path(path)

        with patch.object(macos, "Path", side_effect=fake_path), patch.object(
                macos, "_plist", side_effect=[[hub, keyboard, boot], volume]) as commands:
            self.assertEqual(macos.discover(), ([Keyboard("10", 0x3434, 0x71A, "123", "ABC49301")],
                                                [("11", "234:404:44", mount, 0x3434, 0x8888, "ABC49301")]))
            self.assertEqual(commands.call_count, 2)
        with patch.object(macos, "_plist", side_effect=[[boot], {"VolumeName": "NRF52BOOT"}]):
            self.assertEqual(macos.discover(), ([], []))
        volume["DeviceIdentifier"] = "disk1"
        with patch.object(macos, "_plist", side_effect=[[hub], volume]), self.assertRaises(ValueError):
            macos.discover()

    def test_windows_pnp_match_requires_exact_parent(self):
        with patch.object(windows, "_Windows") as factory:
            api = factory.return_value
            api.usb.return_value = {1: (0x3434, 0x071A), 2: (0x3434, 0x0711), 3: (123, 456)}
            api.volumes.return_value = [(9, Path("boot-guid"))]
            api.usb_parent.return_value = 3
            api.serial.return_value = "ABC49301"
            api.identity.side_effect = lambda n: (f"port{n}", f"arrival{n}")
            keyboards, volumes = windows.discover()
            self.assertEqual([k.pid for k in keyboards], [0x071A, 0x0711])
            self.assertEqual(volumes, [("port3", "arrival3:9", Path("boot-guid"), 123, 456, "ABC49301")])
            api.usb_parent.assert_called_once_with(9, api.usb.return_value)
            api.usb_parent.side_effect = ValueError
            with self.assertRaises(ValueError):
                windows.discover()

    def test_windows_ignore_composite_children_and_walk_disk_ancestors(self):
        api = object.__new__(windows._Windows)
        api.get_set, api.close_set = Mock(return_value=5), Mock()
        names = [r"USB\VID_3434&PID_071A\A", r"USB\VID_3434&PID_071A&MI_00\B"]

        def enumerate_device(handle, index, device):
            if index == len(names):
                return False
            c.cast(device, c.POINTER(windows._Device)).contents.instance = index
            return True

        def identifier(index, name, *args):
            name.value = names[index]
            return 0

        def detail(handle, interface, path, size, required, device):
            c.cast(device, c.POINTER(windows._Device)).contents.instance = 2
            return True

        def parent(out, node, flags):
            c.cast(out, c.POINTER(windows.DWORD)).contents.value = node - 1
            return 0

        api.device, api.identifier, api.parent = enumerate_device, identifier, parent
        api.detail, api.number = detail, Mock(return_value=12)
        with patch.object(c, "get_last_error", create=True, return_value=259):
            usb = api.usb()
            self.assertEqual(usb, {0: (0x3434, 0x071A)})
            api.interface = Mock(side_effect=[True, False])
            self.assertEqual(api.usb_parent(12, usb), 0)
            api.interface = Mock(side_effect=[True, True, False])
            with self.assertRaises(ValueError):
                api.usb_parent(12, usb)

    def test_windows_serial_requires_unique_device_capability(self):
        api = object.__new__(windows._Windows)
        api.property = Mock(side_effect=[bytes(4), (16).to_bytes(4, "little")])

        def identifier(instance, output, size, flags):
            output.value = r"USB\VID_3434&PID_071A\a25cdbf297301ffa"
            return 0

        api.identifier = identifier
        self.assertEqual(api.serial(4), "")
        self.assertEqual(api.serial(4), "A25CDBF297301FFA")

    def test_windows_identity_changes_when_reconnected_at_same_port(self):
        api = object.__new__(windows._Windows)
        paths = "PCIROOT(0)#USBROOT(0)#USB(4)\0\0".encode("utf-16-le")
        api.property = Mock(side_effect=[paths, b"1" * 8, paths, b"2" * 8, paths, bytes(8)])
        first, second = api.identity(1), api.identity(1)
        self.assertEqual(first[0], second[0])
        self.assertNotEqual(first[1], second[1])
        with self.assertRaises(ValueError):
            api.identity(1)


class BootFiles(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.boot = Boot("port", "arrival", self.root, "nRF52840-Test", 123, 456, "ABC49301")
        self.backend = native.Native()
        self.backend.scan = Mock(return_value=Scan((), (self.boot,)))
        self.target = self.root / "NEW.UF2"
        self.source = self.root / "CURRENT.UF2"
        payload = struct.pack("<II", 0x20040000, 0x1009) + uf2.USB
        self.image = uf2.encode(payload.ljust(256, b"\0"))

    def test_boot_validation(self):
        with patch.object(native.sys, "platform", "win32"), patch.object(windows, "discover") as api:
            api.return_value = [], [("port", "arrival", self.root, 123, 456, "ABC49301")]
            info = self.root / "INFO_UF2.TXT"
            info.write_bytes(b"Board-ID: nRF52840-Test\r\n")
            self.assertEqual(native.Native().scan(), Scan((), (self.boot,)))
            for bad in (b"Model: nRF52840", b"Board-ID: nRF52833",
                        b"Board-ID: nrf52840\nBoard-ID: nrf52840",
                        b"Board-ID: nrf52840\nModel: nrf52833",
                        b"Board-ID: nrf52840" + b" " * 4100):
                info.write_bytes(bad)
                with self.assertRaises(ValueError):
                    native.Native().scan()
            api.return_value = [], [("a", "b", self.root)] * 2
            with self.assertRaises(ValueError):
                native.Native().scan()

    def test_read_twice_and_revalidate(self):
        self.source.write_bytes(self.image)
        self.assertEqual(self.backend.read(self.boot), self.image)
        with patch.object(native, "_read_file", side_effect=[b"abc", b"abd"]):
            with self.assertRaises(ValueError):
                self.backend.read(self.boot)
        self.backend.scan.side_effect = [Scan((), (self.boot,)), Scan((), ())]
        with self.assertRaises(ValueError):
            self.backend.read(self.boot)

    def test_volume_alias_is_excluded(self):
        if os.name == "nt":
            with patch.object(windows, "volume_root", return_value=self.root):
                self.assertTrue(self.backend.is_boot_volume(self.boot, Path("Z:/alias")))
        else:
            self.assertTrue(self.backend.is_boot_volume(self.boot, self.root.parent))

    def test_exclusive_write_to_fresh_file_only(self):
        with self.assertRaises(ValueError):
            self.backend.write(self.boot, b"invalid")
        self.assertFalse(self.target.exists())
        self.backend.write(self.boot, self.image)
        self.assertEqual(self.target.read_bytes(), self.image)
        with self.assertRaises(FileExistsError):
            self.backend.write(self.boot, self.image)
        self.assertEqual(self.target.read_bytes(), self.image)

    def test_replacement_before_and_after_open(self):
        changed = Boot("port", "new", self.root, self.boot.board_id)
        self.backend.scan.return_value = Scan((), (changed,))
        with self.assertRaises(ValueError):
            self.backend.write(self.boot, self.image)
        self.assertFalse(self.target.exists())
        self.backend.scan.side_effect = lambda: Scan((), (changed if self.target.exists() else self.boot,))
        with self.assertRaises(ValueError):
            self.backend.write(self.boot, self.image)
        self.assertEqual(self.target.read_bytes(), b"")

    @unittest.skipIf(os.name == "nt", "symbolic links require developer mode on Windows")
    def test_no_follow(self):
        self.target.write_bytes(self.image)
        self.source.symlink_to(self.target)
        with self.assertRaises(ValueError):
            self.backend.read(self.boot)
