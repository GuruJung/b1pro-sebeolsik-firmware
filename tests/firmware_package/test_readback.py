from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from b1fw import package, readback, uf2
from test_packages import synthetic


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.release, self.before, self.after = (root / (n + ".b1fw") for n in ("rel", "old", "new"))
        self.key = Ed25519PrivateKey.generate()
        meta = dict(created_at="2026-12-17T01:00:00Z", source_commit="b"*40, version=None)
        self.release.write_bytes(package.create(synthetic(5, 512), "release", meta, self.key))
        self.backup(self.before, synthetic(5), 1)
        self.backup(self.after, synthetic(5), 2)

    def backup(self, path, image, hour, board="nRF52840-test"):
        meta = dict(created_at=f"2026-12-17T{hour:02d}:00:00Z", board_id=board)
        path.write_bytes(package.create(image, "backup", meta))

    def compare(self):
        out = StringIO()
        with redirect_stdout(out):
            readback.compare(self.release, self.before, self.after, self.key.public_key())
        return out.getvalue()

    def test_same_and_changed_app(self):
        self.assertIn("새 기록 여부는 판별할 수 없습니다", self.compare())
        old = bytearray(uf2.decode(synthetic(5)))
        old[128] ^= 1
        self.backup(self.before, uf2.encode(old), 1)
        self.assertIn("앱에서 1바이트가 바뀌었고", self.compare())

    def test_reject_wrong_comparisons(self):
        for case, image, hour, board in (
                ("wrong app", synthetic(8), 2, "nRF52840-test"),
                ("wrong board", synthetic(5), 2, "other"),
                ("reversed", synthetic(5), 0, "nRF52840-test"),
                ("same timestamp", synthetic(5), 1, "nRF52840-test")):
            self.backup(self.after, image, hour, board)
            with self.subTest(case), self.assertRaises(ValueError):
                self.compare()
        self.after = self.before
        with self.assertRaises(ValueError):
            self.compare()

    def test_changed_tail_and_wrong_signature(self):
        new = bytearray(uf2.decode(synthetic(5)))
        new[-1] ^= 1
        self.backup(self.after, uf2.encode(new), 2)
        with self.assertRaisesRegex(ValueError, "범위 밖"):
            self.compare()
        self.key = Ed25519PrivateKey.generate()
        with self.assertRaisesRegex(ValueError, "서명"):
            self.compare()

    def test_restore_requires_whole_source_and_order(self):
        source = self.before.with_name("source.b1fw")
        self.backup(source, synthetic(5), 0)

        def restore():
            out = StringIO()
            with redirect_stdout(out):
                readback.compare_restore(source, self.before, self.after)
            return out.getvalue()

        self.assertIn("새 기록 여부는 판별할 수 없습니다", restore())
        previous = bytearray(uf2.decode(synthetic(5)))
        previous[128] ^= 1
        self.backup(self.before, uf2.encode(previous), 1)
        self.assertIn("복원 전과 다른 코드", restore())
        tail = bytearray(uf2.decode(synthetic(5)))
        tail[-1] ^= 1
        self.backup(source, uf2.encode(tail), 0)
        with self.assertRaisesRegex(ValueError, "전체 코드"):
            restore()
        self.backup(source, synthetic(5), 0, "other")
        with self.assertRaisesRegex(ValueError, "Board-ID"):
            restore()
        self.backup(source, synthetic(5), 1)
        with self.assertRaisesRegex(ValueError, "시각"):
            restore()
