"""071A application UF2 and read-only bootloader snapshot decoder."""
import hashlib
import struct

STOCK = "f60e1bbca6b1992bbae97f48dcfdddcf7bd6b44aaee483696a72aba1b4d093c1"
USB = bytes.fromhex("120100020000004034341a07")
START, LIMIT, FLASH_END = 0x1000, 0xD4000, 0x100000
FAMILY = 0xADA52840
BLOCK = struct.Struct("<8I256s220xI")
MAGIC = (0x0A324655, 0x9E5D5157, 0x0AB16F30)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(data, *, snapshot=False):
    """CURRENT may include MBR/storage. Require complete, aligned, contiguous blocks."""
    count, remainder = divmod(len(data), BLOCK.size)
    require(0 < count <= FLASH_END // 256 and not remainder, "UF2 size")
    payload = bytearray()
    family = FAMILY
    for i in range(count):
        magic, tag, flags, addr, size, num, total, chip, chunk, end = BLOCK.unpack_from(
            data, i * BLOCK.size)
        require((magic, tag, end) == MAGIC, "magic")
        # Observed only on the 071A bootloader's read-only CURRENT.UF2.
        if (snapshot and i == 0 and addr == START and addr + count * 256 == 0xEA000
                and chip == 0x239A0029):
            family = chip
        require(flags == 0x2000 and chip == family, "target")
        require(total == count and i == num and size == 256, "number/size")
        if i == 0:
            base = addr
            require(base % 256 == 0 and (base <= START if snapshot else base == START),
                    "application start")
        require(addr == base + i * size and addr + size <= (FLASH_END if snapshot else LIMIT),
                "address, gap, overlap or storage")
        if START <= addr < LIMIT:
            payload.extend(chunk)
    if snapshot:
        require(len(payload) == LIMIT - START, "incomplete CURRENT.UF2")
    require(USB in payload, "expected 3434:071A descriptor")
    return bytes(payload)


def encode(payload):
    require(0 < len(payload) <= LIMIT - START and len(payload) % 256 == 0, "payload")
    # Rebuild all headers and zero padding. Never carry raw storage bytes forward.
    return b"".join(BLOCK.pack(*MAGIC[:2], 0x2000, START + i, 256, i // 256,
                               len(payload) // 256, FAMILY, payload[i:i + 256], MAGIC[2])
                    for i in range(0, len(payload), 256))


def application(data, *, backup=False):
    payload = decode(data)
    if backup:
        require(len(payload) == LIMIT - START and data == encode(payload), "backup coverage")
    # Reject an empty/corrupt application even if it still contains an old descriptor.
    stack, reset = struct.unpack_from("<II", payload)
    require(0x20000000 < stack <= 0x20040000 and stack % 4 == 0 and
            reset & 1 and START <= reset < START + len(payload), "vector table")
    pos = 0
    while (pos := payload.find(USB[:-2], pos)) >= 0:
        require(payload.startswith(USB, pos), "conflicting PID")
        pos += len(USB)
    return payload


def verify(data, stock=False):
    digest = hashlib.sha256(data).hexdigest()
    require(not stock or digest == STOCK, "stock SHA-256")
    payload = decode(data)
    return f"{len(data) // 512} blocks [0x1000, {START + len(payload):#x}) sha256={digest}"
