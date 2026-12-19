"""Package the checked local build, or the recorded 11th image by exact SHA-256."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

import firmware_audit
from distribution import check_source

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from b1fw import manifest, package, signature

HISTORY = {"00b258b65f5900ead3532d6223ac291db5021190336c5655afd852dc51e4b6f5":
           "ea6c362f39e94113e0f5bc06ab2c25bf4630365c"}


def signer(path):
    if not path:
        return None
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = serialization.load_pem_private_key(Path(path).read_bytes(), password=None)
    trusted = signature.embedded_key()
    if not isinstance(key, Ed25519PrivateKey) or trusted is None or (
            key.public_key().public_bytes_raw() != trusted.public_bytes_raw()):
        raise ValueError("CLI에 등록한 Ed25519 키와 일치하지 않습니다.")
    return key


def checked_build(target, signing):
    directory = Path("build") / target
    image_path = Path(f"build/b1pro-071a-{target}.uf2")
    standalone = target == "standalone"
    names = ["source-head", "source-status", "sha256", ".config", "zmk.uf2"]
    if standalone:
        names.append("inventory.json")
    files = {name: (directory / name).read_bytes() for name in names}
    # Bind the configuration and source to the very bytes being packaged.
    record = "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in files.items())
    image = files["zmk.uf2"]
    digest = sha256(image).hexdigest()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if (record != (directory / "build-record.sha256").read_text()
            or files["sha256"] != f"{digest}  {image_path.as_posix()}\n".encode()
            or files["source-head"] != f"{head}\n".encode()
            or image != image_path.read_bytes()):
        raise ValueError("세벌식 빌드 기록이 일치하지 않습니다.")
    if files["source-status"] not in (b"clean\n", b"dirty\n") or (
            signing and files["source-status"] != b"clean\n"):
        raise ValueError("서명하려면 소스 변경을 커밋한 뒤 다시 빌드하세요.")
    config = files[".config"].decode().splitlines()
    expected = {"CONFIG_B1_SEBEOL": "y", "CONFIG_SHIELD_KEYCHRON_B1_US_N": "y",
                "CONFIG_USB_DEVICE_VID": "0x3434", "CONFIG_USB_DEVICE_PID": "0x071a",
                "CONFIG_ZMK_LAUNCHER": None if standalone else "y",
                "CONFIG_USB_HID_DEVICE_COUNT": "1" if standalone else "2",
                "CONFIG_B1_LANG_PROBE": None}
    for key, value in expected.items():
        actual = [line for line in config if line.startswith(key + "=") or line == f"# {key} is not set"]
        if actual != [f"{key}={value}" if value else f"# {key} is not set"]:
            raise ValueError(f"빌드 대상과 설정이 일치하지 않습니다. {key}")
    return image, head, image_path.with_suffix("")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true")
    group.add_argument("--standalone", action="store_true")
    group.add_argument("--legacy", type=Path)
    args = parser.parse_args()
    # The path is needed only by the signer, never by child processes.
    key_path = os.environ.pop("B1FW_SIGNING_KEY", None)
    if args.standalone:
        firmware_audit.invalidate()
    variant = manifest.STANDALONE if args.standalone else manifest.CLASSIC
    if args.legacy:
        image = args.legacy.read_bytes()
        commit = HISTORY.get(sha256(image).hexdigest())
        if not commit:
            raise ValueError("확인된 기존 빌드가 아닙니다.")
        dest = Path("build/b1pro-071a-sebeolsik390-legacy")
        version = "1.0.2-ZK"
    else:
        image, commit, dest = checked_build("standalone" if args.standalone else "sebeolsik390", bool(key_path))
        version = None
    dest.parent.mkdir(exist_ok=True)
    path = dest.with_suffix(".b1fw")
    metadata = dest.with_suffix(".manifest.json")
    firmware_audit.safe_output(path)
    firmware_audit.safe_output(metadata)
    if args.standalone:
        report, _ = firmware_audit.preflight(release=bool(key_path))
        if report["source_commit"] != commit or report["evidence"]["zmk.uf2"] != sha256(image).hexdigest():
            raise ValueError("검사한 배포판과 패키지 입력이 다릅니다.")
    if not args.legacy and key_path and subprocess.check_output(
            ["git", "status", "--porcelain"]):
        raise ValueError("서명 전 소스 변경을 커밋한 뒤 다시 빌드하세요.")
    if args.standalone and key_path:
        check_source(commit)
        if sha256(image).hexdigest() != manifest.TESTED_UF2_SHA256:
            raise ValueError("실물 시험본과 다른 배포판에는 서명할 수 없습니다.")
    key = signer(key_path)
    kind = manifest.RELEASE if key else manifest.DEVELOPMENT
    if args.standalone and key:
        version = manifest.STANDALONE_VERSION
    data = package.create(image, kind, dict(source_commit=commit, version=version,
                                            created_at=manifest.timestamp()), key, variant=variant)
    verified = (package.standalone_release(data, commit, image) if args.standalone and key else
                package.validate(data, kind, key.public_key() if key else None))
    try:
        if args.standalone and key:
            firmware_audit.publish(path, data)
            check_source(commit)
        firmware_audit.write_output(metadata, manifest.encode(verified.info))
        firmware_audit.write_output(path, data)
        saved = package.load(path, kind, key.public_key() if key else None)
        if saved != verified:
            raise ValueError("저장된 패키지가 검증한 파일과 다릅니다.")
    except BaseException:
        if args.standalone:
            firmware_audit.invalidate()
        raise
    print(kind, path, sha256(data).hexdigest())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc) if isinstance(exc, ValueError) else "빌드 파일과 서명 키를 확인하세요.")
