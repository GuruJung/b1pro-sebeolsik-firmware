from contextlib import chdir
import copy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import os
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from b1fw import manifest, package, uf2


def synthetic(fill=0, size=uf2.LIMIT - uf2.START):
    data = bytearray([fill]) * size
    struct.pack_into("<II", data, 0, 0x20040000, 0x1081)
    data[64:64 + len(uf2.USB)] = uf2.USB
    return uf2.encode(data)


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.image = synthetic(5, 512)
        self.metadata = dict(created_at=manifest.timestamp(), source_commit="b" * 40, version=None)
        self.data = package.create(self.image, "release", self.metadata, self.key)

    def validate(self, data):
        return package.validate(data, "release", self.key.public_key())

    def test_manifest_and_signer(self):
        info = self.validate(self.data).info
        self.assertEqual(info["memory"]["block_count"], 2)
        self.assertEqual(info["memory"]["end_address_exclusive"], "0x00001200")
        self.assertEqual(info["integrity"]["file_size"], len(self.image))
        with self.assertRaises(ValueError):
            package.validate(self.data, "release")
        with self.assertRaises(ValueError):
            package.validate(self.data, "backup")
        with self.assertRaises(ValueError):
            self.validate(package.create(self.image, "development", self.metadata))
        with self.assertRaises(ValueError):
            self.validate(self.data.replace(b'"version":null', b'"version":true'))

    def test_reject_even_signed_incompatible_or_corrupt_manifest(self):
        reference = self.validate(self.data).info
        for field, key, value in [
                ("device", "usb_pid", "0711"), ("device", "layout", "ISO"),
                ("device", "mcu", "other"), ("memory", "block_count", True),
                ("integrity", "sha256", "0" * 64), ("device", "shield", "wrong"),
                ("memory", "start_address", "0x00000000")]:
            info = copy.deepcopy(reference)
            info[field][key] = value
            raw = manifest.encode(info)
            with self.subTest(field=field, key=key), self.assertRaises(ValueError):
                self.validate(package.archive(raw, self.image, self.key.sign(raw)))
        raw = manifest.encode(reference)
        for bad in (b'{"device":{},' + raw[1:], b'{}', b'[]', b'null', b'X' * 8193):
            with self.assertRaises(ValueError):
                self.validate(package.archive(bad, self.image, self.key.sign(bad)))
        with self.assertRaises(ValueError):
            self.validate(package.archive(raw, synthetic(7, 512), self.key.sign(raw)))

    def test_invalid_container(self):
        out = BytesIO()
        with ZipFile(out, "w") as z:
            z.writestr("../manifest.json", b"")
            z.writestr("firmware.uf2", self.image)
            z.writestr("manifest.sig", b"")
        for bad in (out.getvalue(), b"", self.image, self.data[:-8], b"x" + self.data,
                    self.data + b"x" * package.MAX_SIZE, self.data.replace(b"manifest.sig", b"firmware.uf2")):
            with self.assertRaises(ValueError):
                self.validate(bad)

    def test_071a_readback_family_is_snapshot_only(self):
        image = synthetic(7)
        count = (0xEA000 - uf2.START) // 256
        raw = bytearray()
        for i in range(count):
            addr = uf2.START + 256 * i
            payload = image[512*i+32:512*i+288] if addr < uf2.LIMIT else b"private-region-test"
            raw.extend(uf2.BLOCK.pack(*uf2.MAGIC[:2], 0x2000, addr, 256, i, count,
                                      0x239A0029, payload, uf2.MAGIC[2]))
        backup = package.snapshot(raw, "nRF52840-test")
        self.assertEqual(package.validate(backup, "backup").image, image)
        raw[-512+28] ^= 1
        with self.assertRaises(ValueError):
            package.snapshot(raw, "nRF52840-test")
        short = raw[:len(image)]
        for i in range(len(short) // 512):
            struct.pack_into("<I", short, 512*i+24, len(short) // 512)
        for snapshot in (True, False):
            with self.assertRaises(ValueError):
                uf2.decode(short, snapshot=snapshot)

    def test_extended_snapshot_strips_storage_mbr_boot_and_padding(self):
        original = synthetic()
        count = uf2.FLASH_END // 256
        secret = b"synthetic-private-region"
        full = bytearray()
        for i in range(count):
            addr = i * 256
            chunk = secret
            if uf2.START <= addr < uf2.LIMIT:
                start = (addr - uf2.START) * 2 + 32
                chunk = original[start:start + 256]
            block = bytearray(uf2.BLOCK.pack(*uf2.MAGIC[:2], 0x2000, addr, 256, i, count,
                                              uf2.FAMILY, chunk, uf2.MAGIC[2]))
            block[300:300 + len(secret)] = secret
            full.extend(block)
        saved = package.snapshot(full, "test-board")
        self.assertNotIn(secret, saved)
        self.assertEqual(package.validate(saved, "backup").image, original)

    def test_malformed_snapshot_and_protected_writes(self):
        original = synthetic()
        for offset in (0, 4, 8, 12, 16, 20, 24, 28, 32 + 64, 508, 512 + 12, -512 + 12):
            bad = bytearray(original)
            bad[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                package.snapshot(bad, "board")
        with self.assertRaises(ValueError):
            package.snapshot(self.image, "board")
        with self.assertRaises(ValueError):
            uf2.encode(bytes(uf2.LIMIT))
        bad = bytearray(self.image)
        bad[36] = 0
        with self.assertRaises(ValueError):
            uf2.application(bad)

    def test_variants(self):
        for kind, key in (("release", self.key), ("development", None)):
            for variant in (manifest.CLASSIC, manifest.STANDALONE):
                data = package.create(self.image, kind, self.metadata, key, variant=variant)
                info = package.validate(data, kind, self.key.public_key()).info
                self.assertEqual(info["firmware"]["variant"], variant)
                self.assertEqual(info["device"]["variant"], "n-version")
            for variant in (manifest.SNAPSHOT, "unknown"):
                with self.assertRaises(ValueError):
                    package.create(self.image, kind, self.metadata, key, variant=variant)
        info = self.validate(self.data).info
        sig = self.key.sign(manifest.encode(info))
        info["firmware"]["variant"] = manifest.STANDALONE
        with self.assertRaisesRegex(ValueError, "서명"):
            self.validate(package.archive(manifest.encode(info), self.image, sig))
        full = synthetic()
        backup = package.validate(package.snapshot(full, "test"), "backup").info
        for variant in (manifest.CLASSIC, manifest.STANDALONE, "unknown"):
            backup["firmware"]["variant"] = variant
            with self.assertRaises(ValueError):
                package.validate(package.archive(manifest.encode(backup), full), "backup")

    def test_build_cli(self):
        root = Path(__file__).resolve().parents[2]
        script = root / "scripts/package-firmware.py"
        with patch.object(sys, "path", [str(root / "tests/unit"), *sys.path]):
            from firmware_audit_test import audit, build_fixture

        with TemporaryDirectory() as tmp:
            build = Path(tmp) / "build"
            env = dict(os.environ, B1FW_SIGNING_KEY="")
            env["GIT_DIR"] = subprocess.check_output(
                ["git", "rev-parse", "--absolute-git-dir"], cwd=root, text=True).strip()
            head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root)

            def invoke(*args):
                return subprocess.run([sys.executable, script, *args], cwd=tmp, env=env,
                                      capture_output=True)

            def fixture(target, payload):
                directory = build / target
                directory.mkdir(parents=True)
                image = build / f"b1pro-071a-{target}.uf2"
                image.write_bytes(payload)
                config = ("CONFIG_B1_SEBEOL=y\nCONFIG_SHIELD_KEYCHRON_B1_US_N=y\n"
                          "CONFIG_USB_DEVICE_VID=0x3434\nCONFIG_USB_DEVICE_PID=0x071a\n"
                          "# CONFIG_B1_LANG_PROBE is not set\n")
                if target == "standalone":
                    config += "# CONFIG_ZMK_LAUNCHER is not set\nCONFIG_USB_HID_DEVICE_COUNT=1\n"
                else:
                    config += "CONFIG_ZMK_LAUNCHER=y\nCONFIG_USB_HID_DEVICE_COUNT=2\n"
                files = {"source-head": head, "source-status": b"dirty\n",
                         "sha256": f"{sha256(payload).hexdigest()}  build/{image.name}\n".encode(),
                         ".config": config.encode(), "zmk.uf2": payload}
                if target == "standalone":
                    # Exercise the full unsigned audit with only rights review pending.
                    with chdir(tmp), patch.dict(os.environ, env):
                        registry, _ = build_fixture(files)
                        registry["components"]["libgcc"]["approved"] = False
                        audit.REGISTRY.write_bytes(audit.canonical(registry))
                    return image
                for name, data in files.items():
                    (directory / name).write_bytes(data)
                record = "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items())
                (directory / "build-record.sha256").write_bytes(record.encode())
                return image

            classic = fixture("sebeolsik390", self.image)
            standalone = fixture("standalone", synthetic(7, 512))
            for flag, image, variant in (("--build", classic, manifest.CLASSIC),
                                         ("--standalone", standalone, manifest.STANDALONE)):
                result = invoke(flag)
                self.assertEqual(result.returncode, 0, result.stderr)
                if flag == "--standalone":
                    self.assertIn(b"review pending libgcc", result.stdout)
                info = package.load(image.with_suffix(".b1fw"), "development").info
                self.assertEqual(info["firmware"]["variant"], variant)
                self.assertEqual(image.with_suffix(".manifest.json").read_bytes(), manifest.encode(info))
                self.assertNotEqual(invoke("--legacy", image).returncode, 0)
            # Reject aliases of either output before replacing the other file.
            for suffix in (".b1fw", ".manifest.json"):
                source, dest = classic.with_suffix(suffix), standalone.with_suffix(suffix)
                original = source.read_bytes()
                dest.unlink()
                for link in (dest.hardlink_to, dest.symlink_to):
                    with self.subTest(output=suffix, link=link.__name__):
                        try:
                            link(source)
                        except OSError:
                            if os.name == "nt" and link == dest.symlink_to:
                                continue  # Windows symlinks may require developer mode.
                            raise
                        result = invoke("--standalone")
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(b"Unsafe output", result.stderr)
                        self.assertEqual(source.read_bytes(), original)
                        dest.unlink()
            directory = build / "standalone"
            for name, message in (("zmk.elf", b"Missing"), ("zmk.map", b"Mismatched")):
                with self.subTest(evidence=name):
                    path = directory / name
                    previous = path.read_bytes()
                    if name == "zmk.elf":
                        path.unlink()
                    else:
                        path.write_bytes(previous + b"\nother build\n")
                    result = invoke("--standalone")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(message, result.stderr)
                    self.assertFalse(standalone.with_suffix(".b1fw").exists())
                    self.assertFalse(standalone.with_suffix(".manifest.json").exists())
                    path.write_bytes(previous)
            self.assertNotEqual(invoke("--build", "--standalone").returncode, 0)
            for name in (".config", "sha256", "build-record.sha256", "zmk.uf2"):
                left, right = build / "sebeolsik390" / name, build / "standalone" / name
                a, b = left.read_bytes(), right.read_bytes()
                left.write_bytes(b)
                right.write_bytes(a)
                for flag in ("--build", "--standalone"):
                    with self.subTest(flag=flag, swapped=name):
                        self.assertNotEqual(invoke(flag).returncode, 0)
                left.write_bytes(a)
                right.write_bytes(b)
            # A matching record cannot authorize the wrong target's configuration.
            config, record = directory / ".config", directory / "build-record.sha256"
            old, before = config.read_bytes(), record.read_bytes()
            wrong = (build / "sebeolsik390/.config").read_bytes()
            config.write_bytes(wrong)
            record.write_bytes(before.replace(sha256(old).hexdigest().encode(),
                                              sha256(wrong).hexdigest().encode()))
            result = invoke("--standalone")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"CONFIG_ZMK_LAUNCHER", result.stderr)
            config.write_bytes(old)
            record.write_bytes(before)
            # A dirty build must fail before trying to open a signing key.
            env["B1FW_SIGNING_KEY"] = str(build / "missing-test-key")
            for flag in ("--build", "--standalone"):
                result = invoke(flag)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("다시 빌드".encode(), result.stderr)
            env["B1FW_SIGNING_KEY"] = ""
            (directory / "inventory.json").unlink()
            sidecars = [standalone.with_suffix(ext) for ext in (".audit.json", ".notices.txt")]
            for path in sidecars:
                path.write_text("stale")
            self.assertNotEqual(invoke("--standalone").returncode, 0)
            for path in sidecars:
                self.assertFalse(path.exists())
