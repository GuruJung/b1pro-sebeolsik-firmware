"""Single-operation firmware wizard. Controller calls run in order outside the UI thread."""
from functools import partial
from pathlib import Path
import time

from PySide6.QtCore import QThread, QTimer, QUrl, Qt, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QFrame, QHBoxLayout, QMainWindow,
    QMessageBox, QProgressBar, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from .widgets import Action, KeyboardView, button, label, style

NAME = "B1 Pro 펌웨어 관리자"
ACTIONS = {
    "backup": ("기존 펌웨어 백업", "현재 펌웨어를 컴퓨터에 저장합니다."),
    "install": ("세벌식 펌웨어 설치", "세벌식 390을 설치하기 전에 현재 펌웨어를 자동으로 백업합니다."),
    "restore": ("백업한 펌웨어 복원", "직접 저장한 백업 파일로 펌웨어를 되돌립니다."),
}
IPAD = (
    "iPad에서 하드웨어 키보드의 한국어를 두벌식으로, 영어를 U.S.로 설정하세요. "
    "영어 상태에서 Caps Lock을 눌러 메모에 kf를 입력하면 ‘가’가 나옵니다.\n\n"
    "Caps Lock 또는 Shift+Space   한영 전환\n"
    "Fn+H   세벌식과 기본 입력 전환\n"
    "Fn+Caps Lock   내부 한영 상태 교정\n"
    "Fn+Esc   영어 동기화 (기본 설정)"
)
RECOVERY = (
    "기록이 끝나기 전에는 USB 케이블을 분리하지 마세요. "
    "드라이브가 자동으로 사라진 후 일반 키보드로 돌아왔는지 확인하세요. "
    "다시 인식되면 ‘백업한 펌웨어 복원’에서 이전 백업을 선택할 수 있습니다. "
    "인식되지 않으면 강제로 복사하거나 초기화하지 말고 Keychron의 3434:071A 전용 복구 안내를 확인하세요."
)
HELP = {
    "사용 방법": (
        "키보드를 USB 데이터 케이블로 연결하고 Cable 모드로 바꾸세요. "
        "세벌식 설치에는 서명된 .b1fw 파일과 컴퓨터의 백업 폴더가 필요합니다. "
        "안내가 나오면 Win과 Cable을 선택한 뒤 Fn과 빼기 키를 3초간 누르세요.\n\n"
        "백업에는 키맵, 페어링, 개인 설정이 포함되지 않습니다. "
        "첫 백업 파일은 별도로 보관하세요.\n\n" + IPAD
    ),
    "문제 해결": (
        "연결이 안 되면 충전 전용 케이블이나 허브 대신 데이터 케이블로 컴퓨터에 직접 연결하세요. "
        "다른 키보드와 NRF52BOOT 드라이브는 분리하고 B1 Pro ANSI 3434:071A 한 대만 남겨 주세요.\n\n"
        "백업만 마쳤거나 기록 전에 취소한 경우 드라이브 사용이 끝나면 안전하게 꺼낸 뒤 키보드를 다시 연결하세요.\n\n"
        + RECOVERY
    ),
    "프로그램 정보": (
        "B1 Pro ANSI n-version (3434:071A) 전용 비공식 도구입니다. "
        "모든 작업은 이 컴퓨터에서 수행되며 백업이나 입력 정보를 외부로 보내지 않습니다.\n\n"
        "기기와 운영체제별 실제 설치 및 복원은 별도 검증이 필요합니다."
    ),
}


class Task(QThread):
    """An operation always finishes before cancel, reset or a subsequent operation."""

    def __init__(self, parent, operation):
        super().__init__(parent)
        self.operation = operation
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.operation()
        except ValueError as error:
            # Controller validation messages are sanitized. Never surface host paths.
            self.error = str(error) or "파일 또는 기기 정보를 확인할 수 없습니다."
        except OSError:
            self.error = "파일이나 장치에 접근할 수 없습니다. 연결, 저장 권한과 남은 공간을 확인하세요."
        except Exception:
            self.error = "처리를 마치지 못했습니다. 문제 해결 안내를 확인하세요."


class MainWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.job = None
        self.closing = False
        self.cancelling = False
        self.stage = "home"
        self.action = None
        self.source = None
        self.timer = QTimer(self, singleShot=True)
        self.timer.timeout.connect(self._poll)
        self.setWindowTitle(NAME)
        self.resize(740, 604)
        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.setCentralWidget(self.scroll)
        content = QWidget(objectName="content")
        self.scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 22, 32, 16)
        layout.setSpacing(18)
        heading = QHBoxLayout()
        heading.addWidget(label(NAME, "title"), 1)
        version = QApplication.applicationVersion()
        if version:
            heading.addWidget(label("v" + version, "hint"))
        layout.addLayout(heading)
        self.pages = QStackedWidget()
        self.pages.addWidget(self._home_page())
        self.pages.addWidget(self._task_page())
        layout.addWidget(self.pages, 1)
        links = QHBoxLayout()
        for title, message in HELP.items():
            links.addWidget(button(title, partial(self._help, title, message), "link"))
        links.addStretch()
        layout.addLayout(links)
        self._theme()
        QApplication.styleHints().colorSchemeChanged.connect(self._theme)

    def _theme(self):
        self.setStyleSheet(style(self.palette().window().color().lightness() < 128))

    def _help(self, title, message):
        dialog = QMessageBox(self)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setWindowTitle(NAME)
        dialog.setText(title)
        dialog.setInformativeText(message)
        dialog.exec()

    def _home_page(self):
        home = QWidget()
        layout = QVBoxLayout(home)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        banner = QFrame(objectName="banner")
        row = QHBoxLayout(banner)
        row.setContentsMargins(22, 12, 18, 12)
        identity = QVBoxLayout()
        identity.setSpacing(7)
        self.status = label("연결 확인 중…", "status")
        self.device = label("B1 Pro ANSI", "device")
        self.details = label("USB 데이터 케이블로 연결하고 Cable 모드를 선택하세요.")
        for field in (self.status, self.device, self.details):
            identity.addWidget(field)
        row.addLayout(identity, 1)
        row.addWidget(KeyboardView())
        layout.addWidget(banner)
        layout.addSpacing(4)
        self.actions = {}
        for kind, (title, detail) in ACTIONS.items():
            item = Action(title, detail, kind, partial(self._choose, kind))
            item.setEnabled(False)
            layout.addWidget(item)
            self.actions[kind] = item
        layout.addStretch()
        return home

    def _task_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.step = label("", "hint")
        self.progress = QProgressBar(textVisible=False)
        self.progress.setFixedHeight(6)
        layout.addWidget(self.step)
        layout.addWidget(self.progress)
        box = QFrame(objectName="box")
        body = QVBoxLayout(box)
        body.setSpacing(14)
        body.setContentsMargins(22, 22, 22, 22)
        self.title = label("", "subhead")
        self.guide = KeyboardView(guide=True)
        self.explanation = label()
        self.path = label("", "hint")
        self.path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.consent = QCheckBox()
        for field in (self.title, self.guide, self.explanation, self.path, self.consent):
            body.addWidget(field)
        layout.addWidget(box)
        buttons = QHBoxLayout()
        self.folder = button("저장 폴더 열기", self._open_folder)
        self.copy = button("진단 정보 복사", self._copy_diagnostic)
        self.cancel = button("취소", self._cancel)
        self.confirm = button("설치 시작", self._approve, "primary")
        self.consent.toggled.connect(self.confirm.setEnabled)
        buttons.addWidget(self.folder)
        buttons.addWidget(self.copy)
        buttons.addStretch()
        buttons.addWidget(self.cancel)
        buttons.addWidget(self.confirm)
        layout.addLayout(buttons)
        layout.addStretch()
        return page

    def showEvent(self, event):
        super().showEvent(event)
        if not self.job and self.stage == "home":
            self.timer.start(0)

    def closeEvent(self, event):
        if self.stage in ("writing", "return"):
            event.ignore()
        elif self.job:
            self.closing = True
            self._cancel()
            event.ignore()
        else:
            self.timer.stop()
            event.accept()

    def _run(self, operation, callback):
        assert self.job is None
        self.timer.stop()
        self.job = Task(self, operation)
        self.job.finished.connect(self._finished)
        self.callback = callback
        self.job.start()

    @Slot()
    def _finished(self):
        job = self.job
        self.job = None
        job.deleteLater()
        if self.cancelling and self.controller.backup_path:
            self.closing = self.cancelling = False
            self._display("done", 100, "백업은 이미 저장되었습니다",
                          "기록하지 않고 중단했습니다. 아래 위치의 백업을 확인하세요.")
        elif self.closing:
            self.close()
        elif self.cancelling:
            self._home()
        elif self.stage == "home":
            self._connection(job.error)
        elif job.error is not None:
            self._failed(job.error)
        else:
            self.callback(job.result)

    def _connection(self, error):
        ready = error is None
        self.status.setText("●  USB 연결됨" if ready else "○  연결 확인 필요")
        self.device.setText("Keychron B1 Pro ANSI" if ready else "B1 Pro ANSI · 071A 전용")
        self.details.setText("USB Cable   ·   3434:071A\n현재 버전   확인할 수 없음" if ready else error)
        for item in self.actions.values():
            item.setEnabled(ready)
        self.timer.start(1300)

    def _poll(self):
        if self.job:
            return
        if self.stage == "home":
            self._run(self.controller.detect, None)
        elif self.stage in ("boot", "return"):
            if time.monotonic() >= self.deadline:
                message = ("부트로더를 찾지 못했습니다. Win·Cable 상태와 키 조합을 확인하세요."
                           if self.stage == "boot" else "키보드의 USB 재연결을 확인할 수 없습니다.")
                self._failed(message)
                return
            if self.stage == "boot":
                self._run(self.controller.poll_boot, self._boot_detected)
            else:
                self._run(self.controller.poll_return, self._returned)

    def _choose(self, action):
        if self.stage != "home":
            return
        self.timer.stop()
        self.action = action
        self.stage = "choosing"
        if self.job:
            # A home scan was in flight when the user clicked.
            self.callback = self._select_files
        else:
            self._select_files()

    def _select_files(self, _=None):
        source = folder = None
        if self.action != "backup":
            title = "세벌식 설치 파일 선택" if self.action == "install" else "직접 만든 백업 파일 선택"
            path, _ = QFileDialog.getOpenFileName(self, title, "", "B1 Pro 펌웨어 (*.b1fw)")
            if not path:
                self._home()
                return
            source = Path(path)
        if self.action != "restore":
            path = QFileDialog.getExistingDirectory(self, "컴퓨터에서 기존 펌웨어 백업 위치 선택")
            if not path:
                self._home()
                return
            folder = Path(path)
        self.source = source
        self._display("checking", 10, "기기와 파일을 확인하고 있습니다", "USB 연결을 유지하세요.")
        self._run(partial(self.controller.start, self.action, source, folder), self._wait_for_boot)

    def _display(self, stage, percent, title, text):
        self.stage = stage
        self.pages.setCurrentIndex(1)
        self.step.setText(ACTIONS[self.action][0])
        self.progress.setVisible(stage != "error")
        self.progress.setValue(percent)
        self.title.setText(title)
        self.explanation.setText(text)
        self.guide.setVisible(stage == "boot")
        self.consent.setChecked(False)
        self.consent.setVisible(stage == "approve")
        self.confirm.setVisible(stage == "approve")
        self.confirm.setEnabled(False)
        self.cancel.setVisible(stage not in ("writing", "return"))
        self.cancel.setText("처음으로" if stage in ("done", "error") else "취소")
        self.cancel.setEnabled(True)
        self.copy.setVisible(stage == "error")
        self.copy.setText("진단 정보 복사")
        backup = self.controller.backup_path
        self.folder.setVisible(bool(backup) and stage in ("approve", "done", "error"))
        details = []
        if self.source and stage == "approve":
            details.append(f"선택한 파일   {self.source.name!s}")
        if backup:
            details.append(f"저장된 백업   {backup}")
        self.path.setText("\n".join(details))
        self.path.setVisible(bool(details))
        self.scroll.verticalScrollBar().setValue(0)
        if stage == "approve":
            self.consent.setFocus()
        elif self.cancel.isVisible():
            self.cancel.setFocus()

    def _wait_for_boot(self, _):
        self._display("boot", 25, "키보드를 펌웨어 변경 모드로 전환하세요",
                      "USB 케이블을 그대로 두고 스위치를 Win과 Cable로 맞추세요.\n"
                      "Fn 키와 빼기(−) 키를 동시에 3초간 누르세요.\n\n"
                      "NRF52BOOT 드라이브가 나타나면 자동으로 진행합니다. 직접 파일을 복사하지 마세요.")
        self.deadline = time.monotonic() + 120
        self.timer.start(350)

    def _boot_detected(self, found):
        if not found:
            self.timer.start(650)
            return
        title = "복원 대상을 확인하고 있습니다" if self.action == "restore" else "현재 펌웨어를 백업하고 있습니다"
        self._display("preparing", 45, title, "작업을 마칠 때까지 USB 연결을 유지하세요.")
        self._run(self.controller.prepare, self._prepared)

    def _prepared(self, _):
        summary = self.controller.summary()
        if self.action == "backup":
            self._display("done", 100, "백업 파일 저장 및 검사 완료", summary +
                          "\n\n첫 백업은 따로 보관하세요. 키맵과 페어링은 백업되지 않습니다. "
                          "드라이브를 안전하게 꺼낸 뒤 키보드를 다시 연결하세요.")
            return
        restore = self.action == "restore"
        verb = "복원" if restore else "설치"
        self.consent.setText("제가 직접 만든 백업입니다." if restore else "백업 위치와 설치 대상을 확인했습니다.")
        self.confirm.setText(verb + " 시작")
        self._display("approve", 65, f"펌웨어를 {verb}하시겠습니까?", summary +
                      "\n\n키맵과 페어링 설정이 사라질 수 있습니다. 기록 중 USB 케이블을 분리하지 마세요.")

    def _approve(self):
        if self.stage != "approve" or not self.consent.isChecked() or self.job:
            return
        self._display("writing", 75, "펌웨어를 기록하고 있습니다", "USB 케이블을 분리하거나 컴퓨터를 끄지 마세요.")
        self._run(partial(self.controller.write, approved=True), self._reconnect)

    def _reconnect(self, _):
        self._display("return", 90, "파일 전송 완료", "USB 케이블을 연결한 채로 키보드가 다시 인식될 때까지 기다리세요.")
        self.deadline = time.monotonic() + 60
        self.timer.start(350)

    def _returned(self, found):
        if not found:
            self.timer.start(650)
            return
        check = IPAD if self.action == "install" else "기존 펌웨어로 정상 입력되는지 확인하세요."
        self._display("done", 100, "파일 전송 및 USB 재연결 확인",
                      "펌웨어 내용과 실제 입력은 아직 확인되지 않았습니다.\n\n" + check)

    def _failed(self, message):
        self.failed_stage = self.stage
        uncertain = self.stage in ("writing", "return")
        title = "기록 결과를 확인할 수 없습니다" if uncertain else "작업을 중단했습니다"
        self._display("error", 0, title, message + "\n\n" + (
            RECOVERY if uncertain else "펌웨어를 기록하지 않았습니다. 처음으로 돌아가 다시 시도하세요."))

    def _copy_diagnostic(self):
        QApplication.clipboard().setText(
            f"B1 Pro 071A / {QApplication.applicationVersion()} / {self.action} / {self.failed_stage}"
        )
        self.copy.setText("진단 정보 복사됨")

    def _open_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.controller.backup_path.parent)))

    def _cancel(self):
        if self.stage in ("writing", "return"):
            return
        if self.job:
            self.controller.cancel()
            self.cancelling = True
            self.cancel.setText("작업 종료 대기 중")
            self.cancel.setEnabled(False)
        else:
            self._home()

    def _home(self):
        self.timer.stop()
        self.controller.reset()
        self.cancelling = False
        self.stage = "home"
        self.action = self.source = None
        self.pages.setCurrentIndex(0)
        self.explanation.clear()
        self.path.clear()
        self._connection("연결을 다시 확인하고 있습니다.")
        self.timer.start(0)
