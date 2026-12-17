"""Trust anchor is supplied when packaging the CLI."""
from pathlib import Path


def embedded_key():
    path = Path(__file__).with_name("profiles") / "release.pub"
    if not path.exists():
        return None
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    return Ed25519PublicKey.from_public_bytes(path.read_bytes())


def check(public_key, manifest, signature):
    if public_key is None:
        raise ValueError("배포자 공개키가 등록되지 않았습니다.")
    from cryptography.exceptions import InvalidSignature
    try:
        public_key.verify(signature, manifest)
    except InvalidSignature:
        raise ValueError("펌웨어의 배포자 서명이 올바르지 않습니다.") from None
