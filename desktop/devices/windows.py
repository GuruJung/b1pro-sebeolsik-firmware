"""Windows 10/11 x64. Join the volume and disk by storage device number.

The disk's PnP ancestors, not a drive letter, identify its USB device.
Only the physical device has the location path used in both USB modes.
"""

from contextlib import contextmanager
import ctypes as c
from ctypes.wintypes import BOOL, DWORD, HANDLE, LPCWSTR, LPWSTR
from pathlib import Path
import re
from uuid import UUID

from .base import Keyboard, serial_id

_GUID = c.c_ubyte * 16
_DISK = _GUID.from_buffer_copy(UUID("53f56307-b6bf-11d0-94f2-00a0c91efb8b").bytes_le)
_INVALID_HANDLE = c.c_void_p(-1).value
_PRESENT, _ALL_CLASSES, _INTERFACE = 2, 4, 16
_NO_MORE_ITEMS = 259
_IO_ERROR = "Windows에서 USB 장치 경로를 확인하지 못했습니다."
_P = c.c_void_p


class _Device(c.Structure):
    # SP_DEVINFO_DATA and SP_DEVICE_INTERFACE_DATA have identical layouts.
    _fields_ = [("size", DWORD), ("guid", _GUID), ("instance", DWORD), ("reserved", _P)]


class _Key(c.Structure):
    _fields_ = [("guid", _GUID), ("pid", DWORD)]


_LOCATION = _Key(_GUID.from_buffer_copy(UUID("a45c254e-df1c-4efd-8020-67d146a850e0").bytes_le), 37)
_CAPABILITIES = _Key(_LOCATION.guid, 17)
_ARRIVAL = _Key(_GUID.from_buffer_copy(UUID("83da6326-97a6-4088-9453-a1923f573b29").bytes_le), 102)


def _function(dll, name, result, *args):
    fn = getattr(dll, name)
    fn.restype = result
    fn.argtypes = args
    return fn


class _Windows:
    def __init__(self):
        setup = c.WinDLL("setupapi", use_last_error=True)
        cfg = c.WinDLL("cfgmgr32", use_last_error=True)
        kernel = c.WinDLL("kernel32", use_last_error=True)
        self.get_set = _function(setup, "SetupDiGetClassDevsW", HANDLE, _P, LPCWSTR, HANDLE, DWORD)
        self.close_set = _function(setup, "SetupDiDestroyDeviceInfoList", BOOL, HANDLE)
        self.device = _function(setup, "SetupDiEnumDeviceInfo", BOOL, HANDLE, DWORD, _P)
        self.interface = _function(setup, "SetupDiEnumDeviceInterfaces", BOOL, HANDLE, _P, _P, DWORD, _P)
        self.detail = _function(setup, "SetupDiGetDeviceInterfaceDetailW", BOOL,
                                HANDLE, _P, _P, DWORD, _P, _P)
        self.prop = _function(cfg, "CM_Get_DevNode_PropertyW", DWORD, DWORD, _P, _P, _P, _P, DWORD)
        self.parent = _function(cfg, "CM_Get_Parent", DWORD, _P, DWORD, DWORD)
        self.identifier = _function(cfg, "CM_Get_Device_IDW", DWORD, DWORD, LPWSTR, DWORD, DWORD)
        self.drives = _function(kernel, "GetLogicalDrives", DWORD)
        self.drive_type = _function(kernel, "GetDriveTypeW", DWORD, LPCWSTR)
        self.info = _function(kernel, "GetVolumeInformationW", BOOL, LPCWSTR, LPWSTR, DWORD,
                              _P, _P, _P, LPWSTR, DWORD)
        self.mount = _function(kernel, "GetVolumeNameForVolumeMountPointW", BOOL,
                               LPCWSTR, LPWSTR, DWORD)
        self.open = _function(kernel, "CreateFileW", HANDLE, LPCWSTR, DWORD, DWORD,
                              _P, DWORD, DWORD, HANDLE)
        self.ioctl = _function(kernel, "DeviceIoControl", BOOL, HANDLE, DWORD,
                               _P, DWORD, _P, DWORD, _P, _P)
        self.close = _function(kernel, "CloseHandle", BOOL, HANDLE)

    @contextmanager
    def devices(self, disks=False):
        if disks:
            handle = self.get_set(c.byref(_DISK), None, None, _PRESENT | _INTERFACE)
        else:
            handle = self.get_set(None, "USB", None, _PRESENT | _ALL_CLASSES)
        if handle == _INVALID_HANDLE:
            raise OSError(_IO_ERROR)
        try:
            yield handle
        finally:
            self.close_set(handle)

    def property(self, instance, key, expected):
        value = c.create_string_buffer(8192)
        kind, size = DWORD(), DWORD(c.sizeof(value))
        if (self.prop(instance, c.byref(key), c.byref(kind), value, c.byref(size), 0)
                or kind.value != expected or not size.value):
            raise ValueError(_IO_ERROR)
        return value.raw[:size.value]

    def usb(self):
        result = {}
        with self.devices() as handle:
            index = 0
            device = _Device(c.sizeof(_Device))
            while self.device(handle, index, c.byref(device)):
                index += 1
                instance = device.instance
                name = c.create_unicode_buffer(256)
                if self.identifier(instance, name, len(name), 0):
                    raise ValueError(_IO_ERROR)
                # Exclude composite MI_nn children and HID collections.
                match = re.match(r"USB\\VID_([0-9A-F]{4})&PID_([0-9A-F]{4})\\", name.value.upper())
                if match:
                    result[instance] = tuple(int(part, 16) for part in match.groups())
            if c.get_last_error() != _NO_MORE_ITEMS:
                raise OSError(_IO_ERROR)
        return result

    def identity(self, instance):
        # DEVPKEY_Device_LocationPaths (STRING_LIST) and LastArrivalDate (FILETIME).
        locations = self.property(instance, _LOCATION, 0x2012).decode("utf-16-le").split("\0")
        path = next((p for p in locations if "#USB(" in p.upper()), "")
        arrival = self.property(instance, _ARRIVAL, 0x10)
        if not path or len(arrival) != 8 or not any(arrival):
            raise ValueError(_IO_ERROR)
        return path.upper(), f"{instance}:{arrival.hex()}"

    def serial(self, instance):
        # CM_DEVCAP_UNIQUEID distinguishes a hardware ID from a port-generated suffix.
        caps = self.property(instance, _CAPABILITIES, 0x07)
        if not int.from_bytes(caps, "little") & 0x10:
            return ""
        name = c.create_unicode_buffer(256)
        if self.identifier(instance, name, len(name), 0):
            raise ValueError(_IO_ERROR)
        return serial_id(name.value.rpartition("\\")[2])

    def number(self, path):
        # Zero desired access suffices for IOCTL_STORAGE_GET_DEVICE_NUMBER.
        handle = self.open(path, 0, 3, None, 3, 0, None)
        if handle == _INVALID_HANDLE:
            return None
        try:
            number, used = (DWORD * 3)(), DWORD()
            if self.ioctl(handle, 0x002D1080, None, 0, number, c.sizeof(number),
                          c.byref(used), None) and used.value == c.sizeof(number):
                if number[0] == 7 and number[1] != 0xFFFFFFFF:  # FILE_DEVICE_DISK
                    return number[1]
        finally:
            self.close(handle)
        return None

    def volumes(self):
        mask = self.drives()
        if not mask:
            raise OSError(_IO_ERROR)
        for i in range(26):
            root = chr(65 + i) + ":\\"
            if not (mask & (1 << i)) or self.drive_type(root) != 2:  # DRIVE_REMOVABLE
                continue
            volume, label, fs = (c.create_unicode_buffer(256) for _ in range(3))
            if not self.mount(root, volume, len(volume)):
                continue
            if not self.info(volume.value, label, len(label), None, None, None, fs, len(fs)):
                continue
            if label.value != "NRF52BOOT":
                continue
            number = self.number(volume.value.rstrip("\\"))
            if number is None or fs.value not in {"FAT", "FAT32"}:
                raise ValueError(_IO_ERROR)
            yield number, Path(volume.value)

    def usb_parent(self, number, usb):
        matches = []
        with self.devices(disks=True) as handle:
            index = 0
            interface = _Device(c.sizeof(_Device))
            while self.interface(handle, None, c.byref(_DISK), index, c.byref(interface)):
                index += 1
                detail = c.create_string_buffer(65536)
                # SP_DEVICE_INTERFACE_DETAIL_DATA_W is 8 bytes on x64, path at offset 4.
                DWORD.from_buffer(detail).value = 8
                device = _Device(c.sizeof(_Device))
                if not self.detail(handle, c.byref(interface), detail, len(detail),
                                   None, c.byref(device)):
                    raise OSError(_IO_ERROR)
                if self.number(c.wstring_at(c.addressof(detail) + 4)) != number:
                    continue
                node = device.instance
                while node not in usb:
                    parent = DWORD()
                    if self.parent(c.byref(parent), node, 0):
                        raise ValueError(_IO_ERROR)
                    node = parent.value
                matches.append(node)
            if c.get_last_error() != _NO_MORE_ITEMS:
                raise OSError(_IO_ERROR)
        if len(matches) != 1:
            raise ValueError(_IO_ERROR)
        return matches[0]


def volume_root(folder: Path) -> Path:
    """Resolve any DOS drive or mounted folder to a stable volume GUID."""
    kernel = c.WinDLL("kernel32", use_last_error=True)
    path_name = _function(kernel, "GetVolumePathNameW", BOOL, LPCWSTR, LPWSTR, DWORD)
    volume_name = _function(kernel, "GetVolumeNameForVolumeMountPointW", BOOL,
                            LPCWSTR, LPWSTR, DWORD)
    mount, volume = c.create_unicode_buffer(32768), c.create_unicode_buffer(256)
    if (not path_name(str(folder), mount, len(mount))
            or not volume_name(mount.value, volume, len(volume))):
        raise ValueError("백업 폴더의 드라이브를 확인할 수 없습니다. 로컬 폴더를 선택하세요.")
    return Path(volume.value)


def discover():
    api = _Windows()
    usb = api.usb()
    keyboards, volumes = [], []
    boot_devices = set()
    for number, root in api.volumes():
        instance = api.usb_parent(number, usb)
        boot_devices.add(instance)
        port, token = api.identity(instance)
        volumes.append((port, f"{token}:{number}", root, *usb[instance], api.serial(instance)))
    for instance, (vid, pid) in usb.items():
        if vid == 0x3434 and instance not in boot_devices:
            port, token = api.identity(instance)
            keyboards.append(Keyboard(port, vid, pid, token, api.serial(instance)))
    return keyboards, volumes
