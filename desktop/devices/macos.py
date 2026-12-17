"""Match USB locationID and IORegistryEntryID to the mounted BSD medium."""

from pathlib import Path
import plistlib
import re
import subprocess

from .base import Keyboard, serial_id


def _plist(*args):
    try:
        data = subprocess.check_output(args, stderr=subprocess.DEVNULL, timeout=8)
        return plistlib.loads(data)
    except (subprocess.SubprocessError, plistlib.InvalidFileException, ValueError):
        raise ValueError("Mac에서 USB 장치 정보를 읽지 못했습니다.") from None


def _usb(node):
    return node.get("IOObjectClass") in ("IOUSBHostDevice", "AppleUSBDevice")


def _devices(nodes):
    # ioreg can include a device both below its hub and as a matching root.
    seen = set()
    stack = list(nodes)
    while stack:
        node = stack.pop()
        if _usb(node):
            identity = node.get("IORegistryEntryID")
            if not identity:
                raise ValueError("USB 연결 정보를 확인할 수 없습니다.")
            if identity in seen:
                continue
            seen.add(identity)
            yield node
        stack.extend(node.get("IORegistryEntryChildren", ()))


def _media(node):
    for child in node.get("IORegistryEntryChildren", ()):
        if _usb(child):  # Never assign a child device's disk to its parent hub.
            continue
        name = child.get("BSD Name")
        if name and re.fullmatch(r"disk\d+(s\d+)*", name):
            yield name, child.get("IORegistryEntryID")
        yield from _media(child)


def discover():
    roots = _plist("/usr/sbin/ioreg", "-a", "-r", "-c", "IOUSBHostDevice")
    keyboards, volumes = [], []
    for device in _devices(roots):
        vid, pid = device.get("idVendor"), device.get("idProduct")
        location = device.get("locationID")
        port = str(location) if isinstance(location, int) and location > 0 else ""
        token = str(device["IORegistryEntryID"])
        serial = serial_id(device.get("USB Serial Number"))
        boot = False
        for name, media_id in _media(device):
            disk = _plist("/usr/sbin/diskutil", "info", "-plist", "/dev/" + name)
            if disk.get("VolumeName") != "NRF52BOOT":
                continue
            boot = True
            if not disk.get("MountPoint"):  # The disk can appear before the FAT mount.
                continue
            mount = Path(disk["MountPoint"])
            if (not port or not media_id or disk.get("DeviceIdentifier") != name
                    or disk.get("BusProtocol") != "USB" or disk.get("FilesystemType") != "msdos"
                    or mount.parent != Path("/Volumes") or not mount.is_mount()
                    or mount.is_symlink() or mount.resolve() != mount):
                raise ValueError("NRF52BOOT의 USB 연결과 마운트 위치를 확인할 수 없습니다.")
            volumes.append((port, f"{token}:{media_id}:{mount.stat().st_dev}", mount, vid, pid, serial))
        if vid == 0x3434 and not boot:
            if not port or not isinstance(pid, int):
                raise ValueError("키보드의 USB 연결 위치를 확인할 수 없습니다.")
            keyboards.append(Keyboard(port, vid, pid, token, serial))
    return keyboards, volumes
