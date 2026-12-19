"""Bounded, canonical, uncompressed .b1fw v1 ZIP packages. No extraction to disk."""
from dataclasses import dataclass
from io import BytesIO
import json
from pathlib import Path
import struct
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_STORED

from . import manifest, signature, uf2
from .manifest import BACKUP, DEVELOPMENT, RELEASE

IMAGE_MAX = (uf2.LIMIT - uf2.START) * 2
MAX_SIZE = IMAGE_MAX + 16384
MANIFEST = "manifest.json"
IMAGE = "firmware.uf2"
SIGNATURE = "manifest.sig"


@dataclass(frozen=True)
class Package:
    image: bytes
    info: dict


def archive(raw, image, sig=None):
    stream = BytesIO()
    with ZipFile(stream, "w") as out:
        for name, value in ((MANIFEST, raw), (IMAGE, image), (SIGNATURE, sig)):
            if value is not None:
                entry = ZipInfo(name)
                entry.create_system = 3  # Same bytes on Windows and macOS.
                entry.external_attr = 0o600 << 16
                out.writestr(entry, value)
    return stream.getvalue()


def create(image, kind, metadata, signer=None, *, variant=None):
    raw = manifest.encode(manifest.describe(image, kind, metadata, variant=variant))
    uf2.require((signer is not None) == (kind == RELEASE), "signing mode")
    return archive(raw, image, signer.sign(raw) if signer else None)


def snapshot(data, board):
    image = uf2.encode(uf2.decode(data, snapshot=True))
    return create(image, BACKUP, {"created_at": manifest.timestamp(), "board_id": board})


def _read(data, kind):
    limits = {MANIFEST: 8192, IMAGE: IMAGE_MAX}
    if kind == RELEASE:
        limits[SIGNATURE] = 64
    # Bound entry count and directory size before zipfile builds its index.
    uf2.require(22 <= len(data) <= MAX_SIZE and data[-22:-18] == b"PK\x05\x06", "size")
    count, size = struct.unpack_from("<HI", data, len(data) - 12)
    uf2.require(count == len(limits) and size <= 512, "directory")
    with ZipFile(BytesIO(data)) as src:
        uf2.require(src.namelist() == list(limits), "members")
        for entry in src.infolist():
            uf2.require(entry.compress_type == ZIP_STORED and entry.flag_bits == 0 and
                        0 < entry.file_size == entry.compress_size <= limits[entry.filename],
                        "entry")
        raw = src.read(MANIFEST)
        image = src.read(IMAGE)
        sig = src.read(SIGNATURE) if kind == RELEASE else None
    uf2.require(data == archive(raw, image, sig), "unexpected ZIP structure")
    info = json.loads(raw.decode("utf-8"))
    expected = manifest.describe(image, kind, info["backup" if kind == BACKUP else "build"],
                                 variant=info["firmware"]["variant"])
    # Exact encoding also rejects duplicate keys, booleans in numeric fields and extra fields.
    uf2.require(raw == manifest.encode(expected), "manifest")
    return Package(image, expected), raw, sig


def validate(data, kind, public_key=None):
    try:
        package, raw, sig = _read(data, kind)
    except (BadZipFile, LookupError, ValueError, TypeError, RecursionError, RuntimeError,
            struct.error, OverflowError, EOFError, OSError):
        raise ValueError("파일 종류, 기기 사양 또는 무결성이 맞지 않습니다. 원본 .b1fw를 확인하세요.") from None
    if kind == RELEASE:
        signature.check(public_key, raw, sig)
    return package


def standalone_release(data, commit, image):
    """Apply the current publication policy without narrowing the v1 reader."""
    candidate = validate(data, RELEASE, signature.embedded_key())
    info = candidate.info
    uf2.require(info["firmware"]["variant"] == manifest.STANDALONE
                and info["firmware"]["version"] == manifest.STANDALONE_VERSION
                and info["build"]["source_commit"] == commit
                and candidate.image == image, "배포판 버전, 빌드 또는 펌웨어 불일치")
    return candidate


def load(path: Path, kind, public_key=None):
    if path.suffix.lower() != ".b1fw" or not path.is_file():
        raise ValueError("컴퓨터에 저장된 .b1fw 파일을 선택하세요.")
    with path.open("rb") as f:
        return validate(f.read(MAX_SIZE + 1), kind, public_key)
