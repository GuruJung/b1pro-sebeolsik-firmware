"""Standalone 071A evidence collection (container) and release review (host)."""
from hashlib import sha256
import json
import posixpath
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

OUT = Path("build/standalone")
DEST = Path("build/b1pro-071a-standalone")
REGISTRY = Path("firmware/dependencies.json")
WORKSPACE = Path(".local/sources/usjis/workspace/firmware")
BUILD = PurePosixPath("/workspace/build/b1-standalone")
PATCH = "zmk/0001-esb-nrf-fix.patch"
ARCHIVE = "zmk/app/src/24G/lib_nrf_esb_24G.a"
REJECT = "/project/firmware/standalone/reject.c"
CALLBACKS = ("raw_hid_receive", "via_set_path")
RECORD = ("source-head", "source-status", "sha256", ".config", "zmk.uf2", "inventory.json")
DEPFILES = {"zephyr.dts.d": ("empty_file.o", (".dts", ".keymap", ".overlay")),
            "linker.cmd.dep": ("linker.cmd", (".ld",))}
EVIDENCE = (*DEPFILES, ".config", "zephyr.dts", "manifest.lock", "compile_commands.json",
            "ninja-deps.txt", "zmk.map", "zmk.elf", "zmk.uf2")
FORBIDDEN = re.compile(rb"launcher[./\\]|dynamic_keymap|via_ee|mousekey"
                       rb"|send_string\.[ch]|HID_1\b|via_process|process_via|zmk_usb_hid_via|zmk_hid_via_report_desc", re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()


def read(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size, f"Missing {path.name}")
    return path.read_bytes()


def safe_output(path):
    # Refuse aliases before replacing or invalidating any other target.
    require(not any(parent.is_symlink() for parent in path.parents)
            and not path.is_symlink() and (not path.exists() or
            (path.is_file() and path.stat().st_nlink == 1)), "Unsafe output " + path.name)


def write_output(path, data):
    safe_output(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def invalidate():
    stale = [DEST.with_suffix(suffix) for suffix in (".audit.json", ".notices.txt")]
    for path in stale:
        safe_output(path)
    for path in stale:
        path.unlink(missing_ok=True)


def dependencies(commands, deps, link):
    """Require complete Ninja dependency lists, including each compiled source."""
    files = set()
    objects = set()
    remaining = 0
    for line in deps.splitlines():
        if line.startswith("    ") and remaining:
            files.add(line.strip())
            remaining -= 1
        elif line:
            match = re.fullmatch(r"(.+): #deps (\d+), deps mtime \d+ \(VALID\)", line)
            require(not remaining and match and int(match[2]), "Incomplete Ninja dependencies")
            require(match[1] not in objects, "Duplicate Ninja entry")
            objects.add(match[1])
            remaining = int(match[2])
    require(objects and commands and not remaining, "Missing compiler evidence")
    for item in commands:
        match = re.search(r" -o (\S+)", item["command"])
        require(item["directory"] == str(BUILD) and match, "Wrong compiler directory or output")
        # Zephyr declares dummy targets excluded from the actual build.
        if match[1] not in objects and item["file"] == "/workspace/zephyr/misc/empty_file.c":
            continue
        require(match[1] in objects and item["file"] in files, "Missing dependency: " + item["file"])
        objects.remove(match[1])
    require(not objects, "Unregistered compile output")
    files.add("/workspace/" + PATCH)
    for source in re.findall(r"^LOAD (.+)$", link, re.M):
        if source != "linker stubs":
            files.add(str(BUILD / source))
    require("/workspace/" + ARCHIVE in files and any(p.endswith("/libgcc.a") for p in files),
            "Missing 2.4GHz or runtime archive")
    return sorted({posixpath.normpath(str(BUILD / path)) for path in files})


def check_callbacks(commands, mapping, elf):
    """The prebuilt 24G object requires two symbols. Only our drop handlers may define them."""
    inputs = [item["file"] for item in commands if Path(item["file"]).name == "reject.c"]
    require(inputs == [REJECT], "Missing or duplicate rejection adapter")
    for name in CALLBACKS:
        pattern = (rf"^ \.text\.{name}\s+(0x[0-9a-f]+)\s+0x[1-9a-f][0-9a-f]*"
                   rf" app/libapp\.a\(reject\.c\.obj\)\n\s+\1\s+{name}$")
        require(mapping.count(name) == 2 and re.search(pattern, mapping, re.M)
                and b"\0" + name.encode() + b"\0" in elf, "Unexpected callback owner: " + name)


def depfile_paths(name, data):
    # The fixed Linux build emits one Make rule with absolute, unquoted paths.
    # Fail closed on other syntax instead of silently omitting dependencies.
    target, suffixes = DEPFILES[name]
    rule = data.decode().replace("\\\n", " ").rstrip("\n")
    lhs, _, rhs = rule.partition(":")
    parts = rhs.split()
    require(lhs == target and "\n" not in rule and parts
            and all(re.fullmatch(r"/[\w./+-]+", part) for part in parts),
            "Invalid dependency file " + name)
    paths = {posixpath.normpath(part) for part in parts}
    require(all(any(p.endswith(ext) for p in paths) for ext in suffixes)
            and all(p.startswith(("/workspace/", "/project/", "/opt/zephyr-sdk-")) for p in paths),
            "Incomplete dependencies in " + name)
    return paths


def inspect(out):
    hashes = {}
    extra = set()
    for name in EVIDENCE:
        data = read(out / name)
        if name in (*DEPFILES, "compile_commands.json", "ninja-deps.txt", "zmk.map", "zmk.elf", "zmk.uf2"):
            require(not FORBIDDEN.search(data), "Forbidden Launcher dependency in " + name)
        if name in DEPFILES:
            extra.update(depfile_paths(name, data))
        hashes[name] = digest(data)
    config = set((out / ".config").read_text().splitlines())
    require({"CONFIG_B1_SEBEOL=y", "CONFIG_USB_HID_DEVICE_COUNT=1"} <= config
            and "CONFIG_ZMK_LAUNCHER=y" not in config, "Wrong standalone configuration")
    commands = json.loads((out / "compile_commands.json").read_bytes())
    mapping = (out / "zmk.map").read_text()
    check_callbacks(commands, mapping, (out / "zmk.elf").read_bytes())
    files = dependencies(commands, (out / "ninja-deps.txt").read_text(), mapping)
    return hashes, sorted(extra.union(files))


def collect(build, out):
    require(build.resolve() == BUILD, "Wrong standalone cache")
    evidence, files = inspect(out)
    inputs = {}
    for path in files:
        require(path.startswith(("/workspace/", "/project/", "/opt/zephyr-sdk-")),
                "Unexpected input root")
        inputs[path] = digest(Path(path).read_bytes())
    tools = {cmd: subprocess.check_output([cmd, "--version"], universal_newlines=True).splitlines()[0]
             for cmd in ("west", "cmake", "ninja", "python3")}
    write_output(out / "inventory.json", canonical(dict(evidence=evidence, inputs=inputs, tools=tools)))


def group(path, projects):
    if path.startswith("/opt/zephyr-sdk-"):
        return "libgcc" if path.endswith("/libgcc.a") else "sdk"
    if path.startswith(str(BUILD) + "/"):
        return "generated"
    if path.startswith(("/workspace/config/", "/project/")):
        return "project"
    relative = path[len("/workspace/"):]
    if relative in (PATCH, ARCHIVE):
        return relative
    for project in projects:
        if relative.startswith(project + "/"):
            return project
    return "unregistered"


def linked_members(mapping):
    """Read GNU ld output sections, including RAM initializers loaded from flash."""
    marker = "Linker script and memory map"
    require(mapping.count(marker) == 1, "Missing or ambiguous final map")
    placed = set()
    # Output sections start in column one. Both long input and output names
    # can wrap onto the next line. Debug offsets may overlap flash addresses.
    for block in re.split(r"(?=^\S)", mapping.split(marker)[1], flags=re.M):
        if ".a(" not in block:
            continue
        section = re.match(r"\S+\s+(0x[0-9a-f]+) +(0x[0-9a-f]+)"
                           r"(?: load address (0x[0-9a-f]+))?\n", block)
        require(section, "Unknown map section with archive members")
        start, size = int(section[1], 16), int(section[2], 16)
        load = int(section[3], 16) if section[3] else start
        if not 0x1000 <= load < 0xd4000:
            continue
        require(load + size <= 0xd4000, "Map section exceeds flash")
        for line in block.splitlines():
            if ".a(" not in line:
                continue
            entry = re.fullmatch(r" +(?:\S+ +)?(0x[0-9a-f]+) +(0x[0-9a-f]+) (\S+\.a\(\S+\))", line)
            require(entry, "Unknown archive placement")
            addr, length = int(entry[1], 16), int(entry[2], 16)
            if length:
                require(start <= addr and addr + length <= start + size, "Member outside map section")
                placed.add(entry[3])
    for archive in (ARCHIVE, "libgcc.a"):
        require(any(archive + "(" in m for m in placed), "No linked members: " + archive)
    return sorted(placed)


def scope(out, inventory):
    projects = {}
    for line in (out / "manifest.lock").read_text().splitlines():
        name, path, revision = line.split()
        require(path not in projects and re.fullmatch("[0-9a-f]{40}", revision), "Invalid west lock")
        projects[path] = dict(project=name, revision=revision)
    groups = {}
    for path, value in inventory["inputs"].items():
        component = group(path, projects)
        groups.setdefault(component, {})[path] = value
    tools = inventory["tools"]
    west, image = read(out / "toolchain.txt").decode().splitlines()
    require(west == tools["west"] and all(tools.get(t) for t in ("ninja", "cmake", "python3")),
            "Toolchain evidence mismatch")
    reference = subprocess.check_output(["git", "-C", ".local/sources/usjis", "rev-parse", "HEAD"],
                                        text=True).strip()
    linked = linked_members((out / "zmk.map").read_text())
    # Pin the compiler flags and link results as well as source digests.
    # Raw Ninja logs include per-run timestamps; dependencies are checked in inspect().
    fixed = {k: v for k, v in inventory["evidence"].items() if k != "ninja-deps.txt"}
    return dict(west=projects, image=image, tools=tools, reference=reference,
                fixed_evidence_sha256=digest(canonical(fixed)),
                placed_members_sha256=digest(canonical(linked)), placed_member_count=len(linked),
                inputs={name: digest(canonical(files)) for name, files in groups.items()},
                config=inventory["evidence"][".config"], uf2=inventory["evidence"]["zmk.uf2"])


def review(actual, registry):
    """Separate a local technical check from permission to sign a public candidate."""
    problems = []
    notices = [read(Path("LICENSE"))]
    for key in ("image", "reference"):
        if registry.get(key) != actual[key]:
            problems.append("changed " + key)
    expected = registry["west"]
    for name in sorted(set(expected) | set(actual["west"])):
        if name not in expected:
            problems.append("unregistered " + name)
        elif name not in actual["west"]:
            problems.append("missing " + name)
        else:
            pin = expected[name]
            if not pin.get("origin") or any(pin.get(k) != v for k, v in actual["west"][name].items()):
                problems.append("changed " + name)
    used = set(actual["inputs"]) - {"project"}
    for name in sorted(used | {"builder", "reference"}):
        item = registry["components"].get(name)
        if not item:
            problems.append("unregistered input " + name)
            continue
        if (item.get("approved") is not True or not item.get("basis")
                or item.get("license") in ("pending", "", None)):
            problems.append("review pending " + name)
        if name in used and item.get("role") == "build-only":
            problems.append("build-only component used in firmware " + name)
        if not item.get("notices"):
            problems.append("notice missing " + name)
        for path, expected_hash in sorted(item["notices"].items()):
            source = Path(path)
            if not source.is_file() or source.is_symlink() or not source.stat().st_size:
                problems.append("notice missing " + name)
                continue
            text = read(source)
            if digest(text) != expected_hash:
                problems.append("notice changed " + name)
            if name in used:
                notices.extend([("\n" + name + " (" + item["license"] + ")\n").encode(), text])
    if registry.get("reviewed_scope_sha256") != digest(canonical(actual)):
        problems.append("unreviewed build scope")
    return problems, b"\n".join(notices)


def verify_sources(inputs, registry):
    # Re-open the exact mount used by the container. Never substitute the
    # original ZMK app for the transformed app when auditing the source.
    mounts = (("/workspace/zmk/app/", OUT / "app"), ("/workspace/config/", Path("firmware/zmk")),
              ("/workspace/", WORKSPACE), ("/project/", Path(".")))
    for path, expected in inputs.items():
        if path.startswith("/opt/zephyr-sdk-"):
            if path.endswith("/libgcc.a"):
                require(expected == registry["runtime_sha256"], "Changed runtime")
            continue
        for prefix, root in mounts:
            if path.startswith(prefix):
                source = root / path[len(prefix):]
                require(source.is_file() and not source.is_symlink()
                        and digest(source.read_bytes()) == expected, "Changed input " + path)
                break
        else:
            raise ValueError("Unknown dependency root")


def assess(release=True):
    """Reconstruct evidence and notices without writing. Caller must check report["problems"]."""
    registry = json.loads(read(REGISTRY))
    inventory = json.loads(read(OUT / "inventory.json"))
    record = read(OUT / "build-record.sha256").decode().splitlines()
    require(record == [digest(read(OUT / name)) + "  " + name for name in RECORD],
            "Build record mismatch")
    evidence, files = inspect(OUT)
    require(inventory["evidence"] == evidence and sorted(inventory["inputs"]) == files,
            "Mismatched build evidence")
    require(inventory["inputs"][REJECT] == registry["reject_sha256"]
            == digest(read(Path("firmware/standalone/reject.c"))), "Changed rejection adapter")
    for path in (PATCH, ARCHIVE):
        value = inventory["inputs"]["/workspace/" + path]
        require(value == registry["sha256"][path] == digest(read(WORKSPACE / path)),
                "Changed input " + path)
    verify_sources(inventory["inputs"], registry)
    patched = read(OUT / "zephyr-patched").decode().splitlines()
    git = ["git", "-C", str(WORKSPACE / "zephyr"), "rev-parse"]
    require(patched[1].split()[0] == registry["sha256"][PATCH]
            and patched[0] == subprocess.check_output(git + ["HEAD"], text=True).strip()
            and registry["patched_tree"] == subprocess.check_output(git + ["HEAD^{tree}"], text=True).strip(),
            "Patch evidence mismatch")
    commit = read(OUT / "source-head").decode().strip()
    require(commit == subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
            and evidence["zmk.uf2"] == digest(read(DEST.with_suffix(".uf2")))
            == read(OUT / "sha256").decode().split()[0], "Stale standalone build")
    actual = scope(OUT, inventory)
    problems, notices = review(actual, registry)
    if release and read(OUT / "source-status").decode().strip() != "clean":
        problems.append("uncommitted build")
    report = dict(scope=actual, scope_sha256=digest(canonical(actual)), source_commit=commit,
                  registry_sha256=digest(canonical(registry)), evidence=evidence, problems=problems)
    return report, notices


def preflight(release=True):
    invalidate()
    safe_output(OUT / "review.json")
    (OUT / "review.json").unlink(missing_ok=True)
    report, notices = assess(release)
    problems = report["problems"]
    write_output(OUT / "review.json", canonical(report))
    if problems:
        message = "Standalone release blocked: " + ", ".join(problems)
        if release:
            raise ValueError(message)
        print(message)
    return report, notices


def publish(path, data):
    from b1fw import manifest, package, signature

    report, notices = preflight()
    candidate = package.validate(data, manifest.RELEASE, signature.embedded_key())
    require(path == DEST.with_suffix(".b1fw")
            and candidate.info["firmware"]["variant"] == manifest.STANDALONE
            and candidate.info["build"]["source_commit"] == report["source_commit"]
            and digest(candidate.image) == report["evidence"]["zmk.uf2"], "Candidate mismatch")
    report.update(package_sha256=digest(data), notices_sha256=digest(notices))
    write_output(path.with_suffix(".notices.txt"), notices)
    write_output(path.with_suffix(".audit.json"), canonical(report))


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "collect":
            collect(Path(sys.argv[2]), Path(sys.argv[3]))
        elif sys.argv[1:] in (["check"], ["release"]):
            preflight(release=sys.argv[1] == "release")
        else:
            raise SystemExit("expected collect BUILD OUT | check | release")
    except (KeyError, TypeError, IndexError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit("Firmware audit failed: " + str(exc))
