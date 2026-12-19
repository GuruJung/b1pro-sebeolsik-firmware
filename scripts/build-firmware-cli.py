"""Build with Go and test the packaged executable without a USB device."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "cli"
NOTICE = "THIRD-PARTY-NOTICES.txt"
LICENSE = "LICENSE"


def go(*args):
    return subprocess.check_output(["go", *args], cwd=ROOT, encoding="utf-8").strip()


def notices(binary, goroot):
    # Only include modules linked into this target. Never ship developer tooling.
    info = json.loads(go("version", "-m", "-json", binary))
    parts = [info["GoVersion"], (goroot / "LICENSE").read_text(encoding="utf-8")]
    for mod in info.get("Deps") or []:
        if mod.get("Replace"):
            raise SystemExit("공개 패키지에 로컬 모듈을 포함할 수 없습니다.")
        folder = go("list", "-mod=readonly", "-m", "-f", "{{.Dir}}", mod["Path"])
        if not folder:
            raise SystemExit("의존성 라이선스를 찾을 수 없습니다.")
        parts += [f'{mod["Path"]} {mod["Version"]}', (Path(folder) / "LICENSE").read_text(encoding="utf-8")]
    return "\n\n".join(parts).encode("utf-8")


def archive(path, binary, notice):
    license_text = (ROOT / LICENSE).read_bytes()
    if not license_text.startswith(b"MIT License") or not notice:
        raise SystemExit("MIT 라이선스와 타사 고지를 확인하세요.")
    with ZipFile(path, "w") as package:
        for name, data, mode in ((binary.name, binary.read_bytes(), 0o100755),
                                 (NOTICE, notice, 0o100644), (LICENSE, license_text, 0o100644)):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = mode << 16
            package.writestr(entry, data, compress_type=ZIP_DEFLATED)


def check(binary):
    # No PATH lookup for external runtimes. Neither test requires a device.
    for arg in ("version", "help", "--selftest"):
        subprocess.run([binary, arg], cwd=binary.parent, env={**os.environ, "PATH": ""},
                       stdin=subprocess.DEVNULL, timeout=30, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    os.environ["CGO_ENABLED"] = "0"
    env = json.loads(go("env", "-json", "GOOS", "GOARCH", "GOHOSTOS", "GOHOSTARCH", "GOROOT"))
    system, arch = env["GOOS"], env["GOARCH"]
    if (system, arch) != (env["GOHOSTOS"], env["GOHOSTARCH"]):
        raise SystemExit("패키징은 실행할 운영체제와 아키텍처에서 진행하세요.")
    if system != "linux" and (system, arch) not in {
        ("darwin", "amd64"), ("darwin", "arm64"), ("windows", "amd64")
    }:
        raise SystemExit("지원하지 않는 빌드 대상입니다.")
    OUT.mkdir(parents=True, exist_ok=True)
    binary = OUT / ("b1fw.exe" if system == "windows" else "b1fw")
    subprocess.run(["go", "build", "-trimpath", "-mod=readonly", "-o", binary, "./cmd/b1fw"],
                   cwd=ROOT, check=True)
    if system == "linux":
        if args.selftest:
            check(binary)
        return
    version = subprocess.check_output([binary, "version"], encoding="utf-8").strip()
    match = re.fullmatch(r"b1fw (\d+\.\d+\.\d+)", version)
    if not match:
        raise SystemExit("CLI 버전을 확인할 수 없습니다.")
    platform = "macos" if system == "darwin" else "windows"
    dest = OUT / f"b1fw-{match[1]}-{platform}-{arch}.zip"
    with TemporaryDirectory(dir=OUT) as tmp:
        draft = Path(tmp) / dest.name
        notice = notices(binary, Path(env["GOROOT"]))
        archive(draft, binary, notice)
        with ZipFile(draft) as package:
            if (package.namelist() != [binary.name, NOTICE, LICENSE] or package.testzip()
                    or package.read(NOTICE) != notice or package.read(LICENSE) != (ROOT / LICENSE).read_bytes()):
                raise SystemExit("배포 ZIP 검사가 실패했습니다.")
            if args.selftest:
                extracted = Path(package.extract(binary.name, tmp))
                if system == "darwin":
                    extracted.chmod((package.getinfo(binary.name).external_attr >> 16) & 0o777)
        if args.selftest:
            check(extracted)
        draft.replace(dest)
    print(f"{dest.name} SHA-256 {hashlib.sha256(dest.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
