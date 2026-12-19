"""Synthetic cross-variant aliases must fail before changing any output."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from firmware.standalone.outputs import prepare, publish


def rejected(operation):
    try:
        operation("standalone")
    except ValueError as error:
        if "Unsafe output" not in str(error):
            raise
        return
    raise RuntimeError("Build output alias accepted")


def run():
    root = Path("build")
    image = root / "b1pro-071a-standalone.uf2"
    old = root / "b1pro-071a-sebeolsik390.uf2"
    folder = root / "standalone"
    record = folder / "build-record.sha256"
    prepare("standalone")
    old.write_bytes(b"classic")
    record.write_bytes(b"record")
    (folder / "zmk.uf2").write_bytes(b"standalone")
    for link in (os.symlink, os.link):
        for dest in (image, image.with_suffix(".b1fw"), folder / "build.log",
                     folder / "linker.cmd.dep", folder / ".config"):
            link(old.absolute(), dest)
            rejected(prepare)
            if dest == image:
                rejected(publish)
            if old.read_bytes() != b"classic" or record.read_bytes() != b"record":
                raise RuntimeError("Linked output changed another file")
            dest.unlink()
    prepare("standalone")
    publish("standalone")
    if image.read_bytes() != b"standalone" or old.read_bytes() != b"classic":
        raise RuntimeError("Wrong variant output")
    print("Build output symlink and hard-link isolation PASS")


if __name__ == "__main__":
    home = Path.cwd()
    with TemporaryDirectory(dir=home / ".local") as tmp:
        try:
            os.chdir(tmp)
            run()
        finally:
            os.chdir(home)
