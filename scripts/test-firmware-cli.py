"""Check the Go reader and writer against the independent v1 Python implementation."""
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "firmware_package"))

from b1fw import manifest, package
from test_packages import synthetic


# Go reader before standalone support. A shallow checkout may lack this history.
OLD_READER = "1673a8a32b780d5acfcf7984f788254e4fe81872"


def test_readers(folder):
    args = ["go", "test", "-count=1", "-run", "^TestPythonCompatibility$", "-v", "./internal/packagefile"]
    env = dict(os.environ, B1FW_COMPAT=str(folder), B1FW_OLD_READER="")
    subprocess.run([*args, "./internal/manager"], cwd=ROOT, env=env, check=True)
    if subprocess.run(["git", "cat-file", "-e", OLD_READER], cwd=ROOT, stderr=subprocess.DEVNULL).returncode:
        raise ValueError("Fetch full history for the historical Go reader compatibility check")
    old = folder / "old"
    archive = subprocess.check_output(["git", "archive", "--format=zip", OLD_READER, "go.mod", "go.sum",
                                       "internal/packagefile", "internal/testfixture",
                                       "internal/firmware", "b1fw/profiles"], cwd=ROOT)
    with ZipFile(BytesIO(archive)) as source:
        source.extractall(old)
    test = Path("internal/packagefile/compat_test.go")
    (old / test).write_bytes((ROOT / test).read_bytes())
    subprocess.run(args, cwd=old, env=dict(env, B1FW_OLD_READER="1"), check=True)


def check(folder):
    key = Ed25519PrivateKey.generate()
    (folder / "test.pub").write_bytes(key.public_key().public_bytes_raw())
    current = synthetic(7)
    board = "nRF52840-test & <071a>"
    metadata = dict(created_at=manifest.timestamp(), source_commit="b" * 40, version="1.0.2-ZK")
    release = package.create(synthetic(1, 512), "release", metadata, key)
    (folder / "release.b1fw").write_bytes(release)
    (folder / "development.b1fw").write_bytes(
        package.create(synthetic(1, 512), "development", dict(metadata, version=None)))
    (folder / "backup.b1fw").write_bytes(package.snapshot(current, board))
    image = synthetic(1, 512)
    for kind, signer in (("release", key), ("development", None)):
        version = manifest.STANDALONE_VERSION if signer else None
        data = package.create(image, kind, dict(metadata, version=version), signer, variant=manifest.STANDALONE)
        (folder / f"renamed-{kind}.b1fw").write_bytes(data)
    info = package.validate(release, "release", key.public_key()).info
    signature = key.sign(manifest.encode(info))
    for variant in ("unknown", manifest.SNAPSHOT, manifest.STANDALONE):
        info["firmware"]["variant"] = variant
        raw = manifest.encode(info)
        sig = signature if variant == manifest.STANDALONE else key.sign(raw)
        (folder / f"invalid-{variant}.b1fw").write_bytes(package.archive(raw, image, sig))
    info = package.load(folder / "backup.b1fw", "backup").info
    info["firmware"]["variant"] = manifest.STANDALONE
    (folder / "invalid-backup.b1fw").write_bytes(package.archive(manifest.encode(info), current))
    test_readers(folder)
    path = folder / "go.b1fw"
    result = package.load(path, "backup")
    expected = package.create(current, "backup", dict(
        created_at=result.info["backup"]["created_at"], board_id=board))
    if path.read_bytes() != expected:
        raise ValueError("Go and Python backup encodings differ")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="b1fw-") as tmp:
        check(Path(tmp))
    print("B1FW v1 Python -> Go and Go -> Python OK")
