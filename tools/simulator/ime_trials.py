"""Experimental design and raw observations. No simulated text injection."""
import hashlib
import itertools
from pathlib import Path
import random
import time
from ime_device import Blocked, save

SCENES = ("sidebar-auto", "sidebar-refocus", "editor")
DELAYS = dict(zip("ABCDEFGH", (0, 0, 10, 30, 50, 100, 200, 500)))
SEED = 20261214
N = 50
SOURCES = ("tools/simulator/ime_trials.py", "tools/simulator/ime_device.py",
           "tools/simulator/IMEKeys.swift", "tools/simulator/Keyboard.applescript",
           "tools/ipad/Experiment.swift", "tools/ipad/Probe.swift", "tools/ipad/Info.plist",
           "scripts/test-ipad-ime.sh")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def schedule(n):
    rng = random.Random(SEED)
    for cycle in range(1, n + 1):
        order = list(itertools.product(SCENES, DELAYS))
        rng.shuffle(order)
        for scene, case in order:
            yield f"{cycle:02}-{scene}-{case}", scene, case


def language(s):
    return s["mode"].split("-")[0]


def valid_rk(s, field):
    return (language(s), s[field]) in (("ko", "가"), ("en", "rk")) and s["focus"] == field


def restore(dev, key, goal):
    """Only send the known reset key on a focused input. Do not set textInputMode."""
    if language(dev.state()) == goal:
        return
    if not key or dev.state()["focus"] == "none":
        raise Blocked("no verified reset path")
    dev.send(key)
    for _ in range(40):
        time.sleep(.05)
        if language(dev.state()) == goal:
            time.sleep(.15)
            if language(dev.state()) == goal:
                return
    raise Blocked("could not restore " + goal)


def assess_probe(samples, key):
    matrix = set(itertools.product(("ko", "en"), (1, 2), (False, True)))
    good = {(r["start"], r["count"], r["committed"]) for r in samples} == matrix
    for row in samples:
        before, after = row["before"], row["after"]
        expected = ("가" if row["start"] == "ko" else "rk") + (" " if row["committed"] else "")
        if before["main"] != expected or language(before) != row["start"]:
            good = False
        if language(after) != "en" or after["main"] != before["main"] + "rk":
            good = False
    if len(samples) != 8 or not good:
        return "LANG2_UNVERIFIED" if key == "eisu" else "BLOCKED"
    if key == "eisu" and all(sum(e["event"] == "down" and e["hid"] == 145
                                 for e in r["after"]["events"]) == r["count"] for r in samples):
        return "LANG2_VERIFIED"
    return "ALTERNATIVE"


def probe(dev, folder):
    facts = dict(route=None, reset=None, kind="BLOCKED", lang2="LANG2_UNVERIFIED",
                 attempts=[], controls=[], samples=[])
    path = folder / "capabilities.json"
    try:
        initial = dev.reset()
        facts["languages"] = initial["languages"]
        _, text = dev.rk()
        if not valid_rk(text, "main"):
            raise Blocked("initial rk mismatch")
        dev.send("esc")
        time.sleep(.25)
        facts["control"] = dev.state()
        if not any(e["hid"] == 41 and e["event"] == "down" for e in facts["control"]["events"]):
            raise Blocked("Esc unavailable")
        # Find a repeatable way back to Korean before testing directional keys.
        for key in ("eisu", "kana", "caps", "control-space", "globe"):
            sequence = []
            for _ in range(3):
                before = dev.reset()
                trace = dev.send(key)
                time.sleep(1.15)
                _, after = dev.rk()
                ok = (valid_rk(after, "main") and language(after) != language(before)
                      and language(before) in ("en", "ko"))
                facts["attempts"].append(dict(key=key, start=before["mode"], sent=trace,
                                               after=after, switched=ok))
                print(key, before["mode"], "->", after["mode"], repr(after["main"]))
                if not ok:
                    break
                sequence.append(language(after))
            if len(sequence) == 3 and sequence[0] == sequence[2] != sequence[1]:
                facts["reset"] = key
                break
        if not facts["reset"]:
            raise Blocked("automatic two-way language switching unavailable")
        toggle = facts["reset"]
        for start, count, committed in itertools.product(("ko", "en"), (1, 2), (False, True)):
            dev.reset()
            restore(dev, toggle, start)
            dev.reset()
            _, before = dev.rk()
            if committed:
                dev.send("space")
                time.sleep(.2)
                before = dev.state()
            trace = [dev.send("eisu") for _ in range(count)]
            time.sleep(1.25)
            _, after = dev.rk()
            facts["samples"].append(dict(start=start, count=count, committed=committed,
                                         sent=trace, before=before, after=after))
        grade = assess_probe(facts["samples"], "eisu")
        if grade == "LANG2_VERIFIED":
            facts["lang2"] = grade
        facts["route"] = "eisu" if grade != "LANG2_UNVERIFIED" else toggle
        facts["kind"] = "LANG2_VERIFIED" if grade == "LANG2_VERIFIED" else "ALTERNATIVE"
        # Positive control under active Korean composition, with visible rk.
        dev.reset()
        restore(dev, toggle, "ko")
        dev.reset()
        _, pre = dev.rk()
        dev.send(facts["route"])
        time.sleep(1.3)
        _, post = dev.rk()
        facts["controls"].append(dict(before=pre, after=post))
        if pre["main"] != "가" or language(pre) != "ko" or language(post) != "en" or post["main"] != "가rk":
            raise Blocked("composition control failed")
        print("route", facts["route"], facts["kind"], facts["lang2"])
        return facts
    except BaseException as error:
        facts.update(kind="BLOCKED", reason=str(error))
        raise
    finally:
        save(path, facts)


def measure(dev, route, reset, scene, case, progress, warning):
    s = dev.reset(scene, progress, warning)
    if language(s) != "ko":
        restore(dev, reset, "ko")
        # Clear reset events, and require that focus restoration kept Korean.
        s = dev.reset(scene, progress, warning)
    field = "main" if scene == "editor" else "side"
    if s["focus"] != field or language(s) != "ko":
        raise Blocked("invalid Korean start")
    prefix, before = dev.rk()
    if not valid_rk(before, field) or language(before) != "ko":
        raise Blocked("expected 가 before trial")
    keys = ["esc", route] if case == "A" else [route, "esc"]
    pair = dev.send(*keys, delay=DELAYS[case])
    time.sleep(2)
    prior = dev.state()
    if prior["focus"] == "none":
        # A missing app focus is a real outcome, never send letters to nowhere.
        suffix, after = [], prior
    else:
        suffix, after = dev.rk()
    return dict(prefix=prefix, pair=pair, suffix=suffix, before=before, prior=prior, after=after)


def manual(dev, folder):
    print("전용 검사 창에서 한국어로 전환하세요. 문자는 입력하지 마세요.")
    dev.reset(progress="한국어를 선택하세요. 직접 타이핑하지 마세요.")
    for goal in ("ko", "en"):
        for _ in range(450):
            if language(dev.state()) == goal:
                break
            time.sleep(.2)
        else:
            raise Blocked("manual switch timeout")
        _, s = dev.rk()
        save(folder / ("manual-" + goal + ".json"), dict(kind="MANUAL", state=s))
        if goal == "ko":
            print("이제 영어로 전환하세요.")
    print("수동 전환 후 결과", s["main"])
