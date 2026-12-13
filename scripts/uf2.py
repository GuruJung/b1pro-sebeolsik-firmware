"""Check every UF2 block and the USB identity before accepting a local build."""
import hashlib
from pathlib import Path
import struct
import sys

STOCK = "f60e1bbca6b1992bbae97f48dcfdddcf7bd6b44aaee483696a72aba1b4d093c1"
USB = bytes.fromhex("120100020000004034341a07")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(data, stock=False):
    digest = hashlib.sha256(data).hexdigest()
    require(not stock or digest == STOCK, "stock SHA-256")
    count, remainder = divmod(len(data), 512)
    require(count and not remainder, "UF2 size")
    payload = bytearray()
    for i in range(count):
        offset = i * 512
        magic, tag, flags, addr, size, num, total, chip = struct.unpack_from("<8I", data, offset)
        end, = struct.unpack_from("<I", data, offset + 508)
        require((magic, tag, end) == (0x0A324655, 0x9E5D5157, 0x0AB16F30), "magic")
        require(flags == 0x2000 and chip == 0xADA52840, "target")
        require(total == count and i == num and size == 256, "number/size")
        require(addr == 0x1000 + len(payload) and addr + size <= 0xD4000,
                "address, gap, overlap or storage")
        payload.extend(data[offset + 32:offset + 32 + size])
    require(USB in payload, "expected 3434:071A descriptor")
    return f"{count} blocks [0x1000, {0x1000 + len(payload):#x}) sha256={digest}"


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
        for file, stock in [(".local/recovery/stock-071a.uf2", True),
                            ("build/b1pro-071a-baseline.uf2", False),
                            ("build/b1pro-071a-sebeolsik390.uf2", False)]:
            print(file, verify(Path(file).read_bytes(), stock))
    else:
        raise SystemExit("expected --selftest or --all")
