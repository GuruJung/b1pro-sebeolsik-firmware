"""Offline fixtures only. No Simulator, no event posting, no access to user text."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import itertools
import ime_device
from unittest.mock import patch

import ime
from ime_device import Blocked, read, save, validate
from ime_report import classify, report, summarize, timing
from ime_trials import assess_probe, schedule, valid_rk


def sample():
    base = dict(session="S", trial="T", pid=1, scene="sidebar-auto", active=True,
                interrupted=False, focus="side", side="가", main="", mode="ko-KR",
                closed=False, events=[])
    def event(name, hid=0):
        return dict(t=20, event=name, hid=hid, side="가", main="")
    first = [event("down", 41), event("closed")]
    last = first + [event("down", 21), event("down", 14)]
    mid = dict(base, events=first, closed=True, focus="main", mode="en-US")
    return dict(id="01-sidebar-auto-B", scene="sidebar-auto", case="B", delay=0,
                kind="ALTERNATIVE", route="globe", before=base, prior=mid,
                after=dict(mid, main="rk", events=last),
                pair=[dict(key="globe", up=10), dict(key="esc", down=12)], suffix=[1, 2])


class Judgment(unittest.TestCase):
    def test_success(self):
        result = classify(sample())
        self.assertTrue(result["success"])
        self.assertEqual(result["mac_ms"], 2)
        self.assertIsNone(result["app_ms"])

    def test_language_and_text_must_agree(self):
        for language, text in [("ko-KR","가"), ("en-US","가"), ("ko-KR","rk"), ("?","rk")]:
            r = sample()
            r["after"].update(mode=language, main=text)
            self.assertFalse(classify(r)["english"])
        self.assertFalse(valid_rk(dict(mode="en-US", focus="main", main="가"), "main"))

    def test_temporary_literal_and_lost_composition(self):
        r = sample()
        r["after"]["events"][-1]["side"] = "가UIKeyInputEscape"
        self.assertTrue(classify(r)["literal"])
        r = sample()
        r["after"]["side"] = "가가"
        self.assertIn("composition", classify(r)["reason"])

    def test_no_followup(self):
        r = sample()
        r["prior"]["focus"] = "none"
        r["suffix"] = []
        result = classify(r)
        self.assertFalse(result["sent"] or result["escape"] or result["success"])
        self.assertNotIn("english", result["reason"])
        missed = dict(classify(sample()), mismatch=True)
        self.assertEqual(summarize([result, missed])["mismatch"]["pct"], 100)
        self.assertIsNone(summarize([result])["mismatch"]["pct"])

    def test_missing_and_duplicate(self):
        for replacement in ([], sample()["after"]["events"][-2:]):
            r = sample()
            r["after"]["events"][-1:] = replacement
            self.assertTrue(classify(r)["mismatch"])

    def test_text_loss_with_intact_hid(self):
        for text in ("", "r", "k", "rrk", "rkk"):
            row = sample()
            row["after"]["main"] = text
            result = classify(row)
            self.assertFalse(result["hid_mismatch"])
            self.assertTrue(result["text_mismatch"] and result["mismatch"])
        for mode in ("ko-KR", "en-US"):
            row = sample()
            row["after"].update(main="가", mode=mode)
            self.assertEqual(classify(row)["reason"], "english")
        row = sample()
        row["after"]["main"] = "가rk"
        row["prior"]["main"] = "가"
        self.assertFalse(classify(row)["text_mismatch"])

    def test_unsafe_sources(self):
        for k, v in [("pid", 99), ("session", "other"), ("active", False),
                     ("trial","different"), ("interrupted",True)]:
            r = sample()
            r["after"][k] = v
            with self.assertRaises(Blocked):
                validate(r["after"], "S", 1, "T")
            with self.assertRaises(ValueError):
                classify(r)

    def test_no_false_hid(self):
        rows = []
        for start, count, committed in itertools.product(("ko", "en"), (1, 2), (False, True)):
            text = ("가" if start == "ko" else "rk") + (" " if committed else "")
            rows.append(dict(start=start, committed=committed, count=count,
                             before=dict(mode=start, main=text),
                             after=dict(mode="en-US", main=text+"rk", events=[])))
        self.assertEqual("ALTERNATIVE", assess_probe(rows, "eisu"))
        for s in rows:
            s["after"]["events"] = [dict(event="down", hid=145)] * s["count"]
        self.assertEqual("LANG2_VERIFIED", assess_probe(rows, "eisu"))
        self.assertEqual("LANG2_UNVERIFIED", assess_probe(rows[:1]*8, "eisu"))
        rows[0]["after"]["mode"] = "ko-KR"
        self.assertEqual("LANG2_UNVERIFIED", assess_probe(rows, "eisu"))

    def test_inputs(self):
        r = sample()
        r["pair"].reverse()
        with self.assertRaises(ValueError):
            classify(r)
        r = sample()
        r["before"]["main"] = "rk"
        r["before"]["side"] = ""
        with self.assertRaises(ValueError):
            classify(r)

    def test_schedule(self):
        all_rows = list(schedule(50))
        standard = list(schedule(ime.DEFAULT_TRIALS))
        self.assertEqual(len(standard), 240)
        self.assertEqual(standard[:120], list(schedule(5)))
        self.assertEqual(standard, all_rows[:240])
        self.assertEqual(len({s[0] for s in all_rows}),1200)
        for start in range(0,1200,24):
            self.assertEqual(len({s[1:] for s in all_rows[start:start+24]}),24)

    def test_stats(self):
        self.assertEqual(timing([None,1,2,3,4])["median"],2.5)
        self.assertEqual(timing(range(1,51))["p95"],48)
        self.assertIsNone(timing([])["median"])
        r = classify(sample())
        self.assertEqual(summarize([r,dict(r,success=False)])["success"]["pct"],50)


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.row = sample()
        self.trial = self.root / "trials" / (self.row["id"]+".json")
        save(self.trial, self.row)
        self.env = dict(runtime="23F77",xcode="Xcode",device="test")
        save(self.root / "environment.json", self.env)
        save(self.root / "capabilities.json", dict(kind="ALTERNATIVE", route="globe", reset="globe",
                                                  lang2="LANG2_UNVERIFIED"))
        self.m = dict(id="sample",environment=ime.sha(self.root/"environment.json"), target=5,
                      capabilities=ime.sha(self.root/"capabilities.json"),status="PAUSED",
                      completed={self.row["id"]:dict(sha256=ime.sha(self.trial))})

    def test_report(self):
        ime.verify(self.root, self.m)
        report(self.root, self.m)
        self.assertEqual(read(self.root/"summary.json")["total"]["n"],1)
        self.assertIn("LANG2_UNVERIFIED",(self.root/"report.html").read_text())
        self.assertEqual(len(read(self.root/"summary.json")["groups"]),24)

    def test_resume(self):
        with patch.object(ime, "schedule", return_value=[(self.row["id"],"sidebar-auto","B")]), \
             patch.object(ime,"Device") as device:
            ime.run_trials(self.root, self.env, self.m, 5, pilot=True)
            self.assertEqual(self.m["status"], "PILOT")
            self.m.update(status="PAUSED", target=50)
            ime.run_trials(self.root, self.env, self.m, 10)
            stored = read(self.root/"manifest.json")
            self.assertEqual((stored["status"], stored["target"]), ("COMPLETE", 10))
            device.assert_not_called()
        with self.assertRaises(Blocked):
            ime.run_trials(self.root, dict(runtime="changed"), self.m, 5)

    def test_resume_smaller_schedule(self):
        # Run the complete scheduler offline. No device, text or timing is simulated
        # as experimental evidence. Only persistence and ID accounting are tested.
        self.m.update(status="PAUSED", target=50)
        obs = {k: self.row[k] for k in ("before", "prior", "after", "pair", "suffix")}
        with patch.object(ime, "Device"), patch.object(ime, "measure", return_value=obs) as measure, \
             patch("ime_report.classify", return_value=dict(success=True, reason="OK")), \
             patch("builtins.print"):
            ime.run_trials(self.root, self.env, self.m, 10)
            self.assertEqual(measure.call_count, 239)
        self.assertEqual(self.m["status"], "COMPLETE")
        self.assertEqual(set(self.m["completed"]), {r[0] for r in schedule(10)})
        ime.verify(self.root, self.m)

    def test_reduction_protects_finished_trials(self):
        self.m["target"] = 50
        original = ime.schedule
        with patch.object(ime, "schedule", side_effect=lambda n: original(n) if n == 50 else []), \
             patch.object(ime, "Device") as device, self.assertRaisesRegex(Blocked, "exclude"):
            ime.run_trials(self.root, self.env, self.m, 10)
        self.assertEqual(self.m["target"], 50)
        device.assert_not_called()

    def test_cleanup_retry(self):
        dev = ime_device.Device("test")
        dev.restore = True
        with patch.object(ime_device, "cmd") as command, patch.object(ime_device.time, "sleep"), \
             patch.object(ime_device, "set_keyboard", side_effect=[Blocked("menu"), None]) as restore:
            dev.close()
            command.assert_called_once_with("open", "-b", "com.apple.dt.Devices")
            self.assertEqual(restore.call_count, 2)
            restore.assert_called_with("off")

    def test_damage(self):
        save(self.trial, {})
        with self.assertRaises(Blocked):
            ime.verify(self.root,self.m)
        self.trial.unlink()
        with self.assertRaises(Blocked):
            ime.verify(self.root,self.m)
