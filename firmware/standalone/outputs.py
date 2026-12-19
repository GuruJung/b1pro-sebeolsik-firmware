"""Prevent a build from following aliases into another variant's outputs."""
from pathlib import Path
import sys

from firmware_audit import invalidate, safe_output, write_output


def prepare(target):
    root = Path("build")
    directory = root / target
    record = directory / "build-record.sha256"
    # Check before invalidation, log redirection or any container writes.
    safe_output(record)
    for path in directory.rglob("*"):
        if path.is_symlink() or not path.is_dir():
            safe_output(path)
    for path in root.glob(f"b1pro-071a-{target}.*"):
        safe_output(path)
    if target == "standalone":
        invalidate()
    directory.mkdir(parents=True, exist_ok=True)
    record.unlink(missing_ok=True)


def publish(target):
    root = Path("build")
    write_output(root / f"b1pro-071a-{target}.uf2", (root / target / "zmk.uf2").read_bytes())


if __name__ == "__main__":
    try:
        operation, variant = sys.argv[1:]
        if variant not in ("baseline", "lang-probe", "sebeolsik390", "standalone"):
            raise ValueError("Unexpected build variant")
        {"prepare": prepare, "publish": publish}[operation](variant)
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
