"""Build and replay the v1 manifest from the actual image, not its file name."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from . import uf2

DEVICE = json.loads((Path(__file__).with_name("profiles") / "b1pro-071a.json").read_bytes())
RELEASE = "release"
BACKUP = "backup"
DEVELOPMENT = "development"
CLASSIC = "sebeolsik390"
STANDALONE = "sebeolsik390-standalone"
STANDALONE_VERSION = "1.0.0"
TESTED_UF2_SHA256 = "50b2535457606dba28b58e2279fbe266ce51492121afd8f8b4d8c4b018244ec1"
SNAPSHOT = "snapshot"


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def describe(image, kind, metadata, *, variant=None):
    backup = kind == BACKUP
    uf2.require(kind in (BACKUP, RELEASE, DEVELOPMENT), "kind")
    if variant is None:
        variant = SNAPSHOT if backup else CLASSIC
    uf2.require(variant == SNAPSHOT if backup else variant in (CLASSIC, STANDALONE), "variant")
    payload = uf2.application(image, backup=backup)
    created = metadata["created_at"]
    datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ")
    if backup:
        board = metadata["board_id"]
        uf2.require(re.fullmatch(r"[ -~]{1,128}", board) and board.strip(), "board")
        origin = {"board_id": board, "created_at": created, "source": "CURRENT.UF2"}
        version = None
    else:
        commit = metadata["source_commit"]
        uf2.require(re.fullmatch("[a-f0-9]{40}", commit), "source")
        origin = {"source_commit": commit, "created_at": created}
        # USB bcdDevice alone does not establish a ZMK release version.
        version = metadata["version"]
        uf2.require(version is None or re.fullmatch(r"[A-Za-z0-9.+_-]{1,48}", version), "version")
        origin["version"] = version
    return {
        "schema_version": 1,
        "package_type": kind,
        "device": DEVICE.copy(),
        "firmware": {
            "name": "B1 Pro Backup" if backup else "B1 Pro Sebeolsik 390",
            "version": version, "variant": variant,
            "format": "UF2", "family_id": f"0x{uf2.FAMILY:08X}",
        },
        "memory": {
            "start_address": f"0x{uf2.START:08X}",
            "end_address_exclusive": f"0x{uf2.START + len(payload):08X}",
            "payload_size": 256, "block_count": len(image) // 512,
        },
        "integrity": {
            "algorithm": "SHA-256", "file_size": len(image),
            "sha256": hashlib.sha256(image).hexdigest(),
        },
        "backup" if backup else "build": origin,
    }
