"""Check human observations for one B1 Pro test image. Never opens a device."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from uf2 import verify

# The 390 column in docs/testing.md. Keep the two boundary cases distinct.
TEXT = dict(zip(("kf", "kfxkf", "kfkkf", "kfX", "mfskgw", "jd2uf", "jtXuf",
                 "mfxk4", "<N<L", "kkf", "kfX+Backspace"),
                ("가", "각가", "가까", "값", "한글", "있다", "없다",
                 "학교", "2026", "까", "갑")))
STOCK = {"rkrrk": "각가", "rkRk": "가까", "rkqt": "값",
         "rkqt+Backspace": "갑", "Caps+r": "r"}
BEFORE = ("usb_native", "usb_modifiers", "fn", "mac_win", "ipad_bluetooth")
AFTER = BEFORE + ("boot_conversion", "startup_lang2", "early_input", "esc_lang2_first",
                  "startup_off", "startup_block", "manual_block", "settings_hold",
                  "settings_persist", "settings_led", "settings_matrix", "esc_pages",
                  "fn_h", "caps", "left_shift_space",
                  "right_shift_space", "hold_shift_space", "fn_caps",
                  "left_shift_digits", "right_shift_digits", "language_roundtrip",
                  "initial_english", "native_caps", "retain_english", "retain_korean",
                  "esc_sync", "esc_english", "ctrl_release", "esc_repeat", "esc_shortcuts", "esc_native",
                  "shortcuts", "mixed", "fast", "slow", "timeout_400ms",
                  "editing", "reconnect", "wake", "target_change", "led_battery")
OPTIONAL = ("other_bt_profiles", "dongle", "nkro_physical", "restore")
STATES = ("PASS", "FAIL", "BLOCKED", "NOT_TESTED")


def template(image):
    verify(image)
    # Keep the Notes observation separate from the firmware editing verdict.
    tab = dict.fromkeys(("notes_direct", "native_parity", "hid_order", "pages_direct"),
                        "NOT_TESTED")
    return dict(policy="esc-left-ctrl-sync", usb="3434:071A", image_sha256=hashlib.sha256(image).hexdigest(),
                ipad_os="", app="Notes", layout="Korean 2-set",
                before=dict(version="", keymap_sha256="", text=dict.fromkeys(STOCK, ""),
                            checks=dict.fromkeys(BEFORE, "NOT_TESTED")),
                after=dict(version="", keymap_sha256="", text=dict.fromkeys(TEXT, ""),
                           checks=dict.fromkeys(AFTER + OPTIONAL, "NOT_TESTED"),
                           editing_assessment=tab))


def validate(record, image, preflight):
    model = template(image)
    errors = []
    if not isinstance(record, dict):
        raise ValueError("expected a JSON object")
    for key in ("policy", "usb", "image_sha256", "app", "layout"):
        if record.get(key) != model[key]:
            errors.append(key)
    if not re.fullmatch(r"26(?:\.\d+)*", str(record.get("ipad_os", ""))):
        errors.append("ipad_os")
    previous = None
    for stage, cases in (("before", STOCK), ("after", TEXT)):
        if stage == "after" and preflight:
            break
        row = record.get(stage)
        if not isinstance(row, dict):
            errors.append(stage)
            continue
        version = "v1.0.1-ZK" if stage == "before" else "v1.0.2-ZK"
        if row.get("version") != version:
            errors.append(stage + ".version")
        digest = row.get("keymap_sha256")
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            errors.append(stage + ".keymap_sha256")
        if stage == "after" and digest != previous:
            errors.append("keymap changed")
        previous = digest
        if stage == "after":
            tab = row.get("editing_assessment")
            if not isinstance(tab, dict) or tab.get("notes_direct") not in ("PASS", "FAIL"):
                errors.append("after.editing_assessment.notes_direct")
            elif tab["notes_direct"] == "FAIL":
                for key in ("native_parity", "hid_order", "pages_direct"):
                    if tab.get(key) != "PASS":
                        errors.append("after.editing_assessment." + key)
        for group, expected in (("text", cases), ("checks", model[stage]["checks"])):
            values = row.get(group)
            if not isinstance(values, dict) or values.keys() != expected.keys():
                errors.append(stage + "." + group + " keys")
                continue
            for key, value in values.items():
                if group == "text":
                    ok = value == expected[key]
                elif stage == "after" and key in OPTIONAL:
                    ok = value in STATES and value != "FAIL"
                else:
                    ok = value == "PASS"
                if not ok:
                    errors.append(stage + "." + group + "." + key)
    return errors


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--template", action="store_true")
    group.add_argument("--preflight", type=Path)
    group.add_argument("--final", type=Path)
    args = parser.parse_args()
    try:
        data = args.image.read_bytes()
        if args.template:
            print(json.dumps(template(data), indent=2, ensure_ascii=False))
            return
        record = json.loads((args.preflight or args.final).read_bytes(), object_pairs_hook=unique)
        errors = validate(record, data, bool(args.preflight))
        if errors:
            raise SystemExit("Incomplete or failed: " + ", ".join(errors))
        if args.final:
            if record["after"]["editing_assessment"]["notes_direct"] == "FAIL":
                print("Notes Tab: FAIL (also in Native). HID order and Pages: PASS.")
            for name in OPTIONAL:
                print(name, record["after"]["checks"][name])
        print("Stock observations OK" if args.preflight else "Required observations OK")
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
