"""Backward-compatible CLI for firmware builds and hardware records."""
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from b1fw.uf2 import STOCK, USB, require, verify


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
