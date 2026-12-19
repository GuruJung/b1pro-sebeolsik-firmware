"""Check the compiled 071A bindings, input reports and GATT layout."""
from hashlib import sha256
from pathlib import Path
import re
from b1fw.uf2 import START, application, require
from scripts.uf2 import check_reports

OUT = Path("build/standalone")
# Hash of the four 82-position factory layers in the approved original
# build. Normalize the single Windows hold binding before comparing.
LAYERS = "2cc60eeea36dbfb0de95af9321c7ef7405aa1be6704196a125aaadab3e6e7be9"


def check_keymap(dts):
    layers = [[v.strip() for v in line.split("&")[1:]] for line in dts.splitlines()
              if line.count("&") == 82 and "bindings = <" in line]
    require(len(layers) == 4 and layers[3][68] == "out 0x9", "Expected Fn+Win")
    layers[3][68] = "long_press_fn_win 0x0 0x0"
    require(sha256(str(layers).encode()).hexdigest() == LAYERS, "Changed factory bindings")
    combo = re.findall(r"combo_xl\s*\{([^}]*)\}", dts)
    require(len(combo) == 1 and combo[0].split() == """
        timeout-ms = < 0x1f4 >;
        layers = < 0x1 0x3 >;
        key-positions = < 0x39 0x33 >;
        bindings = < &out 0x7 >;
    """.split(), "Expected Fn+X+L")
    require("ZM_MA" not in dts and "bindings = < &bootloader >;" in dts
            and all(f"bindings = < &bt_pair{i} >, < &bt_recon_{i} >;" in dts for i in range(3)),
            "Changed built-in macros")


def check_gatt(hog):
    # Primary service + two characteristics, then four attributes
    # (declaration/value/CCC/reference) per input report.
    service = hog.split("BT_GATT_SERVICE_DEFINE(", 1)[1].split(");", 1)[0]
    service = re.sub(r"//[^\n]*", "", service)
    inputs = re.findall(r"BT_GATT_CHARACTERISTIC\(BT_UUID_HIDS_REPORT,([^;]+?)"
                        r"BT_GATT_DESCRIPTOR\(BT_UUID_HIDS_REPORT_REF,[^&]*&(\w+)\)", service)
    require([name for _, name in inputs] ==
            ["input", "consumer_input", "mouse_input", "input_nkro", "output"], "HOG order")
    require([fields.count("BT_GATT_CCC(") for fields, _ in inputs] == [1, 1, 1, 1, 0],
            "HOG subscriptions")
    require(re.findall(r"hog_svc\.attrs\[(\d+)\]", hog) == ["5", "17", "9"],
            "HOG notification target")


def main():
    check_keymap((OUT / "zephyr.dts").read_text())
    check_gatt((OUT / "app/src/hog.c").read_text())
    uf2 = (OUT / "zmk.uf2").read_bytes()
    check_reports("standalone", uf2)
    payload = application(uf2)
    mapping = (OUT / "zmk.map").read_text().split("Linker script and memory map", 1)[-1]
    idle = re.findall(r"\.rodata\.b1_idle_mouse\s+(0x\w+)\s+0x6 app/libapp\.a\((\w+).c.obj\)",
                      mapping)
    require(sorted(obj for _, obj in idle) == ["hog", "usb_hid"], "Missing mouse read response")
    for address, _ in idle:
        pos = int(address, 16) - START
        require(pos >= 0 and payload[pos:pos+6] == bytes([4, 0, 0, 0, 0, 0]), "Non-idle mouse")
    for symbol in ("b1_block_win", "b1_binding_layer", "b1_control_edge", "b1_controls_reset",
                   "b1_get_report", "zmk_hog_send_keyboard_report", "zmk_hog_send_consumer_report"):
        require(".text." + symbol + "\n" in mapping, "Missing " + symbol)
    print("071A standalone bindings, GATT and idle mouse reports verified")


if __name__ == "__main__":
    main()
