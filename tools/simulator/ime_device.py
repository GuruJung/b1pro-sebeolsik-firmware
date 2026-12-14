"""One guarded Device Hub session. No global events or clipboard operations."""
import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import time
import uuid

BUNDLE = "local.b1pro.imeexperiment"
NAME = "B1Pro-IME-iPadOS26"
RUNTIME = "com.apple.CoreSimulator.SimRuntime.iOS-26-5"


class Blocked(RuntimeError):
    pass


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf8") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
    os.replace(f.name, path)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def cmd(*args):
    return subprocess.check_output(args, text=True, timeout=60).strip()


def simulator():
    udid = Path(".local/ipad.udid").read_text().strip()
    devices = json.loads(cmd("xcrun", "simctl", "list", "-j", "devices", "available"))["devices"]
    found = [(runtime, d["udid"]) for runtime, group in devices.items()
             for d in group if d["name"] == NAME]
    if found != [(RUNTIME, udid)]:
        raise Blocked("dedicated iPad unavailable")
    return udid


def menu(op):
    return cmd("osascript", "tools/simulator/Keyboard.applescript", op)


def set_keyboard(value):
    menu(value)
    for _ in range(8):
        if menu("query") == value:
            return
        time.sleep(.25)
    raise Blocked("Simulate Hardware Keyboard could not be set to " + value)


def identifier():
    return str(uuid.uuid4())


def validate(state, session, pid, trial):
    if (state["session"], state["pid"], state["trial"]) != (session, pid, trial):
        raise Blocked("session, PID or trial mismatch")
    if not state["active"] or state["interrupted"]:
        raise Blocked("probe inactive or unexpected input")


class Device:
    def __init__(self, udid):
        self.udid = udid
        self.session = identifier()
        self.pid = self.keys = None
        self.file = None
        self.restore = False
        self.trial = ""

    def sim(self, action, *args):
        return cmd("xcrun", "simctl", action, self.udid, *args)

    def __enter__(self):
        try:
            self.sim("bootstatus", "-b")
            self.sim("install", "build/IMEExperiment.app")
            cmd("open", "-b", "com.apple.dt.Devices")
            time.sleep(1)
            self.restore = menu("query") == "off"
            if self.restore:
                set_keyboard("on")
            launch = cmd("xcrun", "simctl", "launch", "--terminate-running-process", self.udid, BUNDLE, "--free-language", self.session)
            self.pid = int(launch.split()[-1])
            self.folder = Path(self.sim("get_app_container", BUNDLE, "data")) / "Documents"
            self.file = self.folder / "ime.json"
            self.wait("", 10)
            self.keys = subprocess.Popen(["build/ime-keys", str(self.folder), str(self.pid), self.session],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                         start_new_session=True)
            return self
        except BaseException:
            self.close()
            raise

    def close(self):
        try:
            if self.keys:
                self.keys.stdin.close()
                self.keys.wait(timeout=4)
            if self.pid and self.file and self.file.exists() and read(self.file)["session"] == self.session:
                self.sim("terminate", BUNDLE)
        finally:
            if self.restore:
                try:
                    set_keyboard("off")
                except (Blocked, subprocess.SubprocessError):
                    # Menu access can disappear during interruption. The script
                    # checks the dedicated window again before changing anything.
                    cmd("open", "-b", "com.apple.dt.Devices")
                    time.sleep(1)
                    set_keyboard("off")

    def __exit__(self, *args):
        self.close()

    def wait(self, trial, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.file.exists():
                s = read(self.file)
                if s["session"] == self.session and s["pid"] == self.pid:
                    if s["interrupted"]:
                        raise Blocked("probe interrupted")
                    if s["trial"] == trial and s["active"] and (not trial or s["focus"] != "none"):
                        return s
            time.sleep(.04)
        raise Blocked("no fresh active probe")

    def state(self):
        s = read(self.file)
        validate(s, self.session, self.pid, self.trial)
        if abs(time.time() - self.file.stat().st_mtime) > 1:
            raise Blocked("stale observation")
        return s

    def reset(self, scene="editor", progress="입력 경로 확인", warning=""):
        self.trial = identifier()
        save(self.folder / "command.json", dict(session=self.session, trial=self.trial,
             scene=scene, progress=progress, warning=warning))
        self.wait(self.trial, 4)
        time.sleep(.12)
        return self.state()

    def send(self, *keys, delay=0):
        self.state()
        self.keys.stdin.write(json.dumps(dict(keys=keys, trial=self.trial, delay=delay)) + "\n")
        self.keys.stdin.flush()
        if not select.select([self.keys.stdout], [], [], 4)[0]:
            raise Blocked("sender timeout")
        output = self.keys.stdout.readline()
        if not output:
            raise Blocked("sender lost its target")
        return json.loads(output)

    def rk(self):
        trace = self.send("r", "k", delay=50)
        time.sleep(.22)
        return trace, self.state()
