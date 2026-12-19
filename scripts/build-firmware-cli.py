"""Build with Go and test the packaged executable without a USB device."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from distribution import (MAX_ARCHIVE, ROOT, TARGETS, archive, check_cli, check_source,
                          digest, extract_manager, go, manager_files, no_links, read_file, require)

OUT = ROOT / "build" / "cli"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--release", action="store_true", help="require clean source and test final ZIP")
    args = parser.parse_args()
    os.environ["CGO_ENABLED"] = "0"
    env = json.loads(go("env", "-json", "GOOS", "GOARCH", "GOHOSTOS", "GOHOSTARCH"))
    system = env["GOOS"]
    target = (system, env["GOARCH"])
    require(target == (env["GOHOSTOS"], env["GOHOSTARCH"]), "Build and test on the target platform")
    require(target in TARGETS.values() or (system == "linux" and not args.release),
            "Unsupported build target")
    commit = None
    if args.release:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        require(os.environ.get("GITHUB_SHA", commit) == commit, "Unexpected checkout")
        check_source(commit)
    no_links(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as tmp:
        binary = Path(tmp) / ("b1fw.exe" if system == "windows" else "b1fw")
        subprocess.run(["go", "build", "-trimpath", "-mod=readonly", "-o", binary, "./cmd/b1fw"],
                       cwd=ROOT, check=True)
        if system == "linux":
            if args.selftest:
                check_cli(binary)
            binary.replace(OUT / binary.name)
            return
        dest = OUT / next(name for name, pair in TARGETS.items() if target == pair)
        draft = Path(tmp) / dest.name
        data = archive(manager_files(binary, target, commit))
        draft.write_bytes(data)
        require(read_file(draft, MAX_ARCHIVE) == data, "Manager ZIP write failed")
        extracted = extract_manager(data, Path(tmp) / "check", target, commit)
        if args.selftest or args.release:
            check_cli(extracted)
        if args.release:
            check_source(commit)
        binary.replace(OUT / binary.name)
        draft.replace(dest)
    require(read_file(dest, MAX_ARCHIVE) == data, "Final manager ZIP changed")
    checksum = digest(data)
    print(f"{dest.name} SHA-256 {checksum}")
    print(f"{checksum}  {dest.name}")
    if args.release and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"sha256={checksum}", file=output)


if __name__ == "__main__":
    main()
