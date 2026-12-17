"""Bounded file I/O for a verified, uniquely mounted UF2 bootloader."""

import os
from pathlib import Path
import re
import stat
import sys

from b1fw.uf2 import application
from .base import Boot, Scan

_MAX_DUMP = 2 * 1024 * 1024  # 1 MiB of flash, two UF2 bytes per flash byte.
_CHANGED = "부트로더 연결이 변경되었습니다. 처음부터 다시 확인하세요."


def _read_file(root: Path, name: str, limit: int) -> bytes:
    # No user-supplied names or traversal through links, reparse points or devices.
    path = root / name
    before = path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_dev != root.stat().st_dev
            or getattr(before, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not 0 < before.st_size <= limit):
        raise ValueError("부트로더 파일의 종류 또는 크기를 확인할 수 없습니다.")
    with path.open("rb") as stream:
        if not os.path.samestat(before, os.fstat(stream.fileno())):
            raise ValueError(_CHANGED)
        data = stream.read(limit + 1)
    if len(data) != before.st_size:
        raise ValueError("부트로더 파일을 끝까지 읽을 수 없습니다.")
    return data


def _board(info: bytes) -> str:
    lines = info.decode("ascii", errors="replace").splitlines()
    ids = [line.partition(":")[2].strip() for line in lines if line.startswith("Board-ID:")]
    models = [line for line in lines if line.startswith("Model:")]
    chips = re.findall(r"(?i)(?<![a-z0-9])nrf52\d{3,}", " ".join(ids + models))
    if (len(ids) != 1 or not re.fullmatch(r"[a-zA-Z0-9 ._()-]{1,80}", ids[0])
            or len(models) > 1 or {s.lower() for s in chips} != {"nrf52840"}):
        raise ValueError("부트로더의 nRF52840 보드 정보를 확인할 수 없습니다.")
    return ids[0]


class Native:
    def scan(self) -> Scan:
        if sys.platform == "darwin":
            from .macos import discover
        elif sys.platform == "win32":
            from .windows import discover
        else:
            raise ValueError("USB 연결은 macOS 및 Windows에서 지원합니다.")

        keyboards, volumes = discover()
        if len(volumes) > 1:
            raise ValueError("NRF52BOOT 장치가 여러 개입니다. 하나만 연결하세요.")
        boots = []
        for port, token, root, vid, pid, serial in volumes:
            info = _read_file(root, "INFO_UF2.TXT", 4096)
            boots.append(Boot(port, token, root, _board(info), vid, pid, serial))
        return Scan(tuple(keyboards), tuple(boots))

    def _require_current(self, boot: Boot):
        scan = self.scan()
        if scan.keyboards or scan.boots != (boot,):
            raise ValueError(_CHANGED)

    def is_boot_volume(self, boot: Boot, folder: Path) -> bool:
        if os.name == "nt":
            from .windows import volume_root
            return volume_root(folder) == boot.root
        return folder.stat().st_dev == boot.root.stat().st_dev

    def read(self, boot: Boot) -> bytes:
        self._require_current(boot)
        first = _read_file(boot.root, "CURRENT.UF2", _MAX_DUMP)
        if first != _read_file(boot.root, "CURRENT.UF2", _MAX_DUMP):
            raise ValueError("두 번 읽은 펌웨어가 다릅니다. 백업을 중단했습니다.")
        self._require_current(boot)
        return first

    def write(self, boot: Boot, data: bytes) -> None:
        """Only called with the approved immutable image by the controller."""
        self._require_current(boot)
        application(data)
        # Use the Windows volume GUID, not a reassignable drive letter. On Mac
        # pin the actual mount while opening the exclusive destination.
        directory = None
        try:
            if os.name == "nt":
                target = boot.root / "NEW.UF2"
            else:
                directory = os.open(boot.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
                target = "NEW.UF2"
                self._require_current(boot)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
            fd = os.open(target, flags, 0o600, dir_fd=directory)
            with os.fdopen(fd, "wb", buffering=0) as dest:
                self._require_current(boot)
                if os.fstat(fd).st_dev != boot.root.stat().st_dev:
                    raise ValueError(_CHANGED)
                if dest.write(data) != len(data):
                    raise OSError("펌웨어가 모두 전송되지 않았습니다.")
                os.fsync(fd)
        finally:
            if directory is not None:
                os.close(directory)
