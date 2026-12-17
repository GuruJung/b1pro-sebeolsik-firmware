from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from b1fw import manifest, package
from desktop.app.controller import Controller, Stage
from desktop.devices.base import Scan
from desktop.devices.simulated import Simulated, synthetic
from desktop.selftest import run


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "최초 백업"
        self.folder.mkdir()
        self.source = self.folder / "배포 파일.b1fw"
        key = Ed25519PrivateKey.generate()
        self.image = synthetic(11, 512)
        self.source.write_bytes(package.create(self.image, "release", {
            "source_commit": "9" * 40, "created_at": manifest.timestamp(), "version": "1.0.2-ZK",
        }, key))
        self.device = Simulated()
        self.ctrl = Controller(self.device, key.public_key())

    def boot(self):
        self.ctrl.start("install", self.source, self.folder)
        self.assertFalse(self.ctrl.poll_boot())
        self.device.enter_boot()
        self.assertTrue(self.ctrl.poll_boot())

    def blocked(self):
        with self.assertRaises((ValueError, OSError)):
            self.ctrl.write(approved=True)
        self.assertEqual(self.device.writes, 0)

    def test_install_and_restore(self):
        run()

    def test_backup_only_and_restore_without_read_with_other_computer(self):
        self.ctrl.start("backup", None, self.folder)
        self.device.enter_boot()
        self.ctrl.poll_boot()
        self.ctrl.prepare()
        self.assertIn("First", self.ctrl.backup_path.name)
        self.blocked()
        other = Simulated()
        restore = Controller(other)
        restore.start("restore", self.ctrl.backup_path, None)
        other.enter_boot()
        restore.poll_boot()
        with patch.object(other, "read", side_effect=OSError):
            restore.prepare()
            restore.write(approved=True)
        self.assertEqual(other.writes, 1)

    def test_wrong_backup_board(self):
        self.source.write_bytes(package.snapshot(self.device.current, "different-board"))
        self.ctrl.start("restore", self.source, None)
        self.device.enter_boot()
        with self.assertRaises(ValueError):
            self.ctrl.poll_boot()
        self.blocked()

    def test_reject_switched_package_type(self):
        self.source.write_bytes(package.snapshot(self.device.current, self.device.boot.board_id))
        with self.assertRaises(ValueError):
            self.ctrl.start("install", self.source, self.folder)
        self.blocked()

    def test_cancel_and_reject_unapproved_write(self):
        self.boot()
        self.ctrl.prepare()
        with self.assertRaises(ValueError):
            self.ctrl.write()
        self.ctrl.reset()
        self.blocked()

    def test_signed_bytes_and_one_write(self):
        self.boot()
        self.source.write_bytes(b"changed")
        self.ctrl.prepare()
        self.ctrl.write(approved=True)
        self.assertEqual(self.device.current[32:288], self.image[32:288])
        with self.assertRaises(ValueError):
            self.ctrl.write(approved=True)
        self.assertEqual(self.device.writes, 1)
        self.device.observation = Scan((), ())
        self.assertFalse(self.ctrl.poll_return())
        self.device.observation = Scan((replace(self.device.keyboard, port="other"),), ())
        with self.assertRaises(ValueError):
            self.ctrl.poll_return()
        self.assertNotEqual(self.ctrl.stage, Stage.DONE)

    def test_removed_backup_blocks_install(self):
        self.boot()
        self.ctrl.prepare()
        self.ctrl.backup_path.unlink()
        self.blocked()

    def test_incomplete_read(self):
        self.boot()
        self.device.current = self.image
        with self.assertRaises(ValueError):
            self.ctrl.prepare()
        self.blocked()

    def test_disk_full_preserves_backups(self):
        existing = self.folder / "B1Pro-071A-Backup-first.b1fw"
        existing.write_bytes(b"keep")
        self.boot()
        with patch("desktop.app.controller.os.fsync", side_effect=OSError), self.assertRaises(OSError):
            self.ctrl.prepare()
        self.assertEqual(existing.read_bytes(), b"keep")
        self.assertEqual(len(list(self.folder.iterdir())), 2)
        self.blocked()

    def test_backup_on_boot_volume(self):
        self.boot()
        with patch.object(self.device, "is_boot_volume", return_value=True), self.assertRaises(ValueError):
            self.ctrl.prepare()
        self.blocked()

    def test_wrong_or_ambiguous_device(self):
        keyboard, boot = self.device.keyboard, self.device.boot
        for scan in (Scan((), ()), Scan((keyboard, keyboard), ()),
                     Scan((keyboard,), (boot,)), Scan((replace(keyboard, pid=0x0711),), ())):
            self.device.observation = scan
            with self.assertRaises(ValueError):
                self.ctrl.start("install", self.source, self.folder)
            self.blocked()

    def test_wrong_volume_or_multiple_volumes(self):
        boot = self.device.boot
        for boots in [(boot, boot), (replace(boot, port="other"),)]:
            self.ctrl.reset()
            self.device.observation = Scan((self.device.keyboard,), ())
            self.ctrl.start("install", self.source, self.folder)
            self.device.observation = Scan((), boots)
            with self.assertRaises(ValueError):
                self.ctrl.poll_boot()
            self.blocked()

    def test_restore_rejects_same_port_swap_or_missing_serial(self):
        boot = self.device.boot
        self.source.write_bytes(package.snapshot(self.device.current, boot.board_id))
        for serial in ("B1TEST0002", "", "00000000", "123456789ABCDEF"):
            self.ctrl.reset()
            self.device.observation = Scan((self.device.keyboard,), ())
            self.ctrl.start("restore", self.source, None)
            self.device.observation = Scan((), (replace(boot, serial=serial),))
            with self.assertRaises(ValueError):
                self.ctrl.poll_boot()
            self.blocked()

    def test_save_checks_temp_and_final_against_original(self):
        other = package.validate(package.snapshot(synthetic(3), self.device.boot.board_id), "backup")
        original_load = package.load
        for changed_index in (0, 1):
            self.ctrl.reset()
            self.device.observation = Scan((self.device.keyboard,), ())
            self.ctrl.start("backup", None, self.folder)
            self.device.enter_boot()
            self.ctrl.poll_boot()
            def read(path, kind):
                if read.calls == changed_index:
                    return other
                read.calls += 1
                return original_load(path, kind)
            read.calls = 0
            with patch.object(package, "load", side_effect=read), self.assertRaises(ValueError):
                self.ctrl.prepare()
            self.assertEqual(self.ctrl.stage, Stage.STOPPED)
            self.blocked()

    def test_cancel_before_publishing_backup(self):
        self.boot()
        original_load = package.load
        def cancel(path, kind):
            result = original_load(path, kind)
            self.ctrl.cancel()
            return result
        with patch.object(package, "load", side_effect=cancel), self.assertRaises(ValueError):
            self.ctrl.prepare()
        self.assertEqual(list(self.folder.iterdir()), [self.source])
        self.blocked()

    def test_replacement_after_approval(self):
        self.boot()
        self.ctrl.prepare()
        self.device.observation = Scan((), (replace(self.device.boot, token="different"),))
        self.blocked()

    def test_write_interruption(self):
        self.boot()
        self.ctrl.prepare()
        with patch.object(self.device, "write", side_effect=OSError), self.assertRaises(OSError):
            self.ctrl.write(approved=True)
        self.assertEqual(self.ctrl.stage, Stage.STOPPED)
        self.assertTrue(self.ctrl.backup_path.exists())
        self.blocked()
