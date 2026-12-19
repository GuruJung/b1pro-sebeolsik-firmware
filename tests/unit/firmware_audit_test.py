"""Synthetic standalone inputs. No signing, VM, hardware or private files."""
from copy import deepcopy
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import firmware_audit as audit


def write(name, contents):
    (audit.OUT / name).write_bytes(contents.encode())


def build_fixture(files=None):
    """Populate a synthetic, isolated working directory for audit and CLI tests."""
    audit.OUT.mkdir(parents=True, exist_ok=True)
    (audit.WORKSPACE / "zephyr").mkdir(parents=True)
    audit.REGISTRY.parent.mkdir()
    Path("LICENSE").write_bytes(b"Own MIT")
    Path("vendor.txt").write_bytes(b"Test license")
    Path("build-only.txt").write_bytes(b"Tools")
    source = audit.REJECT
    handler = Path("firmware/standalone/reject.c")
    handler.parent.mkdir()
    handler.write_bytes(source.encode())
    write(".config", "CONFIG_B1_SEBEOL=y\nCONFIG_USB_HID_DEVICE_COUNT=1\n")
    write("compile_commands.json", audit.canonical([
        dict(command="gcc -o main.obj -c " + source, directory=str(audit.BUILD), file=source)
    ]).decode())
    write("ninja-deps.txt", "main.obj: #deps 2, deps mtime 5 (VALID)\n"
               f"    {source}\n    /workspace/zmk/app/key.h\n")
    write("zephyr.dts.d", "empty_file.o: /workspace/zmk/app/board.dts \\\n"
          " /workspace/zmk/app/key.keymap /workspace/zmk/app/board.overlay /workspace/zmk/app/board.h")
    write("linker.cmd.dep", "linker.cmd: /workspace/zmk/app/common/../linker.ld "
          "/workspace/zmk/app/sections.h")
    write("manifest.lock", "zmk zmk " + "a" * 40)
    write("zmk.map", "LOAD /opt/zephyr-sdk-test/libgcc.a\nLOAD /workspace/" + audit.ARCHIVE +
               "\nLinker script and memory map\ntext 0x1000 0x1000\n 0x1100 0x10 libgcc.a(one.o)\n"
               " 0x1200 0x20 /workspace/" + audit.ARCHIVE + "(two.o)" +
               "".join(f"\n .text.{name}\n  0x1000 0x4 app/libapp.a(reject.c.obj)\n  0x1000 {name}\n"
                       for name in audit.CALLBACKS))
    write("zmk.elf", "\0" + "\0".join(audit.CALLBACKS) + "\0")
    write("zephyr.dts", "test dts")
    write("zmk.uf2", "test uf2")
    write("toolchain.txt", "west\nimage\n")
    write("source-head", "a" * 40)
    write("source-status", "clean")
    write("sha256", audit.digest(b"test uf2"))
    if files:
        for name, data in files.items():
            (audit.OUT / name).write_bytes(data)
    audit.DEST.with_suffix(".uf2").write_bytes((audit.OUT / "zmk.uf2").read_bytes())
    hashes, inputs = audit.inspect(audit.OUT)
    inventory = dict(evidence=hashes, inputs={p: audit.digest(p.encode()) for p in inputs},
                     tools={k: k for k in ("west", "python3", "cmake", "ninja")})
    (audit.OUT / "app").mkdir()
    for name in ("key.h", "board.dts", "key.keymap", "board.overlay", "board.h", "linker.ld", "sections.h"):
        (audit.OUT / "app" / name).write_bytes(("/workspace/zmk/app/" + name).encode())
    write("inventory.json", audit.canonical(inventory).decode())
    write("build-record.sha256", "".join(
        audit.digest((audit.OUT/name).read_bytes()) + "  " + name + "\n" for name in audit.RECORD))
    actual = audit.scope(audit.OUT, inventory)
    component = dict(license="MIT", approved=True, basis="fixture",
                     notices={"vendor.txt": audit.digest(b"Test license")})
    registry = dict(
        west=deepcopy(actual["west"]), image="image", reference=actual["reference"],
        components={k: deepcopy(component) for k in [*actual["inputs"], "builder", "reference"]},
        runtime_sha256=inventory["inputs"]["/opt/zephyr-sdk-test/libgcc.a"],
        patched_tree=subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip(),
        sha256={}, reject_sha256=audit.digest(source.encode()),
        reviewed_scope_sha256=audit.digest(audit.canonical(actual)))
    registry["components"]["builder"]["notices"] = {"build-only.txt": audit.digest(b"Tools")}
    registry["west"]["zmk"]["origin"] = "https://example.org/test"
    for path in (audit.ARCHIVE, audit.PATCH):
        source = audit.WORKSPACE / path
        source.parent.mkdir(exist_ok=True, parents=True)
        source.write_bytes(("/workspace/" + path).encode())
        registry["sha256"][path] = audit.digest(source.read_bytes())
    generated = audit.OUT / "app/src/24G/lib_nrf_esb_24G.a"
    generated.parent.mkdir(parents=True)
    generated.write_bytes((audit.WORKSPACE / audit.ARCHIVE).read_bytes())
    write("zephyr-patched", (audit.OUT / "source-head").read_text().strip() + "\n" + registry["sha256"][audit.PATCH])
    audit.REGISTRY.write_bytes(audit.canonical(registry))
    return registry, actual


class Review(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temp.name)
        fake_git = patch.object(audit.subprocess, "check_output", return_value="a" * 40)
        fake_git.start()
        self.addCleanup(fake_git.stop)
        self.registry, self.actual = build_fixture()

    def test_flash_placement(self):
        base = (audit.OUT / "zmk.map").read_text()
        mapped = base + """
 .text.extra    0x1400 0x4 lib.a(same-line.o)
 .text.empty    0x1404 0x0 lib.a(empty.o)
long_data_section_name
                0x20000000 0x40 load address 0x2400
 .data          0x20000000 0x4 lib.a(initializer.o)
bss             0x20000040 0x10
 .bss           0x20000040 0x8 lib.a(zero.o)
.ARM.attributes
                0x0 0x30
 .ARM.attributes
                0x1900 0x30 libgcc.a(debug.o)
"""
        self.assertCountEqual(audit.linked_members(mapped), [
            "libgcc.a(one.o)", "/workspace/" + audit.ARCHIVE + "(two.o)",
            "app/libapp.a(reject.c.obj)", "lib.a(same-line.o)", "lib.a(initializer.o)"])
        with self.assertRaisesRegex(ValueError, "No linked members: libgcc"):
            audit.linked_members(mapped.replace("libgcc.a(one.o)", "other.a(one.o)"))
        with self.assertRaisesRegex(ValueError, "outside map section"):
            audit.linked_members(mapped.replace("0x1400", "0x2400"))
        with self.assertRaisesRegex(ValueError, "Unknown archive placement"):
            audit.linked_members(mapped.replace("0x1400", "bad address"))

    def test_compiler_flags_affect_scope(self):
        inventory = json.loads((audit.OUT / "inventory.json").read_bytes())
        inventory["evidence"]["compile_commands.json"] = audit.digest(b"changed flags")
        problems, _ = audit.review(audit.scope(audit.OUT, inventory), self.registry)
        self.assertIn("unreviewed build scope", problems)

    def test_deterministic_notices(self):
        report, notices = audit.preflight()
        self.assertEqual(report["problems"], [])
        self.assertEqual(notices, audit.preflight()[1])
        self.assertIn(b"Own MIT", notices)
        self.assertIn(b"Test license", notices)
        self.assertNotIn(b"Tools", notices)
        self.assertNotIn(os.getcwd().encode(), notices)

    def test_read_only_assessment(self):
        expected = audit.preflight()
        outputs = (audit.OUT / "review.json", audit.DEST.with_suffix(".audit.json"),
                   audit.DEST.with_suffix(".notices.txt"))
        for path in outputs:
            path.write_bytes(b"keep")
        self.assertEqual(audit.assess(), expected)
        self.registry["components"]["libgcc"]["approved"] = False
        audit.REGISTRY.write_bytes(audit.canonical(self.registry))
        self.assertIn("review pending libgcc", audit.assess()[0]["problems"])
        (audit.OUT / "zmk.elf").unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            audit.assess()
        for path in outputs:
            self.assertEqual(path.read_bytes(), b"keep")

    def test_block_and_invalidate(self):
        audit.preflight()
        stale = [audit.DEST.with_suffix(ext) for ext in (".audit.json", ".notices.txt")]
        for path in stale:
            path.write_bytes(b"old result")
        self.registry["components"]["libgcc"]["approved"] = False
        audit.REGISTRY.write_bytes(audit.canonical(self.registry))
        with self.assertRaisesRegex(ValueError, "review pending libgcc"):
            audit.preflight()
        self.assertTrue(all(not path.exists() for path in stale))
        self.assertTrue(audit.preflight(release=False)[0]["problems"])

    def test_changed_or_unknown(self):
        for key, value in (("west", {}), ("inputs", {"extra": "hash"}),
                           ("image", "different"), ("uf2", "different")):
            with self.subTest(key=key):
                problems, _ = audit.review(dict(self.actual, **{key: value}), self.registry)
                self.assertGreaterEqual(len(problems), 1)
        for name in (audit.ARCHIVE, audit.PATCH):
            path = audit.WORKSPACE / name
            before = path.read_bytes()
            path.write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "Changed input"):
                audit.preflight()
            path.write_bytes(before)
        Path("vendor.txt").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "notice changed"):
            audit.preflight()
        Path("vendor.txt").unlink()
        with self.assertRaisesRegex(ValueError, "notice missing"):
            audit.preflight()

    def test_source_and_runtime(self):
        (audit.OUT / "app/key.h").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "Changed input"):
            audit.preflight()
        (audit.OUT / "app/key.h").write_bytes(b"/workspace/zmk/app/key.h")
        self.registry["runtime_sha256"] = "bad"
        audit.REGISTRY.write_bytes(audit.canonical(self.registry))
        with self.assertRaisesRegex(ValueError, "Changed runtime"):
            audit.preflight()

    def test_dts_and_linker_inputs(self):
        inputs = json.loads((audit.OUT / "inventory.json").read_bytes())["inputs"]
        self.assertFalse(any("/../" in path for path in inputs))
        for name in ("board.dts", "key.keymap", "board.overlay", "board.h", "linker.ld", "sections.h"):
            with self.subTest(name=name):
                source = audit.OUT / "app" / name
                original = source.read_bytes()
                self.assertEqual(inputs["/workspace/zmk/app/" + name], audit.digest(original))
                source.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "Changed input"):
                    audit.preflight(release=False)
                source.write_bytes(original)

    def test_required_depfiles(self):
        for name in audit.DEPFILES:
            with self.subTest(name=name):
                file = audit.OUT / name
                original = file.read_bytes()
                file.unlink()
                with self.assertRaisesRegex(ValueError, "Missing"):
                    audit.preflight(release=False)
                file.write_bytes(b"garbage")
                with self.assertRaisesRegex(ValueError, "Invalid dependency"):
                    audit.preflight(release=False)
                file.write_bytes(original.rstrip() + b" /workspace/zmk/app/src/launcher/hidden.h")
                with self.assertRaisesRegex(ValueError, "Forbidden"):
                    audit.preflight(release=False)
                file.write_bytes(original.rstrip() + b" /workspace/zmk/app/extra.h")
                with self.assertRaisesRegex(ValueError, "Mismatched"):
                    audit.preflight(release=False)
                file.write_bytes(original)

    def test_audit_outputs_reject_aliases(self):
        other = Path("build/other.uf2")
        other.write_bytes(b"other")
        for path in (audit.OUT / "inventory.json", audit.OUT / "review.json",
                     audit.DEST.with_suffix(".audit.json"), audit.DEST.with_suffix(".notices.txt")):
            with self.subTest(path=path):
                path.unlink(missing_ok=True)
                os.link(other, path)
                with self.assertRaisesRegex(ValueError, "Unsafe output"):
                    audit.write_output(path, b"replace")
                self.assertEqual(other.read_bytes(), b"other")
                path.unlink()
                if sys.platform != "win32":
                    path.symlink_to(other.resolve())
                    with self.assertRaisesRegex(ValueError, "Unsafe output"):
                        audit.write_output(path, b"replace")
                    self.assertEqual(other.read_bytes(), b"other")
                    path.unlink()

    @unittest.skipIf(sys.platform == "win32", "Symlink creation can require privileges")
    def test_alias_parent_before_invalidation(self):
        original = Path("build")
        other = original.rename("other")
        original.symlink_to(other, target_is_directory=True)
        stale = other / audit.DEST.with_suffix(".audit.json").name
        stale.write_bytes(b"untouched")
        with self.assertRaisesRegex(ValueError, "Unsafe output"):
            audit.invalidate()
        self.assertEqual(stale.read_bytes(), b"untouched")

    def test_evidence(self):
        for name, value in [("zmk.elf", "zmk_usb_hid_via_send"), ("zmk.map", "mousekey.c.obj"),
                            ("ninja-deps.txt", "src/launcher/anything.h"),
                            ("compile_commands.json", "dynamic_keymap.c")]:
            with self.subTest(name=name):
                before = (audit.OUT/name).read_text()
                write(name, value)
                with self.assertRaisesRegex(ValueError, "Forbidden"):
                    audit.preflight()
                write(name, before)
        mapping = (audit.OUT/"zmk.map").read_text()
        write("zmk.map", mapping.replace("reject.c.obj", "other.c.obj"))
        with self.assertRaisesRegex(ValueError, "Unexpected callback owner"):
            audit.preflight()
        write("zmk.map", mapping)
        write("zephyr.dts", "another build")
        with self.assertRaisesRegex(ValueError, "Mismatched"):
            audit.preflight()
        (audit.OUT/"zmk.map").unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            audit.preflight()


if __name__ == "__main__":
    unittest.main()
