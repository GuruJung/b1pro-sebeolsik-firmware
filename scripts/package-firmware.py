"""Package the checked local build, or the recorded 11th image by exact SHA-256."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from b1fw import manifest, package, signature

BUILD = Path("build/b1pro-071a-sebeolsik390.uf2")
HISTORY = {"00b258b65f5900ead3532d6223ac291db5021190336c5655afd852dc51e4b6f5":
           "ea6c362f39e94113e0f5bc06ab2c25bf4630365c"}


def signer():
    path = os.environ.get("B1FW_SIGNING_KEY")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--build", action="store_true")
    group.add_argument("--legacy", type=Path)
    args = parser.parse_args()
    image = (args.legacy or BUILD).read_bytes()
    if args.legacy:
        commit = HISTORY.get(sha256(image).hexdigest())
        if not commit:
            raise ValueError("확인된 기존 빌드가 아닙니다.")
        dest = Path("build/b1pro-071a-sebeolsik390-legacy")
        version = "1.0.2-ZK"
    else:
        directory = Path("build/sebeolsik390")
        commit = (directory / "source-head").read_text().strip()
        config = set((directory / ".config").read_text().splitlines())
        if not {"CONFIG_B1_SEBEOL=y", "CONFIG_SHIELD_KEYCHRON_B1_US_N=y"} <= config or (
                "CONFIG_B1_LANG_PROBE=y" in config or image != (directory / "zmk.uf2").read_bytes()
                or sha256(image).hexdigest() != (directory / "sha256").read_text().split()[0]
                or commit != subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()):
            raise ValueError("세벌식 빌드 기록이 일치하지 않습니다.")
        dest = BUILD.with_suffix("")
        version = None
    key = signer()
    if key and args.build and subprocess.check_output(["git", "status", "--porcelain"]):
        raise ValueError("서명 전 소스 변경을 커밋한 뒤 다시 빌드하세요.")
    kind = manifest.RELEASE if key else manifest.DEVELOPMENT
    data = package.create(image, kind, dict(source_commit=commit, version=version,
                                            created_at=manifest.timestamp()), key)
    verified = package.validate(data, kind, key.public_key() if key else None)
    dest.parent.mkdir(exist_ok=True)
    dest.with_suffix(".manifest.json").write_bytes(manifest.encode(verified.info))
    path = dest.with_suffix(".b1fw")
    path.write_bytes(data)
    package.load(path, kind, key.public_key() if key else None)
    print(kind, path, sha256(data).hexdigest())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, IndexError) as exc:
        raise SystemExit(str(exc) if isinstance(exc, ValueError) else "빌드 파일과 서명 키를 확인하세요.")
