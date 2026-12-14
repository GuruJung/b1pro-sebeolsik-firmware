"""CLI for the B1 Pro simulator experiment."""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import contextlib
import signal
import subprocess
import sys
import time

from ime_device import Blocked, Device, cmd, identifier, read, save, simulator
from ime_trials import DELAYS, N, SEED, SOURCES, manual, measure, probe, schedule, sha

ROOT = Path("build/ime-experiments")
DEFAULT_TRIALS = 10


def environment():
    udid = simulator()
    runtimes = json.loads(cmd("xcrun", "simctl", "list", "-j", "runtimes", "available"))
    return dict(device=udid, runtime=next(r["buildversion"] for r in runtimes["runtimes"]
                if r["identifier"].endswith("iOS-26-5")), xcode=cmd("xcodebuild", "-version"),
                system=cmd("sw_vers", "-buildVersion"),
                sources={f: sha(f) for f in SOURCES + ("tools/simulator/ime.py",)},
                seed=SEED, delays=DELAYS, hold_ms=10, suffix_ms=2000, refocus_ms=1000)


def resolve(name):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,90}", name):
        raise Blocked("invalid run ID")
    folder = ROOT / name
    if not folder.is_dir() or folder.is_symlink():
        raise Blocked("unknown run")
    return folder


def new_run(env):
    name = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-") + identifier()[:8]
    folder = ROOT / name
    folder.mkdir(mode=0o700)
    save(folder / "environment.json", env)
    save(folder / "manifest.json", dict(id=name, head=cmd("git", "rev-parse", "HEAD"),
         environment=sha(folder / "environment.json"), status="PROBING", target=0, completed={}))
    print("run-id", name)
    return folder


@contextlib.contextmanager
def committing():
    # A user interrupt must not split the trial and manifest commits.
    old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, old)


def verify(folder, manifest):
    if manifest["environment"] != sha(folder / "environment.json"):
        raise Blocked("environment record changed")
    if manifest.get("capabilities") != sha(folder / "capabilities.json"):
        raise Blocked("capability record changed")
    files = {p.stem for p in (folder / "trials").glob("*.json")}
    expected = {key for key, _, _ in schedule(N)}
    if files != set(manifest["completed"]) or not files <= expected:
        raise Blocked("unexpected or missing trial file")
    for key, item in manifest["completed"].items():
        path = folder / "trials" / (key + ".json")
        if item["sha256"] != sha(path):
            raise Blocked("changed trial " + key)


def run_trials(folder, env, manifest, target, pilot=False):
    from ime_report import classify
    verify(folder, manifest)
    capabilities = read(folder / "capabilities.json")
    if capabilities["kind"] not in ("LANG2_VERIFIED", "ALTERNATIVE"):
        raise Blocked("no automatic route")
    if env != read(folder / "environment.json"):
        raise Blocked("code or experiment environment changed, start a new probe")
    if manifest["status"] in ("BLOCKED", "PROBING"):
        raise Blocked("incomplete probe")
    completed = manifest["completed"]
    rows = list(schedule(target))
    if not set(completed) <= {row[0] for row in rows}:
        raise Blocked("smaller target would exclude completed trials")
    pending = [row for row in rows if row[0] not in completed]
    final = "PILOT" if pilot else "COMPLETE"
    manifest.update(target=target, stage="pilot" if pilot else "run")
    if not pending:
        manifest["status"] = final
        save(folder / "manifest.json", manifest)
        print("already complete", len(completed))
        return
    manifest["status"] = "RUNNING"
    save(folder / "manifest.json", manifest)
    started, count, errors = time.monotonic(), 0, 0
    warning = ""
    try:
        with Device(env["device"]) as dev:
            total = len(rows)
            for key, scene, case in pending:
                while True:
                    progress = f"{len(completed)+1} / {total}   {key}   {capabilities['route']}"
                    try:
                        obs = measure(dev, capabilities["route"], capabilities["reset"],
                                      scene, case, progress, warning)
                    except Blocked as exc:
                        errors += 1
                        warning = str(exc)
                        print("interrupted", key, warning)
                        save(folder / "interruptions" / (identifier()+".json"),
                             dict(id=key, reason=warning, trial=dev.trial))
                        if errors >= 3 or not warning.startswith(("expected 가", "invalid Korean", "could not restore")):
                            raise
                        continue
                    break
                errors = 0
                row = dict(id=key, scene=scene, case=case, delay=DELAYS[case],
                           kind=capabilities["kind"], route=capabilities["route"], **obs)
                outcome = classify(row)
                path = folder / "trials" / (key + ".json")
                if path.exists():
                    raise Blocked("duplicate ID")
                with committing():
                    save(path, row)
                    stat = path.stat()
                    completed[key] = dict(path=str(path), size=stat.st_size, mtime_ns=stat.st_mtime_ns,
                                          sha256=sha(path))
                    save(folder / "manifest.json", manifest)
                if not outcome["success"]:
                    warning = key + " · " + outcome["reason"]
                count += 1
                if count <= 3 or count % 12 == 0 or count == len(pending):
                    eta = (time.monotonic() - started) * (len(pending) - count) / count
                    print(progress, outcome["reason"], "ETA", round(eta), "s")
        manifest["status"] = final
    except BaseException as exc:
        if isinstance(exc, KeyboardInterrupt):
            unfinished = next((r[0] for r in pending if r[0] not in completed), None)
            save(folder / "interruptions" / (identifier()+".json"),
                 dict(reason="cancelled", next_id=unfinished, completed=len(completed)))
        manifest["status"] = "PAUSED"
        raise
    finally:
        save(folder / "manifest.json", manifest)


def main():
    p = argparse.ArgumentParser()
    actions = p.add_mutually_exclusive_group(required=True)
    for name in ("probe", "run", "pilot", "manual", "selftest"):
        actions.add_argument("--" + name, action="store_true")
    actions.add_argument("--resume")
    actions.add_argument("--report")
    p.add_argument("--trials", type=int, choices=range(1, N+1))
    args = p.parse_args()
    if args.trials and not (args.run or args.pilot):
        p.error("--trials requires --pilot or --run")
    if args.selftest:
        import unittest
        result = unittest.TextTestRunner().run(unittest.defaultTestLoader.discover(
            "tools/simulator", pattern="test_ime.py"))
        if not result.testsRun or not result.wasSuccessful():
            raise SystemExit(1)
        return
    if args.report:
        from ime_report import report
        folder = resolve(args.report)
        manifest = read(folder / "manifest.json")
        verify(folder, manifest)
        report(folder, manifest)
        return
    env = environment()
    ROOT.mkdir(exist_ok=True)
    with (ROOT / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.probe or args.manual:
            folder = new_run(env)
            m = read(folder / "manifest.json")
            try:
                with Device(env["device"]) as dev:
                    if args.manual:
                        manual(dev, folder)
                        m["status"] = "MANUAL"
                    else:
                        probe(dev, folder)
                        m.update(capabilities=sha(folder / "capabilities.json"), status="READY")
            except BaseException:
                if (folder / "capabilities.json").exists():
                    m["capabilities"] = sha(folder / "capabilities.json")
                m["status"] = "BLOCKED"
                raise
            finally:
                save(folder / "manifest.json", m)
            if args.probe:
                save(ROOT / "latest", folder.name)
        else:
            folder = resolve(args.resume or (ROOT / "latest").read_text().strip())
            print("run-id", folder.name)
            m = read(folder / "manifest.json")
            goal = m["target"] if args.resume else (args.trials or (5 if args.pilot else DEFAULT_TRIALS))
            if not goal:
                raise Blocked("run the pilot first")
            pilot = m.get("stage") == "pilot" if args.resume else args.pilot
            run_trials(folder, env, m, goal, pilot=pilot)


if __name__ == "__main__":
    def cancel(*unused):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, cancel)
    try:
        main()
    except (OSError, Blocked, ValueError, subprocess.SubprocessError) as exc:
        sys.exit("IME stopped: " + str(exc))
