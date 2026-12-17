"""PyInstaller onedir build. Do not glob profiles, local keys or firmware."""
import os
import sys
from pathlib import Path

root = Path(SPECPATH).parents[1]
name = "B1Pro-Firmware-Manager"
profiles = root / "b1fw" / "profiles"
data = [(str(profiles / "b1pro-071a.json"), "b1fw/profiles")]
public = profiles / "release.pub"
if public.exists():
    if public.is_symlink() or len(public.read_bytes()) != 32:
        raise ValueError("배포용 공개키 형식을 확인하세요.")
    data.append((str(public), "b1fw/profiles"))

a = Analysis([str(root / "desktop/main.py")], pathex=[str(root)], datas=data)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=name, console=False,
          upx=False, codesign_identity=os.getenv("B1_MAC_SIGN_IDENTITY") or None)
files = COLLECT(exe, a.binaries, a.datas, upx=False, name=name)
if sys.platform == "darwin":
    app = BUNDLE(
        files, name=name + ".app",
        bundle_identifier="io.github.gurujung.b1pro-firmware-manager",
        version=os.environ["B1_APP_VERSION"],
        info_plist={
            "CFBundleVersion": os.environ["B1_APP_VERSION"],
            "CFBundleDisplayName": "B1 Pro 펌웨어 관리자",
            "LSMinimumSystemVersion": "13.0",
            "NSRemovableVolumesUsageDescription": "키보드의 펌웨어를 백업하고 기록하려면 이동식 볼륨 접근이 필요합니다.",
        },
    )
