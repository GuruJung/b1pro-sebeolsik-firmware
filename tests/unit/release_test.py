"""Synthetic 071A release. No installed tools, device, external source or signing credentials."""
from contextlib import redirect_stdout
import importlib.util
from io import StringIO
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import BadZipFile, ZipFile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests/firmware_package"), str(ROOT)]
from b1fw import manifest, package, signature
import distribution as dist
import firmware_audit as audit
from firmware_audit_test import build_fixture
import release
from test_packages import synthetic

spec = importlib.util.spec_from_file_location("packager", ROOT / "scripts/package-firmware.py")
packager = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packager)
COMMIT = release.FIRMWARE_COMMIT
MANAGER_COMMIT = "b" * 40


def git(args, *, commit=COMMIT, **kwargs):
    if args[:1] != ["git"]:
        raise AssertionError("unexpected external command")
    if "status" in args:
        return b""
    return commit if kwargs.get("text") else commit.encode()


class Release(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp)
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.dict(os.environ, B1FW_SIGNING_KEY=""))
        self.git = self.enterContext(patch.object(subprocess, "check_output", side_effect=git))
        self.key = Ed25519PrivateKey.generate()
        self.enterContext(patch.object(signature, "embedded_key", return_value=self.key.public_key()))
        self.image = synthetic(3, 512)
        digest = dist.digest(self.image)
        self.enterContext(patch.object(manifest, "TESTED_UF2_SHA256", digest))
        config = ("CONFIG_B1_SEBEOL=y\nCONFIG_SHIELD_KEYCHRON_B1_US_N=y\n"
                  "CONFIG_USB_DEVICE_VID=0x3434\nCONFIG_USB_DEVICE_PID=0x071a\n"
                  "# CONFIG_B1_LANG_PROBE is not set\n# CONFIG_ZMK_LAUNCHER is not set\n"
                  "CONFIG_USB_HID_DEVICE_COUNT=1\n")
        self.registry, _ = build_fixture({
            "source-head": (COMMIT + "\n").encode(), "source-status": b"clean\n",
            ".config": config.encode(), "zmk.uf2": self.image,
            "sha256": f"{digest}  build/b1pro-071a-standalone.uf2\n".encode()})
        self.sign()

    def sign(self):
        with patch.object(sys, "argv", ["package-firmware.py", "--standalone"]), \
                patch.object(packager, "signer", return_value=self.key) as signer, \
                patch.dict(os.environ, B1FW_SIGNING_KEY="fixture"):
            packager.main()
            signer.assert_called_once_with("fixture")
            self.assertNotIn("B1FW_SIGNING_KEY", os.environ)

    def test_version_and_presign_block(self):
        original = release.PACKAGE.read_bytes()
        with ZipFile(release.PACKAGE) as z:
            self.assertEqual(z.namelist(), ["manifest.json", "firmware.uf2", "manifest.sig"])
            self.assertEqual(z.read("firmware.uf2"), self.image)
        info = package.standalone_release(original, COMMIT, self.image).info
        self.assertEqual(info["build"]["version"], "1.0.0")
        self.assertEqual(info["firmware"]["version"], "1.0.0")
        with patch.object(manifest, "TESTED_UF2_SHA256", "0" * 64), self.assertRaisesRegex(ValueError, "시험본"):
            self.sign()
        self.assertEqual(release.PACKAGE.read_bytes(), original)
        self.assertFalse(release.NOTICES.exists())

    def test_wrong_candidate(self):
        raw = release.PACKAGE.read_bytes()
        info = package.standalone_release(raw, COMMIT, self.image).info
        wrong = Ed25519PrivateKey.generate()
        for key, version, variant in ((wrong, "1.0.0", manifest.STANDALONE),
                                      (self.key, "1.0.0", manifest.CLASSIC),
                                      (self.key, "0.7.0", manifest.STANDALONE),
                                      (self.key, None, manifest.STANDALONE)):
            data = package.create(self.image, manifest.RELEASE, dict(info["build"], version=version),
                                  key, variant=variant)
            with self.subTest(version=version, variant=variant), self.assertRaises(ValueError):
                package.standalone_release(data, COMMIT, self.image)
        for commit, image in ((COMMIT, synthetic(1, 512)), ("f" * 40, self.image)):
            with self.assertRaises(ValueError):
                package.standalone_release(raw, commit, image)
        info["device"]["usb_pid"] = "0711"
        body = manifest.encode(info)
        with self.assertRaises(ValueError):
            package.standalone_release(package.archive(body, self.image, self.key.sign(body)), COMMIT, self.image)

    def test_read_only_audit(self):
        trial = Path("trial.uf2")
        trial.write_bytes(self.image)
        with self.assertRaises(ValueError):
            release.candidate(COMMIT, audit.DEST.with_suffix(".uf2"))
        for path in (trial, release.NOTICES, release.PACKAGE, audit.DEST.with_suffix(".audit.json"),
                     audit.DEST.with_suffix(".manifest.json"), audit.OUT / "review.json", Path("vendor.txt")):
            data = path.read_bytes()
            path.write_bytes(data + b"changed")
            with self.subTest(path=path), self.assertRaises(ValueError):
                release.candidate(COMMIT, trial)
            self.assertEqual(path.read_bytes(), data + b"changed")
            path.write_bytes(data)
        for change in ({"reviewed_scope_sha256": "0" * 64}, {"components": {}}):
            audit.REGISTRY.write_bytes(audit.canonical(dict(self.registry, **change)))
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                release.candidate(COMMIT, trial)
        self.assertTrue(release.NOTICES.exists())

    def fake_go(self, *args):
        if args[0] == "env":
            return {"GOHOSTOS": "darwin", "GOHOSTARCH": "arm64", "GOROOT": "tool"}[args[1]]
        if args[0] == "list":
            return json.dumps(dict(Path=args[-1], Dir="tool", Sum="hash", Version="v1"))
        self.assertEqual(args[0], "version")
        data = args[-1].read_bytes()
        system = "windows" if data.startswith(b"MZ") else "darwin"
        arch = "arm64" if data[4] == 12 else "amd64"
        paths = ["golang.org/x/sys", "golang.org/x/term"]
        if system == "darwin":
            paths.append("howett.net/plist")
        settings = {"GOOS": system, "GOARCH": arch, "-trimpath": "true", "CGO_ENABLED": "0",
                    "vcs.revision": self.revision, "vcs.modified": "false", "vcs": "git"}
        return json.dumps(dict(GoVersion="go1.27.5", Main=dict(Path=dist.MODULE),
                               Path=dist.MODULE + "/cmd/b1fw",
                               Deps=[dict(Path=path, Version="v1", Sum="hash") for path in paths],
                               Settings=[dict(Key=k, Value=v) for k, v in settings.items()]))

    def managers(self):
        self.output = Path("output")
        self.firmware = Path(release.FIRMWARE)
        self.trial = Path("trial.uf2")
        self.trial.write_bytes(self.image)
        self.files = release.candidate(COMMIT, self.trial)
        self.firmware.write_bytes(dist.archive(self.files))
        self.enterContext(patch.object(release, "FIRMWARE_SHA256", dist.digest(self.firmware.read_bytes())))
        self.enterContext(patch.object(release, "PACKAGE_SHA256", dist.digest(self.files[release.PACKAGE.name])))
        self.enterContext(patch.object(release, "NOTICES_SHA256", dist.digest(self.files[release.NOTICES.name])))

        self.git.side_effect = lambda args, **kwargs: git(args, commit=MANAGER_COMMIT, **kwargs)
        self.revision = MANAGER_COMMIT
        Path("tool").mkdir()
        Path("tool/LICENSE").write_bytes(b"License")
        self.enterContext(patch.object(dist, "go", side_effect=self.fake_go))
        self.enterContext(patch.object(release, "go", side_effect=self.fake_go))
        self.enterContext(patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
            [], 0, stderr=b"Signature=adhoc\n")))
        self.enterContext(patch.object(release, "check_cli"))
        self.verify = self.enterContext(patch.object(release, "run_cli", return_value=(
            f"3434:071A 세벌식 390 배포판 · Launcher 미지원 배포자 서명 확인 · 빌드 {COMMIT}\n"
            f"파일 버전 1.0.0 · {dist.digest(release.PACKAGE.read_bytes())}")))
        checks = []
        Path("managers").mkdir()
        for name, target in dist.TARGETS.items():
            if target[0] == "darwin":
                binary = Path("b1fw")
                binary.write_bytes(struct.pack("<II", 0xfeedfacf, 0x0100000c if target[1] == "arm64" else 0x01000007))
            else:
                binary = Path("b1fw.exe")
                data = bytearray(256)
                data[:2], data[60], data[64:70], data[88:90] = b"MZ", 64, b"PE\0\0\x64\x86", b"\x0b\x02"
                binary.write_bytes(data)
            body = dist.archive(dist.manager_files(binary, target, MANAGER_COMMIT))
            (Path("managers") / name).write_bytes(body)
            checks.append(dist.digest(body) + "  " + name + "\n")
        self.args = (MANAGER_COMMIT, self.output, self.trial, Path("checksums"), self.firmware)
        self.args[3].write_bytes("".join(checks).encode())

    def test_assemble_verify_and_tamper(self):
        self.managers()
        original_firmware = self.firmware.read_bytes()
        release.run(*self.args, managers=Path("managers"))
        release.run(*self.args)
        self.assertEqual(self.verify.call_count, 2)
        names = ["b1fw-1.1.0-macos-arm64.zip", "b1fw-1.1.0-macos-amd64.zip",
                 "b1fw-1.1.0-windows-amd64.zip", "b1pro-sebeolsik390-1.0.0.zip"]
        self.assertCountEqual([p.name for p in self.output.iterdir()], [*names, "SHA256SUMS"])
        self.assertEqual((self.output / names[-1]).read_bytes(), original_firmware)
        sums = "".join(f"{dist.digest((self.output / name).read_bytes())}  {name}\n" for name in names)
        self.assertEqual((self.output / "SHA256SUMS").read_bytes(), sums.encode())
        with self.assertRaises(ValueError):
            release.run(*self.args, managers=Path("managers"))
        for path in self.output.iterdir():
            original = path.read_bytes()
            path.write_bytes(original + b"x")
            with self.subTest(path=path), self.assertRaises((ValueError, BadZipFile)):
                release.run(*self.args)
            path.write_bytes(original)
        self.revision = COMMIT
        with self.assertRaisesRegex(ValueError, "commit"):
            release.run(*self.args)
        self.revision = MANAGER_COMMIT
        message = self.verify.return_value
        for old, new in ((COMMIT, MANAGER_COMMIT), ("1.0.0", "1.1.0")):
            self.verify.return_value = message.replace(old, new)
            with self.assertRaisesRegex(ValueError, "disagree"):
                release.run(*self.args)
        self.verify.return_value = message
        (self.output / release.FIRMWARE).unlink()
        with self.assertRaisesRegex(ValueError, "asset"):
            release.run(*self.args)
        (self.output / release.FIRMWARE).write_bytes(original_firmware)
        (self.output / "secret").write_bytes(b"fixture")
        with self.assertRaisesRegex(ValueError, "asset"):
            release.run(*self.args)

    def test_reject_unapproved_inputs(self):
        self.managers()
        managers = Path("managers")
        with self.assertRaisesRegex(ValueError, "approved commit"):
            release.run(COMMIT, *self.args[1:], managers=managers)
        self.trial.write_bytes(synthetic(1, 512))
        with self.assertRaisesRegex(ValueError, "Tested UF2"):
            release.run(*self.args, managers=managers)
        self.trial.write_bytes(self.image)
        self.firmware.write_bytes(self.firmware.read_bytes() + b"extra")
        with self.assertRaisesRegex(ValueError, "original firmware ZIP"):
            release.run(*self.args, managers=managers)
        self.firmware.unlink()
        with self.assertRaises(FileNotFoundError):
            release.run(*self.args, managers=managers)
        self.assertFalse(self.output.exists())

    def test_independent_firmware_checks(self):
        self.managers()
        # Simulate a bad archive pin. Members, signature and trial still have to match.
        for name in self.files:
            changed = dist.archive({**self.files, name: b"changed"})
            self.firmware.write_bytes(changed)
            with patch.object(release, "FIRMWARE_SHA256", dist.digest(changed)), \
                    self.assertRaisesRegex(ValueError, "package or notice"):
                release.run(*self.args, managers=Path("managers"))
        self.firmware.write_bytes(dist.archive(self.files))
        with patch.object(release, "FIRMWARE_COMMIT", MANAGER_COMMIT), self.assertRaises(ValueError):
            release.run(*self.args, managers=Path("managers"))
        with patch.object(signature, "embedded_key", return_value=Ed25519PrivateKey.generate().public_key()), \
                self.assertRaises(ValueError):
            release.run(*self.args, managers=Path("managers"))
        other_image = synthetic(1, 512)
        self.trial.write_bytes(other_image)
        with patch.object(manifest, "TESTED_UF2_SHA256", dist.digest(other_image)), self.assertRaises(ValueError):
            release.run(*self.args, managers=Path("managers"))
        self.assertFalse(self.output.exists())

    def test_zip_constraints(self):
        files = {"a": b"x", "b": b"y"}
        regular = dist.archive(files)
        for changed in (dist.archive({"a": b"x"}), dist.archive(dict(files, extra=b"x")),
                        dist.archive({"../a": b"x", "b": b"y"}), dist.archive({"/a": b"x", "b": b"y"}),
                        regular.replace(b"\x00a", b"\x00b"),
                        regular.replace(b"\xa4\x81", b"\xff\xa1"), regular[:-1], regular + b"X"):
            with self.assertRaises((ValueError, BadZipFile)):
                dist.extract(changed, Path("unused"), {"a": 1, "b": 1})
        with self.assertRaises(ValueError):
            dist.extract(regular, Path("unused"), {"a": 0, "b": 1})
        self.assertFalse(Path("unused").exists())
        Path("alias").hardlink_to(release.NOTICES)
        with self.assertRaises(ValueError):
            dist.read_file(Path("alias"), 10000)

    def test_manager_notice_and_checksum(self):
        self.managers()
        sums = self.args[3].read_bytes()
        for bad in (sums + sums, sums.splitlines()[0], sums.replace(b"  ", b" ")):
            self.args[3].write_bytes(bad)
            with self.assertRaises(ValueError):
                release.run(*self.args, managers=Path("managers"))
        path = Path("managers") / next(iter(dist.TARGETS))
        original = path.read_bytes()
        with ZipFile(path) as z:
            files = {name: z.read(name) for name in z.namelist()}
        files[dist.NOTICE] = b"altered notice"
        changed = dist.archive(files)
        path.write_bytes(changed)
        self.args[3].write_bytes(sums)
        with self.assertRaisesRegex(ValueError, "CI output"):
            release.run(*self.args, managers=Path("managers"))
        self.args[3].write_bytes(sums.replace(dist.digest(original).encode(), dist.digest(changed).encode()))
        with self.assertRaisesRegex(ValueError, "notice"):
            release.run(*self.args, managers=Path("managers"))
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
