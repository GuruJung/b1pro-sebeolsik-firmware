"""Shared constraints for the manager archives built on the three native runners."""
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_STORED

from firmware_audit import digest, require

ROOT = Path(__file__).resolve().parents[1]
MANAGER_VERSION = "1.1.0"
MODULE = "github.com/GuruJung/b1pro-sebeolsik-firmware"
PUBLIC_KEY_SHA256 = "c1b2900267fe46aa9d4729de25d14da4abf53679dc182f61b0ed10cc46a184fb"
TARGETS = {
    f"b1fw-{MANAGER_VERSION}-macos-arm64.zip": ("darwin", "arm64"),
    f"b1fw-{MANAGER_VERSION}-macos-amd64.zip": ("darwin", "amd64"),
    f"b1fw-{MANAGER_VERSION}-windows-amd64.zip": ("windows", "amd64"),
}
NOTICE = "THIRD-PARTY-NOTICES.txt"
LICENSE = "LICENSE"
MAX_BINARY = 16 << 20
MAX_NOTICE = 1 << 20
MAX_ARCHIVE = MAX_BINARY + MAX_NOTICE + 65536


def go(*args):
    return subprocess.check_output(["go", *args], cwd=ROOT, encoding="utf-8").strip()


def check_source(commit):
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).strip() == commit.encode()
            and not subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT),
            "Expected a clean checkout of the approved commit")
    key = read_file(ROOT / "b1fw/profiles/release.pub", 32)
    require(digest(key) == PUBLIC_KEY_SHA256, "Unexpected release key")


def no_links(path):
    for part in (path, *path.parents):
        require(not part.is_symlink() and not (hasattr(part, "is_junction") and part.is_junction()), "Unsafe path")


def read_file(path, limit):
    no_links(path)
    info = path.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit,
            "Invalid file or size")
    with path.open("rb") as source:
        data = source.read(limit + 1)
        require(os.path.samestat(info, path.stat()) and len(data) == info.st_size
                and os.fstat(source.fileno()).st_size == len(data),
                "File changed during verification")
        return data


def archive(files):
    """Use stored members so verification never depends on the host zlib version."""
    stream = BytesIO()
    with ZipFile(stream, "w", compression=ZIP_STORED) as package:
        for name, data in files.items():
            entry = ZipInfo(name)
            entry.create_system = 3
            mode = 0o100755 if name in ("b1fw", "b1fw.exe") else 0o100644
            entry.external_attr = mode << 16
            package.writestr(entry, data)
    return stream.getvalue()


def extract(data, folder, limits):
    # Bound the central directory before ZipFile indexes it. Re-encoding checks
    # names, permissions, timestamps, duplicates, local headers, and extra data.
    require(22 <= len(data) <= MAX_ARCHIVE, "Invalid ZIP size")
    magic, disk, start, count, total, size, offset, comment = struct.unpack("<4s4H2IH", data[-22:])
    require(magic == b"PK\x05\x06" and disk == start == comment == 0 and count == total == len(limits)
            and size <= 512 and size + offset == len(data) - 22, "Invalid ZIP directory")
    with ZipFile(BytesIO(data)) as src:
        require(src.namelist() == list(limits), "Unexpected ZIP members")
        for entry in src.infolist():
            require(entry.compress_type == ZIP_STORED and entry.flag_bits == 0
                    and 0 < entry.file_size == entry.compress_size <= limits[entry.filename],
                    "Invalid ZIP entry")
        files = {name: src.read(name) for name in limits}
    require(archive(files) == data, "Invalid ZIP structure or permissions")
    folder.mkdir()
    for name, body in files.items():
        with (folder / name).open("xb") as out:
            out.write(body)
        require(read_file(folder / name, limits[name]) == body, "Extraction mismatch")
    return files


def metadata(binary, target, commit):
    system, arch = target
    info = json.loads(go("version", "-m", "-json", binary))
    settings = {item["Key"]: item["Value"] for item in info["Settings"]}
    expected = {"GOOS": system, "GOARCH": arch, "CGO_ENABLED": "0", "-trimpath": "true"}
    if commit:
        expected.update({"vcs": "git", "vcs.revision": commit, "vcs.modified": "false"})
    require(info["Path"] == MODULE + "/cmd/b1fw" and info["Main"]["Path"] == MODULE
            and info["GoVersion"] == "go1.27.5" and len(settings) == len(info["Settings"])
            and expected.items() <= settings.items(), "Wrong executable, build flags or commit")
    return info


def notices(info, system):
    goroot = Path(go("env", "GOROOT"))
    parts = [info["GoVersion"], (goroot / LICENSE).read_text(encoding="utf-8")]
    paths = ["golang.org/x/sys", "golang.org/x/term"]
    if system == "darwin":
        paths.append("howett.net/plist")
    require([mod["Path"] for mod in info["Deps"]] == paths, "Unexpected linked modules")
    for mod in info["Deps"]:
        dep = json.loads(go("list", "-mod=readonly", "-m", "-json", mod["Path"]))
        require(not dep.get("Replace") and not mod.get("Replace")
                and mod["Version"] == dep["Version"] and mod["Sum"] == dep["Sum"],
                "Unexpected Go dependency")
        parts += [f'{mod["Path"]} {mod["Version"]}', (Path(dep["Dir"]) / LICENSE).read_text(encoding="utf-8")]
    require(all(part.strip() for part in parts), "Missing third-party notice")
    return "\n\n".join(parts).encode("utf-8")


def manager_files(binary, target, commit):
    system, arch = target
    data = read_file(binary, MAX_BINARY)
    if system == "darwin":
        cpu = 0x0100000c if arch == "arm64" else 0x01000007
        require(struct.unpack_from("<II", data) == (0xfeedfacf, cpu), "Invalid Mach-O architecture")
    else:
        # PE32+ data directory 4 (certificate table) must be empty.
        pe = struct.unpack_from("<I", data, 60)[0]
        require(data[:2] == b"MZ" and data[pe:pe+6] == b"PE\0\0\x64\x86"
                and data[pe+24:pe+26] == b"\x0b\x02"
                and data[pe+168:pe+176] == bytes(8), "Expected unsigned Windows x64 PE32+")
    license_text = (ROOT / LICENSE).read_text(encoding="utf-8").encode()
    require(license_text.startswith(b"MIT License"), "Missing MIT license")
    return {binary.name: data, NOTICE: notices(metadata(binary, target, commit), system), LICENSE: license_text}


def extract_manager(data, folder, target, commit):
    name = "b1fw.exe" if target[0] == "windows" else "b1fw"
    files = extract(data, folder, {name: MAX_BINARY, NOTICE: MAX_NOTICE, LICENSE: 32768})
    binary = folder / name
    require(files == manager_files(binary, target, commit), "Manager notice or license mismatch")
    if target[0] == "darwin":
        binary.chmod(0o755)
        if commit:
            result = subprocess.run(["codesign", "-dv", binary], capture_output=True,
                                    env=dict(os.environ, LC_ALL="C"))
            if result.returncode == 0:
                require(b"Signature=adhoc" in result.stderr.splitlines(), "Unexpected Mac signature")
                subprocess.run(["codesign", "--verify", "--strict", binary], check=True)
                print(name, target[1], "ad hoc")
            else:
                require(target[1] == "amd64" and b"not signed at all" in result.stderr,
                        "Invalid Mac signature")
                print(name, target[1], "unsigned")
    return binary


def run_cli(binary, *args):
    return subprocess.check_output([binary, *args], cwd=binary.parent, env={**os.environ, "PATH": ""},
                                   stdin=subprocess.DEVNULL, encoding="utf-8", timeout=30).strip()


def check_cli(binary):
    version = run_cli(binary, "version")
    help_text = run_cli(binary, "help")
    require(version == "b1fw " + MANAGER_VERSION and f"관리자 v{MANAGER_VERSION} " in help_text
            and "3434:071A" in help_text and "b1fw verify " in help_text
            and "b1fw install-dev " in help_text, "Invalid CLI version or usage")
    result = run_cli(binary, "--selftest")
    require(result == "모의 설치·복원 검사 통과", "Manager selftest failed")
    print(version, result)
