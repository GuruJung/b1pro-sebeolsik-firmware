"""Compare live boot information and recorded UIKit observations to current C output."""
import json
from pathlib import Path
import subprocess
import sys

folder = Path(sys.argv[1])
ready = json.loads((folder / "ready.json").read_text())
if ready["os"] != "26.5" or not {"ko-KR", "en-US"} <= set(ready["languages"]):
    raise SystemExit("Expected iPadOS 26.5 with Korean and English keyboards")
samples = [("kf", "가"), ("kfxkf", "각가"), ("kfkkf", "가까"), ("kfX", "값"),
           ("mfskgw", "한글"), ("jd2uf", "있다"), ("jtXuf", "없다"),
           ("mfxk4", "학교"), ("<N<L", "2026"), ("kkf", "까"), ("kfX", "갑")]
outputs = subprocess.run([sys.argv[2], "--stream"], check=True, text=True, capture_output=True,
                         input="".join(k+"\n" for k, _ in samples)).stdout.splitlines()
if len(outputs) != len(samples):
    raise SystemExit("Incomplete engine output")


def read(path):
    return json.loads(path.read_text())


def check(rows):
    if len(rows) != len(samples):
        raise SystemExit("Incomplete iPad input run")
    for i, ((src, goal), keys, row) in enumerate(zip(samples, outputs, rows)):
        erase = i == len(samples)-1
        ids = [4+"abcdefghijklmnopqrstuvwxyz1234567890".index(k.lower()) for k in keys]
        shifts = [k.isupper() for k in keys]
        if erase:
            ids.append(42)
            shifts.append(False)
        sequence = row["observed"]
        if (row["mode"] != "ko-KR" or row["actual"] != goal or row["downs"] != ids
                or row["shift"] != shifts or len(sequence) < 3 or sequence[-1] != goal
                or (erase and sequence[-2] != "값")):
            raise SystemExit(f"UIKit observation does not match {src}, {keys}, {goal}")


fixture = Path("tests/ipad")
check(read(fixture/"results.json") + read(fixture/"extra.json")[:2])
print("UIKit 26.5 recorded HID, Shift and intermediate text: 10 compositions + Backspace")
if (folder/"results.json").exists() or (folder/"extra.json").exists():
    check(read(folder/"results.json") + read(folder/"extra.json")[:2])
    print("Simulator saved measurements also match (not a new keystroke run)")
print("Unverified: Caps Lock language switching, physical B1 Pro and Bluetooth")
