"""Check the Go reader and writer against the independent v1 Python implementation."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "firmware_package"))

from b1fw import manifest, package
from test_packages import synthetic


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
    subprocess.run(
        ["go", "test", "-count=1", "-run", "^TestPythonCompatibility$", "-v", "./internal/packagefile"],
        cwd=ROOT, env=dict(os.environ, B1FW_COMPAT=str(folder)), check=True)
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
