"""Trust anchor is supplied when packaging the desktop application."""
from pathlib import Path


def embedded_key():
    path = Path(__file__).with_name("profiles") / "release.pub"
    if not path.exists():
        return None
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    return Ed25519PublicKey.from_public_bytes(path.read_bytes())


def check(public_key, manifest, signature):
    if public_key is None:
        raise ValueError("이 시험용 앱에는 배포자 공개키가 없습니다. 정식 앱을 사용하세요.")
    from cryptography.exceptions import InvalidSignature
    try:
        public_key.verify(signature, manifest)
    except InvalidSignature:
        raise ValueError("펌웨어의 배포자 서명이 올바르지 않습니다.") from None
