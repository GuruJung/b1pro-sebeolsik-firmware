"""Offline smoke test used by both source and frozen builds."""
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from b1fw import package, manifest
from desktop.app.controller import Controller
from desktop.devices.simulated import Simulated, synthetic


def run():
    device = Simulated()
    initial = device.current
    key = Ed25519PrivateKey.generate()
    image = synthetic(1, 512)
    data = package.create(image, manifest.RELEASE, {
        "source_commit": "a" * 40, "created_at": manifest.timestamp(), "version": "1.0-test",
    }, key)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        path = folder / "test.b1fw"
        path.write_bytes(data)
        check = Controller(device, Ed25519PrivateKey.generate().public_key())
        try:
            check.start("install", path, folder)
        except ValueError:
            pass
        else:
            raise RuntimeError("untrusted signer accepted")
        if device.writes:
            raise RuntimeError("unexpected write")
        check = Controller(device, key.public_key())
        for operation in ("install", "restore"):
            check.reset()
            check.start(operation, path, folder)
            device.enter_boot()
            check.poll_boot()
            check.prepare()
            check.write(approved=True)
            if not check.poll_return():
                raise RuntimeError("reconnection")
            if operation == "install":
                if device.current == initial or not check.backup_path:
                    raise RuntimeError("install")
                path = check.backup_path
        if initial != device.current or device.writes != 2:
            raise RuntimeError("roundtrip")
