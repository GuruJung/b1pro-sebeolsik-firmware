"""071A slot audit, using DTS or four values transcribed from Launcher."""
import argparse
from pathlib import Path


def report(profile, slots):
    blocked = []
    for name, expected, base, fn in (("H", {"H", "KC_H", "KP 0X7000B"}, *slots[:2]),
                                      ("Caps", {"CAPS", "CAPSLOCK", "KC_CAPS", "KP 0X70039"}, *slots[2:])):
        ok = (base.strip().upper() in expected and
              fn.strip().upper() in {"TRANS", "TRNS", "KC_TRNS", "TRANSPARENT"})
        if not ok:
            blocked.append(name)
        print(f"{profile} Fn+{name}  " + ("사용 가능" if ok else
              f"충돌 또는 미확인, 새 기능 비활성으로 간주 · 기존 배정 유지 ({base}, {fn})"))
    return blocked


def from_dts(path, probe=False):
    layers = []
    maps = []
    for line in path.read_text().splitlines():
        if line.strip().startswith("map = <"):
            maps.append([int(cell, 0) for cell in line.split("<")[1].split(">")[0].split()])
        if "bindings = <" in line and line.count("&") == 82:
            layers.append([x.strip() for x in line.split("&")[1:]])
    if (len(maps) != 1 or len(maps[0]) != 82 or maps[0][77:] != list(range(0x800, 0x805))
            or any(cell >= 0x800 for cell in maps[0][:77])):
        raise SystemExit("Expected 071A switch and charger signals at positions 77..81")
    if len(layers) != 4:
        raise SystemExit("Expected four 82-key 071A layers")
    for index, profile in [(0, "Mac"), (2, "Win")]:
        report(profile, [layers[i][pos] for pos in (48,42) for i in (index,index+1)])
        for pos, expected in [(0, "kp 0x70029"), (31, "kp 0x70008"),
                              (51, "kp 0x7000f"), (72, f"mo 0x{index+1}")]:
            if layers[index][pos] != expected or layers[index+1][pos] != "trans":
                raise SystemExit(f"{profile} default control slot {pos} unavailable")
        print(f"{profile} Fn / E / L / Esc slots OK")
        if probe:
            for pos, code in [(39, "kp 0x7002f"), (40, "kp 0x70030")]:
                if layers[index][pos] != code or layers[index+1][pos] != "trans":
                    raise SystemExit(f"{profile} LANG test slot {pos} unavailable")
            print(f"{profile} Fn+[ / Fn+] test slots OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Launcher 화면에서 읽은 4개 위치를 입력합니다. 키보드와 통신하지 않습니다.")
    parser.add_argument("--probe", action="store_true")
    arg = parser.add_mutually_exclusive_group(required=True)
    arg.add_argument("--dts", type=Path)
    arg.add_argument("--launcher", nargs=4, metavar=("H", "FN_H", "CAPS", "FN_CAPS"))
    arg.add_argument("--selftest", action="store_true")
    opts = parser.parse_args()
    if opts.dts:
        from_dts(opts.dts, opts.probe)
    elif opts.launcher:
        report("Launcher", opts.launcher)
    else:
        assert report("test", ["H","TRNS","CAPS","TRANS"]) == []
        assert report("test", ["H","KC_X","KC_CAPS","TRNS"]) == ["H"]
        assert report("test", ["H","TRNS","KC_A","TRNS"]) == ["Caps"]
