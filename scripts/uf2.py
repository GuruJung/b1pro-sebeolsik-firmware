"""Backward-compatible CLI for firmware builds and hardware records."""
from pathlib import Path
from hashlib import sha256
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from b1fw.uf2 import START, STOCK, USB, application, require, verify


# Known descriptors from the original 071A (11th build). Locate them via
# the final link map, then compare the actual bytes delivered by the UF2.
HID = "fac56cf8b195937244171410bda0da44aaaad0efbd9fb4c928b06dff91536b39"
VIA = bytes.fromhex("0660ff0961a1010962150026ff009520750881020963150026ff00952075089102c0")


def check_reports(target, data):
    directory = Path("build") / target
    require(data == (directory / "zmk.uf2").read_bytes(), "UF2/build mismatch")
    payload = application(data)
    mapping = (directory / "zmk.map").read_text().split("Linker script and memory map", 1)[-1]
    expected = {"hog": (0xc5, HID), "usb_hid": (0xc5, HID)}
    if target != "standalone":
        expected["launcher"] = (len(VIA), sha256(VIA).hexdigest())
    else:
        require(VIA not in payload and ".rodata.zmk_hid_via_report_desc" not in mapping,
                "Unexpected Launcher report")
    reports = {}
    for address, length, obj in re.findall(
            r"^ \.rodata\.zmk_hid_(?:via_)?report_desc\s+(0x\w+)\s+(0x\w+)\s+app/libapp\.a\((\w+)\.c\.obj\)",
            mapping, re.M):
        pos, size = int(address, 16) - START, int(length, 16)
        require(obj not in reports and 0 <= pos < pos + size <= len(payload), "HID report address")
        reports[obj] = (size, sha256(payload[pos:pos+size]).hexdigest())
    require(reports == expected, f"Unexpected HID descriptors for {target}")


def selftest():
    block = bytearray(512)
    struct.pack_into("<8I", block, 0, 0x0A324655, 0x9E5D5157, 0x2000,
                     0x1000, 256, 0, 1, 0xADA52840)
    block[32:32+len(USB)] = USB
    struct.pack_into("<I", block, 508, 0x0AB16F30)
    verify(block)
    for pos in (0, 4, 8, 12, 16, 20, 24, 28, 42, 508):
        bad = block.copy()
        bad[pos] ^= 1
        try:
            verify(bad)
        except ValueError:
            continue
        raise AssertionError(pos)
    print("UF2 positive and negative checks passed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif sys.argv[1:] == ["--all"]:
        recovery = Path(".local/recovery/stock-071a.uf2")
        print(recovery, verify(recovery.read_bytes(), True))
        for target in ("baseline", "sebeolsik390", "standalone", "lang-probe"):
            path = Path(f"build/b1pro-071a-{target}.uf2")
            data = path.read_bytes()
            print(path, verify(data))
            check_reports(target, data)
        print("071A USB and BLE reports match. Launcher descriptor absent from standalone.")
    else:
        raise SystemExit("expected --selftest or --all")
