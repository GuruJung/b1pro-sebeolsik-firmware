"""Derive a read-only app overlay exclusively from the reviewed Keychron tree."""
from hashlib import sha1, sha256
from pathlib import Path
import os
import re
import subprocess

PIN = "c284513085c005edf5f9a52b28c8090cc6ed01d2"
WORK = Path(".local/sources/usjis/workspace/firmware")
OUT = Path("build/standalone")
KEYMAP = "boards/shields/keychron/b1n/us/keychron_b1_usn.keymap"


def require(ok, detail):
    if not ok:
        raise SystemExit(f"Standalone source mismatch: {detail}")


def transform(files):
    def edit(name, start, end=None, replacement=""):
        src = files[name].decode()
        require(src.count(start) == 1, (name, start))
        left, rest = src.split(start)
        if end:
            require(end in rest, (name, end))
            rest = rest[rest.index(end):]
        files[name] = (left + replacement + rest).encode()

    # Zephyr drops false CLI symbols during a CMake regeneration. Set
    # the board defaults in the overlay so both clean and cached builds agree.
    edit("Kconfig", 'config ZMK_LAUNCHER\n    bool "enable via dynamic setting"\n    default y',
         replacement='config ZMK_LAUNCHER\n    bool "enable via dynamic setting"\n    default n')
    edit("boards/arm/keychron/keychron_defconfig", "CONFIG_USB_HID_DEVICE_COUNT=2",
         replacement="CONFIG_USB_HID_DEVICE_COUNT=1")
    edit("CMakeLists.txt", "add_subdirectory_ifdef(CONFIG_ZMK_LAUNCHER", "zephyr_cc_option(",
         """target_sources(app PRIVATE /project/firmware/standalone/controls.c
                           /project/firmware/standalone/reject.c)
target_include_directories(app PRIVATE /project/firmware/standalone)
target_compile_definitions(app PRIVATE B1_STANDALONE)
""")
    # Leave Esc boot and the default OS momentary layer to the board. Only
    # the factory switch report and the optional Caps remap depend on VIA.
    scan = "src/kscan.c"
    edit(scan, "bool dip_switch_update_user(", "struct zmk_kscan_event {")
    edit(scan, "    // report mac/win dip status.", "    if (!keyboard_ready)")
    edit(scan, "extern bool caps_ctrl_swap;")
    edit(scan, "        if(caps_ctrl_swap)", '        {\n            LOG_ERR("pos:')
    tail = b"#include <zephyr/settings/settings.h>\nlpm_settings_t"
    require(files["src/activity.c"].count(tail) == 1, "activity")
    files["src/activity.c"] = files["src/activity.c"].split(tail)[0]
    ble = "src/ble.c"
    edit(ble, "int load_immediate_value(", "\n", '#include "controls.h"')
    edit(ble, "#if CONFIG_ZMK_LAUNCHER", "    k_work_init_delayable(&factory_recover_work")
    files[ble] = files[ble].replace(b"load_immediate_value(", b"b1_read_setting(")
    macro = "src/behaviors/behavior_macro.c"
    edit(macro, "#if 0\nvoid send_char(", "enum behavior_macro_mode")
    edit(macro, "void dynamic_keymap_macro_send(", "static int on_macro_binding_pressed(")
    edit(macro, '    if(memcmp(binding->behavior_dev,"ZM_MA"', "    return ZMK_BEHAVIOR_OPAQUE;",
         "    queue_macro(event.position, cfg->bindings, trigger_state, binding);\n")

    # Route both edges of the default bindings directly to our 3s timer.
    # ZMK's ordinary 500 ms X+L combo window and BT/boot macros are unchanged.
    edit(KEYMAP, "    ZMK_MACRO(change,", "    ZMK_MACRO(en_bootloader,")
    edit(KEYMAP, "    ZMK_MACRO1(MA,", "    long_press_recover:")
    edit(KEYMAP, "    long_press_change:", "    long_press_bootloader:")
    edit(KEYMAP, "    long_press_fn_win:", "    combos1 {")
    edit(KEYMAP, "&long_press_change 0 0", replacement="&out OUT_FN")
    edit(KEYMAP, "/*        \n        combo_b {", "        combo_t0 {")
    edit(KEYMAP, "&long_press_fn_win 0 0", replacement="&out OUT_FN_WIN")

    outputs = "src/behaviors/behavior_outputs.c"
    edit(outputs, "static uint8_t fn_win_lock;", "void bt_24g_switch_pulldown", '#include "controls.h"\n')
    edit(outputs, "bool keyboard_os_is_mac(void);")
    edit(outputs, "void save_fn_win_lock(uint8_t winlock);")
    edit(outputs, "bool get_fn_win_lock(void)", "static int on_keymap_binding_pressed")
    edit(outputs, "        do_f1_f13_fn_exchange();", replacement="        b1_control_edge(false, true);")
    edit(outputs, "    case OUT_FN_WIN: {", "    default:", """    case OUT_FN_WIN:
        b1_control_edge(true, true);
        return 0;
""")
    edit(outputs, "    case OUT_FN_WIN:\n        return 0;", replacement="""    case OUT_FN:
    case OUT_FN_WIN:
        b1_control_edge(binding->param1 == OUT_FN_WIN, false);
        return 0;""")
    # Filter the physical GUI key at keymap dispatch instead of changing
    # modifier counts. Board switches must also work with Fn held.
    edit("src/hid.c", "bool get_fn_win_lock(void);")
    edit("src/hid.c", "    if(get_fn_win_lock()", "    explicit_modifier_counts[modifier]++;")
    keymap = "src/keymap.c"
    edit(keymap, '#include "./launcher/launcher.h"', "struct zmk_behavior_binding * get_zmk_keymap")
    edit(keymap, "int zmk_keymap_apply_position_state(", replacement=
         '#include "controls.h"\nint zmk_keymap_apply_position_state(')
    edit(keymap, "    struct zmk_behavior_binding binding = zmk_keymap[layer][position];",
         replacement="""    if (b1_block_win(layer, position, pressed)) return ZMK_BEHAVIOR_OPAQUE;
    uint8_t row_layer = b1_binding_layer(layer, position, pressed);
    struct zmk_behavior_binding binding = zmk_keymap[row_layer][position];""")
    edit(keymap, "        zmk_keymap_active_behavior_layer[position] = _zmk_keymap_layer_state;",
         replacement="""        if (position == 77) zmk_keymap_layer_deactivate(1);
        zmk_keymap_active_behavior_layer[position] =
            position >= 77 ? 0 : _zmk_keymap_layer_state;""")
    edit(keymap, "    if (pressed) {\n        if (position == 77)", replacement=
         "    if (position == 77 && !pressed) zmk_keymap_layer_deactivate(3);\n"
         "    if (pressed) {\n        if (position == 77)")

    ep = "src/endpoints.c"
    edit(ep, '#include "./launcher/mousekey.h"')
    edit(ep, "int zmk_hog_send_mouse_report(report_mouse_t *report);")
    edit(ep, "    case HID_USAGE_GEN_BUTTON:\n        mousekey_send();\n        return 0;")
    edit(ep, "int host_mouse_send(", "ZMK_LISTENER(endpoint_listener")
    hog = "src/hog.c"
    edit(hog, '#include "./launcher/mousekey.h"', replacement='#include "mouse.h"')
    edit(hog, "    report_mouse_t report = mousekey_get_report();", "\n}",
         """    return bt_gatt_attr_read(conn, attr, buf, len, offset,
                             b1_idle_mouse + 1, sizeof(b1_idle_mouse) - 1);""")
    edit(hog, "K_MSGQ_DEFINE(zmk_hog_mouse_msgq,", "int zmk_hog_init(")
    require(re.findall(rb"hog_svc.attrs\[(\d+)\]", files[hog]) == [b"5", b"17", b"9"], hog)
    edit("src/usb_hid.c", "static const struct hid_ops ops = {", replacement="""#include "mouse.h"
static int b1_get_report(const struct device *dev, struct usb_setup_packet *setup,
                         int32_t *len, uint8_t **data) {
    if (setup->wValue != (0x100 | ZMK_HID_REPORT_ID_MOUSE) ||
        zmk_usb_protocol != HID_PROTOCOL_REPORT) return -ENOTSUP;
    *len = MIN(setup->wLength, sizeof(b1_idle_mouse));
    *data = (uint8_t *)b1_idle_mouse;
    return 0;
}
static const struct hid_ops ops = {
    .get_report = b1_get_report,""")


def regular_files(root):
    require(not root.is_symlink(), root)
    for path in root.rglob("*"):
        require(not path.is_symlink(), path)
        if not path.is_dir():
            require(path.is_file() and path.stat().st_nlink == 1, path)
            yield path


def main():
    root = WORK / "zmk"
    for path in [root, *root.parents, OUT.parent, OUT, WORK / "build", WORK / "build/b1-standalone"]:
        require(not path.is_symlink(), path)
    list(regular_files(OUT))
    require(not (OUT / "app/src/launcher").exists(), "unexpected Launcher directory")
    cache = WORK / "build/b1-standalone"
    # Zephyr itself creates syscall directory links into the SDK include tree.
    # Reject other aliases before Ninja can read or write a foreign cache.
    for path in cache.rglob("*"):
        if path.is_symlink():
            target = Path(os.readlink(path))
            require(path.parent == cache / "zephyr/misc/generated/syscalls_links" and
                    target.is_relative_to("/workspace/zephyr/include") and ".." not in target.parts,
                    path)
        elif not path.is_dir():
            require(path.is_file() and path.stat().st_nlink == 1, path)
    require((cache / "build.ninja").exists() == (cache / "CMakeCache.txt").exists(),
            "incomplete build cache")
    repo = ["git", "-C", str(root)]
    require(subprocess.check_output(repo + ["rev-parse", "HEAD"]).decode().strip() == PIN, PIN)
    tree = subprocess.check_output(repo + ["ls-tree", "-r", PIN, "--", "app"], text=True)
    blobs = {line.split("\t")[1]: line.split()[2] for line in tree.splitlines()}
    files = {}
    for path in regular_files(root / "app"):
        data = path.read_bytes()
        digest = sha1(b"blob %d\0" % len(data) + data).hexdigest()
        require(blobs.pop(str(path.relative_to(root)), None) == digest, path)
        name = str(path.relative_to(root / "app"))
        if not name.startswith(("src/launcher/", "src/dfu/")):
            files[name] = data
    require(not blobs, "missing files")
    transform(files)
    app = OUT / "app"
    # An incremental generation may only replace a known intact previous
    # overlay. Never follow links, reuse manually edited files or prune extras.
    stamp = OUT / "generated.sha256"
    prior = {str(p.relative_to(app)): p.read_bytes() for p in regular_files(app)}

    def sums(contents):
        return "".join(f"{sha256(contents[n]).hexdigest()}  {n}\n" for n in sorted(contents))

    if app.exists():
        require(stamp.is_file() and stamp.read_text() == sums(prior) and prior.keys() == files.keys(),
                "modified generated app")
    else:
        require(not stamp.exists(), "missing generated app")
    for name, data in files.items():
        if prior.get(name) != data:
            dest = app / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    stamp.write_text(sums(files))


if __name__ == "__main__":
    main()
