"""가짜 컨트롤러만 사용하여 창과 작업 스레드 사이의 승인 절차를 확인한다."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from b1fw import package, manifest
from desktop.app.controller import Controller
from desktop.devices.simulated import Simulated, synthetic
from desktop.ui.main_window import MainWindow


class FakeController:
    backup_path = None
    writes = 0
    problem = None
    waiting = False

    def detect(self):
        if self.problem:
            raise ValueError(self.problem)
        return True

    def start(self, action, source, folder):
        self.thread = threading.get_ident()
        self.action, self.source, self.folder = action, source, folder

    def poll_boot(self):
        return True

    def prepare(self):
        if self.problem:
            raise OSError(self.problem)
        if self.folder:
            self.backup_path = self.folder / "기존 펌웨어.b1fw"

    def summary(self):
        return "개인 백업은 서명을 확인할 수 없습니다."

    def write(self, *, approved):
        if approved is not True:
            raise AssertionError
        self.writes += 1

    def poll_return(self):
        return not self.waiting

    def cancel(self):
        pass

    def reset(self):
        self.backup_path = None


class WizardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.controller = FakeController()
        self.window = MainWindow(self.controller)
        self.window.show()
        self.wait(lambda: self.window.actions["backup"].isEnabled())
        self.file = "테스트 경로/세벌식 390.b1fw"
        self.folder = "내 백업"

    def tearDown(self):
        self.controller.waiting = False
        self.wait(lambda: self.window.stage not in ("writing", "return") and not self.window.job)
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def wait(self, predicate):
        timeout = time.monotonic() + 5
        while not predicate():
            self.assertLess(time.monotonic(), timeout, self.window.stage)
            if self.window.timer.isActive():
                self.window.timer.start(0)
            QTest.qWait(10)

    def choose(self, action):
        with patch.object(QFileDialog, "getOpenFileName", return_value=(self.file, "")), \
                patch.object(QFileDialog, "getExistingDirectory", return_value=self.folder):
            QTest.mouseClick(self.window.actions[action], Qt.MouseButton.LeftButton)

    def test_install_requires_backup_and_active_confirmation(self):
        self.choose("install")
        self.wait(lambda: self.window.stage == "approve")
        self.assertNotEqual(self.controller.thread, threading.get_ident())
        self.assertEqual(self.controller.source, Path(self.file))
        self.assertEqual(self.controller.folder, Path(self.folder))
        self.assertIn("기존 펌웨어.b1fw", self.window.path.text())
        self.assertFalse(self.window.confirm.isEnabled())
        self.window._approve()
        self.assertEqual(self.controller.writes, 0)
        QTest.keyClick(self.window.consent, Qt.Key.Key_Space)
        self.window.confirm.click()
        self.window.confirm.click()
        self.assertFalse(self.window.close())
        self.wait(lambda: self.window.stage == "done")
        self.assertEqual(self.controller.writes, 1)
        self.assertIn("확인되지 않았습니다", self.window.explanation.text())
        self.assertIn("Fn+Caps Lock", self.window.explanation.text())

    def test_restore_can_be_cancelled(self):
        self.choose("restore")
        self.wait(lambda: self.window.stage == "approve")
        self.assertIsNone(self.controller.folder)
        self.assertIn("직접 만든 백업", self.window.consent.text())
        self.window.consent.click()
        self.window.cancel.click()
        self.assertEqual(self.window.stage, "home")
        self.assertEqual(self.controller.writes, 0)

    def test_failed_reconnect(self):
        self.controller.waiting = True
        self.choose("restore")
        self.wait(lambda: self.window.stage == "approve")
        self.window.consent.click()
        self.window.confirm.click()
        self.wait(lambda: self.window.stage == "return")
        self.window.deadline = 0
        self.wait(lambda: self.window.stage == "error")
        self.assertEqual(self.controller.writes, 1)
        self.assertIn("확인할 수 없습니다", self.window.title.text())

    def test_backup_has_no_record_button(self):
        self.choose("backup")
        self.wait(lambda: self.window.stage == "done")
        self.assertIsNone(self.controller.source)
        self.assertTrue(self.window.folder.isVisible())
        self.assertFalse(self.window.confirm.isVisible())
        self.assertEqual(self.controller.writes, 0)

    def test_cancel_during_read(self):
        entered, release = threading.Event(), threading.Event()

        def prepare():
            entered.set()
            release.wait(3)

        self.controller.prepare = prepare
        self.choose("install")
        self.wait(entered.is_set)
        self.window.cancel.click()
        self.assertFalse(self.window.cancel.isEnabled())
        release.set()
        self.wait(lambda: self.window.stage == "home")
        self.assertEqual(self.controller.writes, 0)

    def test_cancel_real_controller_during_read_does_not_save(self):
        device = Simulated()
        self.window.controller = Controller(device)
        entered, release = threading.Event(), threading.Event()

        def read(boot):
            entered.set()
            release.wait(3)
            return device.current

        with TemporaryDirectory() as folder, patch.object(device, "read", side_effect=read):
            self.folder = folder
            self.choose("backup")
            self.wait(lambda: self.window.stage == "boot")
            device.enter_boot()
            self.wait(entered.is_set)
            self.window.cancel.click()
            release.set()
            self.wait(lambda: self.window.stage == "home")
            self.assertEqual(list(Path(folder).iterdir()), [])
            self.assertEqual(device.writes, 0)

    def test_backup_failure_hides_sensitive_error(self):
        self.controller.problem = "개인 정보"
        self.choose("install")
        self.wait(lambda: self.window.stage == "error")
        self.assertNotIn(self.controller.problem, self.window.explanation.text())
        self.window.copy.click()
        self.assertNotIn(self.controller.problem, self.app.clipboard().text())
        self.assertEqual(self.controller.writes, 0)

    def test_unsupported_keyboard_blocks_all_actions(self):
        self.controller.problem = "지원하지 않는 모델입니다."
        self.wait(lambda: not self.window.actions["install"].isEnabled())
        self.assertTrue(all(not item.isEnabled() for item in self.window.actions.values()))
        self.assertIn(self.controller.problem, self.window.details.text())

    def test_simulated_install_restore_round_trip(self):
        device = Simulated()
        original = device.current
        key = Ed25519PrivateKey.generate()
        firmware = package.create(synthetic(1, 512), manifest.RELEASE, {
            "source_commit": "a" * 40, "created_at": manifest.timestamp(), "version": "1.0-test"
        }, key)
        controller = Controller(device, key.public_key())
        self.window.controller = controller
        with TemporaryDirectory() as folder:
            self.folder = folder
            source = Path(folder) / "설치 파일.b1fw"
            source.write_bytes(firmware)
            self.file = str(source)
            for action in ("install", "restore"):
                self.choose(action)
                self.wait(lambda: self.window.stage == "boot")
                device.enter_boot()
                self.wait(lambda: self.window.stage == "approve")
                if action == "install":
                    self.file = str(controller.backup_path)
                    self.assertTrue(controller.backup_path.is_file())
                self.window.consent.click()
                self.window.confirm.click()
                self.wait(lambda: self.window.stage == "done")
                if action == "install":
                    self.assertNotEqual(original, device.current)
                self.window.cancel.click()
                self.wait(lambda: self.window.actions["restore"].isEnabled())
            self.assertEqual(original, device.current)
            self.assertEqual(device.writes, 2)
