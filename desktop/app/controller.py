"""Single-session, single-use approval. Called serially by the UI worker."""
from datetime import datetime
from enum import Enum, auto
import os
from pathlib import Path
import tempfile
from threading import Event

from b1fw import package
from b1fw.manifest import BACKUP, RELEASE
from desktop.devices.base import Device, Keyboard, serial_id


class Stage(Enum):
    IDLE = auto()
    WAIT_BOOT = auto()
    READY = auto()
    CONFIRM = auto()
    WRITING = auto()
    WAIT_RETURN = auto()
    DONE = auto()
    STOPPED = auto()


CHANGED = "장치가 바뀌었거나 여러 대가 연결되었습니다. 한 대만 연결하고 처음부터 다시 시도하세요."


def save_verified(folder, data, expected, check_cancelled):
    """Publish a verified backup without replacing a previous backup, even in a race."""
    base = "B1Pro-071A-Backup-"
    first = not any(folder.glob(base + "*.b1fw"))
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    final = folder / (base + stamp + ("-First" if first else "") + ".b1fw")
    check_cancelled()
    with tempfile.NamedTemporaryFile(dir=folder, suffix=".b1fw", delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if package.load(temp, BACKUP) != expected:
            raise ValueError("저장 중 백업 내용이 바뀌었습니다. 다시 백업하세요.")
        check_cancelled()
        if os.name == "nt":
            temp.rename(final)  # On Windows rename fails if the destination exists.
        else:
            os.link(temp, final)
        if package.load(final, BACKUP) != expected:
            raise ValueError("백업을 다시 읽은 결과가 다릅니다. 기록을 중단했습니다.")
        return final
    finally:
        temp.unlink(missing_ok=True)


class Controller:
    def __init__(self, device: Device, public_key=None):
        self.device = device
        self.public_key = public_key
        self._cancelled = Event()
        self.reset()

    def cancel(self):
        self._cancelled.set()

    def _check_cancelled(self):
        if self._cancelled.is_set():
            raise ValueError("사용자가 취소했습니다.")

    def reset(self):
        self._cancelled.clear()
        self.stage = Stage.IDLE
        self.action = self.keyboard = self.boot = self.source = None
        self.folder = self.folder_stat = self.backup_path = self.saved = None

    def _expect(self, stage):
        if self.stage != stage:
            raise ValueError("현재 단계에서 실행할 수 없습니다. 처음부터 다시 시도하세요.")

    def detect(self) -> Keyboard:
        scan = self.device.scan()
        if scan.boots:
            raise ValueError("일반 USB 모드에서 시작하세요. 부트로더 연결 상태를 확인하세요.")
        if not scan.keyboards:
            raise ValueError("키보드를 Cable 모드로 바꾸고 USB 데이터 케이블을 연결하세요.")
        if len(scan.keyboards) != 1:
            raise ValueError(CHANGED)
        keyboard = scan.keyboards[0]
        if (keyboard.vid, keyboard.pid) != (0x3434, 0x071A):
            raise ValueError("지원하지 않는 모델입니다. B1 Pro ANSI 3434:071A만 사용할 수 있습니다.")
        if not keyboard.port or not keyboard.token:
            raise ValueError("키보드의 USB 위치를 확인할 수 없습니다.")
        return keyboard

    def start(self, action: str, source: Path | None, folder: Path | None):
        self._expect(Stage.IDLE)
        self.keyboard = self.detect()
        self.action = action
        if action not in ("backup", "install", "restore"):
            raise ValueError("작업을 선택하세요.")
        if action != "backup" and not serial_id(self.keyboard.serial):
            raise ValueError("이 키보드의 고유 USB 일련번호를 확인할 수 없어 기록할 수 없습니다.")
        if action != "backup":
            if source is None:
                raise ValueError("펌웨어 파일을 선택하세요.")
            self.source = package.load(Path(source), RELEASE if action == "install" else BACKUP,
                                       self.public_key)
        if action != "restore":
            if not folder or not Path(folder).is_dir():
                raise ValueError("컴퓨터의 백업 폴더를 선택하세요.")
            self.folder = Path(folder).resolve(strict=True)
            self.folder_stat = self.folder.stat()
        if self.detect() != self.keyboard:
            raise ValueError(CHANGED)
        self.stage = Stage.WAIT_BOOT

    def poll_boot(self):
        self._expect(Stage.WAIT_BOOT)
        scan = self.device.scan()
        if not scan.boots and scan.keyboards in ((), (self.keyboard,)):
            return False
        self.stage = Stage.STOPPED
        if scan.keyboards or len(scan.boots) != 1:
            raise ValueError(CHANGED)
        boot = scan.boots[0]
        if not boot.token or not boot.board_id or boot.port != self.keyboard.port:
            raise ValueError(CHANGED)
        # USB location alone cannot detect a different board plugged into the same socket.
        if (not boot.vid or not boot.pid or
                (self.action != "backup" and not serial_id(boot.serial)) or
                (boot.serial and self.keyboard.serial and
                 serial_id(boot.serial) != serial_id(self.keyboard.serial))):
            raise ValueError("두 모드에서 같은 키보드인지 확인할 수 없어 작업을 중단했습니다.")
        if self.action == "restore" and self.source.info["backup"]["board_id"] != boot.board_id:
            raise ValueError("백업 당시 부트로더의 보드 정보와 다릅니다.")
        self.boot = boot
        self.stage = Stage.READY
        return True

    def _same_boot(self):
        scan = self.device.scan()
        if scan.keyboards or scan.boots != (self.boot,):
            raise ValueError(CHANGED)

    def prepare(self):
        self._expect(Stage.READY)
        self.stage = Stage.STOPPED
        self._same_boot()
        if self.action != "restore":
            self._check_cancelled()
            raw = self.device.read(self.boot)
            self._check_cancelled()
            try:
                data = package.snapshot(raw, self.boot.board_id)
            except ValueError:
                raise ValueError("CURRENT.UF2에서 완전한 071A 코드 영역을 확인할 수 없습니다.") from None
            self._same_boot()
            if (not os.path.samestat(self.folder_stat, self.folder.stat()) or
                    self.device.is_boot_volume(self.boot, self.folder)):
                raise ValueError("저장 폴더가 바뀌었거나 키보드에 있습니다. 컴퓨터의 폴더를 선택하세요.")
            self.saved = package.validate(data, BACKUP)
            self._check_cancelled()
            self.backup_path = save_verified(self.folder, data, self.saved, self._check_cancelled)
        self.stage = Stage.DONE if self.action == "backup" else Stage.CONFIRM

    def summary(self):
        lines = ["Keychron B1 Pro ANSI  ·  3434:071A", "현재 펌웨어 버전은 확인할 수 없습니다."]
        if self.source:
            info = self.source.info
            install = self.action == "install"
            origin = info["build" if install else "backup"]
            name = "세벌식 390" if install else "개인 백업"
            version = info["firmware"]["version"] or "버전 미확인"
            lines += [f"{name}  ·  {version}  ·  {origin['created_at']}",
                      "기기 사양과 파일 무결성 검사를 통과했습니다."]
            if install:
                lines.append("배포자 서명 확인  ·  빌드 " + origin["source_commit"][:10])
            else:
                lines.append("서명 없는 개인 백업은 출처를 확인할 수 없습니다. 직접 만든 파일만 복원하세요.")
        if self.backup_path:
            lines.append("백업 저장 및 무결성 확인  ·  " + self.saved.info["backup"]["created_at"])
        return "\n".join(lines)

    def write(self, *, approved=False):
        self._expect(Stage.CONFIRM)
        self.stage = Stage.STOPPED
        self._check_cancelled()
        if approved is not True:
            raise ValueError("기록 승인이 필요합니다.")
        if self.action == "install" and package.load(self.backup_path, BACKUP) != self.saved:
            raise ValueError("백업 파일이 변경되었습니다. 다시 백업하세요.")
        self._same_boot()
        self.stage = Stage.WRITING
        try:
            self.device.write(self.boot, self.source.image)
        except Exception:
            self.stage = Stage.STOPPED
            raise
        self.stage = Stage.WAIT_RETURN

    def poll_return(self):
        self._expect(Stage.WAIT_RETURN)
        scan = self.device.scan()
        if not scan.keyboards and scan.boots in ((), (self.boot,)):
            return False
        self.stage = Stage.STOPPED
        if scan.boots or len(scan.keyboards) != 1:
            raise ValueError(CHANGED)
        observed = scan.keyboards[0]
        if (observed.port != self.keyboard.port or not observed.token or
                serial_id(observed.serial) != serial_id(self.keyboard.serial) or
                (observed.vid, observed.pid) != (0x3434, 0x071A)):
            raise ValueError(CHANGED)
        self.stage = Stage.DONE
        return True
