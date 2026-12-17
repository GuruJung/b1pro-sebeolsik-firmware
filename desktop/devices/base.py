"""Immutable USB observations. Tokens identify attachment sessions, not users."""
from dataclasses import dataclass, field
import re
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class Keyboard:
    port: str
    vid: int
    pid: int
    token: str
    serial: str = field(default="", repr=False)


@dataclass(frozen=True)
class Boot:
    port: str
    token: str
    root: Path
    board_id: str
    vid: int = 0
    pid: int = 0
    serial: str = field(default="", repr=False)


def serial_id(value):
    """Only compare non-placeholder serials in memory. Never persist identifiers."""
    if not isinstance(value, str):
        return ""
    value = value.strip().upper()
    if (not re.fullmatch("[0-9A-Z-]{8,64}", value) or len(set(value)) < 3 or
            value in {"0123456789", "1234567890", "0123456789ABCDEF", "123456789ABCDEF",
                      "123456789ABC", "000000000001", "DEADBEEF", "12345678"}):
        return ""
    return value


@dataclass(frozen=True)
class Scan:
    keyboards: tuple[Keyboard, ...]
    boots: tuple[Boot, ...]


class Device(Protocol):
    def scan(self) -> Scan: ...
    def is_boot_volume(self, boot: Boot, folder: Path) -> bool: ...
    def read(self, boot: Boot) -> bytes: ...
    def write(self, boot: Boot, data: bytes) -> None: ...
