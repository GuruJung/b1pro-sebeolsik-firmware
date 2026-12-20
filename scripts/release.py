"""Assemble or verify exactly five 071A release assets on a clean native Mac."""
import argparse
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

import firmware_audit as audit
from distribution import (MAX_ARCHIVE, MAX_NOTICE, ROOT, TARGETS, check_cli,
                          check_source, digest, extract, extract_manager, go, no_links, read_file,
                          require, run_cli)

sys.path.insert(0, str(ROOT))
from b1fw import manifest, package

FIRMWARE = f"b1pro-sebeolsik390-{manifest.STANDALONE_VERSION}.zip"
# The original v1.0.0 checkout audits the build. Reuse its exact published bytes.
FIRMWARE_COMMIT = "a594f1c00191325f3ea3a1e6a99129bbfaf257fd"
FIRMWARE_SHA256 = "aa257257064fbe0d9755a41542981f36a3a6babf4858e2631b6081301fca05f4"
PACKAGE_SHA256 = "921ef9706b53ca73abb97c345751fefb192831caa928e479028a21fb104aa8d6"
NOTICES_SHA256 = "6c4d13c0ff3f8b40964b5f5736d384b939918b34c755f1373c31bcb209ebe13f"
PACKAGE = audit.DEST.with_suffix(".b1fw")
NOTICES = audit.DEST.with_suffix(".notices.txt")
SUMS = "SHA256SUMS"


def candidate(commit, tested):
    """Replay the audit without invalidating signed outputs or overwriting evidence."""
    report, notices = audit.assess()
    require(report["problems"] == [] and report["source_commit"] == commit
            and read_file(audit.OUT / "review.json", MAX_NOTICE) == audit.canonical(report),
            "Unreviewed or stale build evidence")
    image = read_file(audit.DEST.with_suffix(".uf2"), package.IMAGE_MAX)
    source = audit.OUT / "zmk.uf2"
    require(not tested.samefile(source) and not tested.samefile(audit.DEST.with_suffix(".uf2"))
            and digest(image) == manifest.TESTED_UF2_SHA256 == report["evidence"]["zmk.uf2"]
            and image == read_file(source, package.IMAGE_MAX) == read_file(tested, package.IMAGE_MAX),
            "Tested UF2 mismatch")
    data = read_file(PACKAGE, package.MAX_SIZE)
    signed = package.standalone_release(data, commit, image)
    require(read_file(audit.DEST.with_suffix(".manifest.json"), 8192) == manifest.encode(signed.info),
            "Signed manifest mismatch")
    expected = dict(report, package_sha256=digest(data), notices_sha256=digest(notices))
    require(read_file(NOTICES, MAX_NOTICE) == notices
            and read_file(audit.DEST.with_suffix(".audit.json"), MAX_NOTICE) == audit.canonical(expected),
            "Signed package, notice or audit mismatch")
    return {PACKAGE.name: data, NOTICES.name: notices}


def manager_hashes(path):
    # Capture from the successful native build jobs, independently of the draft.
    lines = read_file(path, 1024).decode("ascii").splitlines()
    result = {}
    for line in lines:
        value, _, name = line.partition("  ")
        require(name in TARGETS and name not in result and re.fullmatch("[0-9a-f]{64}", value),
                "Invalid manager checksum record")
        result[name] = value
    require(result.keys() == TARGETS.keys(), "Missing manager checksums")
    return result


def check_folder(path, names):
    no_links(path)
    require({p.name for p in path.iterdir()} == set(names), "Unexpected or missing asset")


def verify_contents(assets, tested_uf2, commit, native, tmp):
    folder = tmp / "firmware"
    files = extract(assets[FIRMWARE], folder, {PACKAGE.name: package.MAX_SIZE, NOTICES.name: MAX_NOTICE})
    require(digest(files[PACKAGE.name]) == PACKAGE_SHA256 and digest(files[NOTICES.name]) == NOTICES_SHA256,
            "Changed firmware package or notice")
    image = read_file(tested_uf2, package.IMAGE_MAX)
    require(digest(image) == manifest.TESTED_UF2_SHA256, "Tested UF2 mismatch")
    package.standalone_release(files[PACKAGE.name], FIRMWARE_COMMIT, image)
    binaries = {target: extract_manager(assets[name], tmp / name, target, commit)
                for name, target in TARGETS.items()}
    check_cli(binaries[native])
    message = run_cli(binaries[native], "verify", folder / PACKAGE.name)
    for value in ("3434:071A", "세벌식 390 배포판 · Launcher 미지원", "배포자 서명 확인 · 빌드 " + FIRMWARE_COMMIT,
                  "파일 버전 " + manifest.STANDALONE_VERSION + " ·", PACKAGE_SHA256):
        require(value in message, "Go and Python disagree on the signed candidate")


def run(commit, output, tested_uf2, checksums, firmware_zip, managers=None):
    require(not os.environ.get("B1FW_SIGNING_KEY"), "Remove signing credentials before verification")
    check_source(commit)
    native = (go("env", "GOHOSTOS"), go("env", "GOHOSTARCH"))
    require(native in TARGETS.values() and native[0] == "darwin", "Use a native Mac for release verification")
    firmware = read_file(firmware_zip, MAX_ARCHIVE)
    require(digest(firmware) == FIRMWARE_SHA256, "Unexpected original firmware ZIP")
    approved = manager_hashes(checksums)
    no_links(output)
    if managers is not None:
        require(not output.exists(), "Choose a new output directory")
        check_folder(managers, TARGETS)
    else:
        check_folder(output, [*TARGETS, FIRMWARE, SUMS])
        require(read_file(output / FIRMWARE, MAX_ARCHIVE) == firmware, "Changed firmware ZIP")
    assets = {}
    for name in TARGETS:
        data = read_file((managers or output) / name, MAX_ARCHIVE)
        require(digest(data) == approved[name], "Manager ZIP differs from the tested CI output")
        assets[name] = data
    assets[FIRMWARE] = firmware
    sums = "".join(f"{digest(data)}  {name}\n" for name, data in assets.items()).encode("ascii")
    assets[SUMS] = sums
    with TemporaryDirectory() as tmp:
        verify_contents(assets, tested_uf2, commit, native, Path(tmp).resolve())
    check_source(commit)
    if managers is not None:
        output.mkdir(mode=0o700)
        for name, data in assets.items():
            with (output / name).open("xb") as out:
                out.write(data)
    check_folder(output, assets)
    for name, data in assets.items():
        require(read_file(output / name, len(data)) == data, "Release asset or SHA256SUMS mismatch")
    check_source(commit)
    print(sums.decode("ascii"), end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(required=True)
    for mode in ("assemble", "verify"):
        command = modes.add_parser(mode)
        command.add_argument("--commit", required=True, help="approved full manager Git SHA")
        command.add_argument("--output", type=Path, required=True, help="folder for exactly five assets")
        command.add_argument("--tested-uf2", type=Path, required=True, help="retained original trial UF2")
        command.add_argument("--firmware-zip", type=Path, required=True, help="retained v1.0.0 firmware ZIP")
        command.add_argument("--checksums", type=Path, required=True, help="three trusted CI sha256sum lines")
        if mode == "assemble":
            command.add_argument("--managers", type=Path, required=True, help="three downloaded manager ZIPs")
    require(Path.cwd() == ROOT, "Run from the repository root")
    run(**vars(parser.parse_args()))


if __name__ == "__main__":
    try:
        main()
    except (BadZipFile, OSError, LookupError, TypeError, struct.error, subprocess.SubprocessError):
        raise SystemExit("Release blocked. Check input files, build evidence and native tools.") from None
    except ValueError as exc:
        raise SystemExit("Release blocked. " + str(exc)) from None
