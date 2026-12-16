import struct
import unittest

from check_hardware import AFTER, BEFORE, STOCK, TEXT, template, unique, validate
from uf2 import USB


class Observations(unittest.TestCase):
    def setUp(self):
        self.image = struct.pack("<8I476sI", 0x0A324655, 0x9E5D5157, 0x2000,
                                 4096, 256, 0, 1, 0xADA52840, USB, 0x0AB16F30)
        self.record = template(self.image)
        self.record["ipad_os"] = "26.5"
        for stage, version, cases, checks in (("before", "v1.0.1-ZK", STOCK, BEFORE),
                                              ("after", "v1.0.2-ZK", TEXT, AFTER)):
            row = self.record[stage]
            row.update(version=version, keymap_sha256="a" * 64, text=cases.copy())
            row["checks"].update(dict.fromkeys(checks, "PASS"))
        self.record["after"]["editing_assessment"]["notes_direct"] = "PASS"

    def test_notes_tab_requires_independent_controls(self):
        after = self.record["after"]
        tab = after["editing_assessment"]
        for state in ("NOT_TESTED", "BLOCKED", "FAIL"):
            tab["notes_direct"] = state
            self.assertTrue(validate(self.record, self.image, False))
        for key in ("native_parity", "hid_order", "pages_direct"):
            tab[key] = "PASS"
        self.assertFalse(validate(self.record, self.image, False))
        for key in tuple(tab):
            value = tab.pop(key)
            self.assertTrue(validate(self.record, self.image, False))
            tab[key] = value
        after["checks"]["editing"] = "FAIL"
        self.assertIn("after.checks.editing", validate(self.record, self.image, False))

    def test_old_boot_observations_do_not_certify_new_behavior(self):
        checks = self.record["after"]["checks"]
        for name in ("boot_conversion", "startup_lang2", "early_input", "esc_lang2_first",
                     "startup_off", "startup_block", "manual_block", "settings_hold",
                     "settings_persist", "settings_led", "settings_matrix", "esc_pages",
                     "ctrl_release", "esc_english",
                     "target_change", "wake", "reconnect"):
            checks[name] = "NOT_TESTED"
            self.assertIn("after.checks." + name, validate(self.record, self.image, False))
            checks[name] = "PASS"
        self.record["policy"] = "configurable-esc-sync"
        self.assertIn("policy", validate(self.record, self.image, False))
        self.record["policy"] = "conversion-start-lang2-first"
        self.assertIn("policy", validate(self.record, self.image, False))
        self.record.pop("policy")
        checks["boot_native"] = checks.pop("boot_conversion")
        errors = validate(self.record, self.image, False)
        self.assertIn("policy", errors)
        self.assertIn("after.checks keys", errors)

    def test_stages(self):
        self.assertFalse(validate(self.record, self.image, False))
        self.record.pop("after")
        self.assertFalse(validate(self.record, self.image, True))
        self.assertTrue(validate(self.record, self.image, False))
        self.record["before"]["text"]["rkRk"] = "각가"
        self.assertTrue(validate(self.record, self.image, True))

    def test_required(self):
        for section in ("before", "after"):
            for group in ("text", "checks"):
                values = self.record[section][group]
                for key in list(values):
                    old = values.pop(key)
                    self.assertTrue(validate(self.record, self.image, False))
                    if old == "PASS":
                        for status in ["NOT_TESTED", "BLOCKED", "FAIL", ""]:
                            values[key] = status
                            self.assertTrue(validate(self.record, self.image, False))
                    values[key] = old
        self.record["after"]["checks"]["dongle"] = "FAIL"
        self.assertTrue(validate(self.record, self.image, False))

    def test_identity(self):
        with self.assertRaises(ValueError):
            unique([("caps", "FAIL"), ("caps", "PASS")])
        with self.assertRaises(ValueError):
            validate(self.record, self.image[:-1], False)
        changed = bytearray(self.image)
        changed[96] = 7
        self.assertIn("image_sha256", validate(self.record, changed, False))
        self.record["after"]["keymap_sha256"] = "b" * 64
        self.assertIn("keymap changed", validate(self.record, self.image, False))


if __name__ == "__main__":
    unittest.main()
