"""Instrument only build copies of the pinned 071A fork. Fail on source drift."""
from pathlib import Path
import re
import sys

src, out = map(Path, sys.argv[1:])


def splice(text, needle, new):
    if text.count(needle) != 1:
        raise SystemExit(f"071A hook mismatch: {needle!r}")
    return text.replace(needle, new)


scan = (src / "kscan.c").read_text()
scan = splice(scan, "    struct zmk_kscan_event ev = {",
              """    extern bool b1_scan_drop(uint32_t, uint32_t, bool);
    if (b1_scan_drop(row, column, pressed)) return;
    struct zmk_kscan_event ev = {""")
anchor = scan.index("#ifdef CONFIG_EN_FIX_CAPS_ALT_DEL", scan.index("if (position < 0)"))
scan = scan[:anchor] + """        extern bool b1_position_drop(int, bool);
        if (b1_position_drop(position, pressed)) continue;
""" + scan[anchor:]
(out / "b1_kscan.c").write_text(scan)

led = (src / "leds.c").read_text()
led, count = re.subn(r"^#define LED_BAT\s+4$", "", led, flags=re.MULTILINE)
if count != 1:
    raise SystemExit("071A battery LED moved")
led = "#define LED_BAT 4\n" + led
led = splice(led, "static void set_color(", "static void b1_driver_color(")
led = splice(led, "static void set_off(", '#include "feedback.inc"\nstatic void set_off(')
led = splice(led, "void leds_turnoff(void)\n{", "void leds_turnoff(void)\n{\n    b1_cancel_feedback();")
(out / "b1_leds.c").write_text(led)
