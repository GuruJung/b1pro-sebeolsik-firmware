"""Build natively. No publishing, firmware files or USB enumeration."""
import argparse
from importlib.metadata import distribution
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
APP = "B1Pro-Firmware-Manager"
VERSION = "0.5.0"


def notices(folder):
    shutil.copyfile(HERE / "THIRD-PARTY-NOTICES.txt", folder / "THIRD-PARTY-NOTICES.txt")
    licenses = folder / "licenses"
    licenses.mkdir(exist_ok=True)
    for name in ("LGPL-3.0.txt", "GPL-3.0.txt"):
        shutil.copyfile(HERE / name, licenses / name)
    python = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    if not python.exists():
        python = Path(sys.base_prefix) / "LICENSE.txt"
    shutil.copyfile(python, licenses / "Python-LICENSE.txt")
    for name in ("cryptography", "cffi", "pycparser", "PyInstaller"):
        package = distribution(name)
        for entry in package.files:
            if entry.name.startswith(("LICENSE", "COPYING")):
                shutil.copyfile(package.locate_file(entry), licenses / f"{name}-{entry.name}")


def build(selftest):
    arch = platform.machine().lower()
    if sys.platform == "win32" and (arch != "amd64" or sys.maxsize < 2**32):
        raise SystemExit("Windows x64 Python이 필요합니다.")
    if sys.platform == "darwin" and arch not in ("arm64", "x86_64"):
        raise SystemExit("지원하지 않는 Mac 아키텍처입니다.")
    out = ROOT / "build/desktop" / f"{sys.platform}-{arch}"
    dist = out / "dist"
    env = dict(os.environ, B1_APP_VERSION=VERSION, PYINSTALLER_CONFIG_DIR=str(out / "cache"))
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm",
        "--distpath", dist, "--workpath", out / "work", HERE / "manager.spec",
    ], cwd=ROOT, env=env, check=True)

    if sys.platform == "darwin":
        bundle = dist / (APP + ".app")
        binary = bundle / "Contents/MacOS" / APP
    else:
        binary = dist / APP / (APP + (".exe" if sys.platform == "win32" else ""))

    if selftest:
        # Run in an empty directory so the source tree cannot mask missing resources.
        with TemporaryDirectory(dir=out) as cwd:
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
            env.pop("PYTHONPATH", None)
            subprocess.run([binary, "--selftest"], cwd=cwd, env=env, check=True, timeout=60)

    if sys.platform == "darwin":
        suffix = "arm64" if arch == "arm64" else "x64"
        image = out / f"{APP}-{VERSION}-macOS-{suffix}.dmg"
        with TemporaryDirectory(dir=out) as tmp:
            stage = Path(tmp)
            notices(stage)
            subprocess.run(["ditto", bundle, stage / bundle.name], check=True)
            (stage / "Applications").symlink_to("/Applications")
            subprocess.run(["hdiutil", "create", "-ov", "-format", "UDZO",
                            "-volname", APP, "-srcfolder", stage, image], check=True)
        subprocess.run(["hdiutil", "verify", image], check=True)
    elif sys.platform == "win32":
        notices(dist / APP)
        shutil.make_archive(str(out / f"{APP}-{VERSION}-Windows-x64"), "zip", dist, APP)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    build(parser.parse_args().selftest)
