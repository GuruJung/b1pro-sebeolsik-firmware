"""Offline comparison of a signed release or personal backup with 071A readbacks."""
import argparse
from datetime import datetime
from pathlib import Path

from . import package, signature, uf2


def snapshots(*paths):
    items = [package.load(path, "backup") for path in paths]
    times = [datetime.strptime(item.info["backup"]["created_at"], "%Y-%m-%dT%H:%M:%SZ")
             for item in items]
    for i, (old, new) in enumerate(zip(items, items[1:])):
        if paths[i].samefile(paths[i + 1]) or times[i] >= times[i + 1]:
            raise ValueError("같은 파일이거나 백업 시각의 선후 관계를 확인할 수 없습니다.")
        if old.info["backup"]["board_id"] != new.info["backup"]["board_id"]:
            raise ValueError("백업의 Board-ID가 다릅니다.")
    return items


def compare_restore(source, before, after):
    target, previous, current = snapshots(source, before, after)
    if current.image != target.image:
        raise ValueError("복원 후 전체 코드가 원본 백업과 다릅니다.")
    size = len(uf2.application(current.image, backup=True))
    print(f"복원 후 전체 코드 영역 {size:,}바이트가 원본 백업과 일치합니다.")
    if previous.image == target.image:
        print("복원 전에도 같은 코드가 있어 새 기록 여부는 판별할 수 없습니다.")
    else:
        print("복원 전과 다른 코드입니다.")


def compare(release, before, after, key):
    target = package.load(release, "release", key)
    old, new = snapshots(before, after)
    # Block counts and padding differ between releases and full snapshots.
    app = uf2.application(target.image)
    previous = uf2.application(old.image, backup=True)
    current = uf2.application(new.image, backup=True)
    if not current.startswith(app):
        raise ValueError("사후 백업의 앱이 서명된 파일과 다릅니다.")
    if current[len(app):] != previous[len(app):]:
        raise ValueError("서명된 앱 범위 밖의 코드도 변경됐습니다. 차이를 확인하세요.")
    print(f"사후 앱 {len(app):,}바이트가 서명된 파일과 일치합니다.")
    if current == previous:
        print("설치 전에도 같은 앱이 있어 새 기록 여부는 판별할 수 없습니다.")
        print(f"전체 코드 영역 {len(current):,}바이트가 설치 전과 일치합니다.")
    else:
        changes = sum(a != b for a, b in zip(previous, current))
        print(f"앱이 설치 전과 다릅니다. 앱에서 {changes:,}바이트가 바뀌었고 나머지 코드 영역은 같습니다.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--release", type=Path)
    source.add_argument("--restore-source", type=Path)
    for arg in ("before", "after"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.restore_source:
            compare_restore(args.restore_source, args.before, args.after)
        else:
            compare(args.release, args.before, args.after, signature.embedded_key())
    except OSError:
        raise SystemExit("검사 파일을 읽을 수 없습니다.") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
