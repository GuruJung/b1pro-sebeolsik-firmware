"""Only one job uses the VM or each build directory at a time."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import subprocess
import time

os.environ.pop("B1FW_SIGNING_KEY", None)
out = Path("build/evaluation")
start = time.monotonic()
head = subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip()


def run(task):
    cmd = ("python3 " if task.endswith(".py") else "bash scripts/") + task
    log = out / (task.replace(" ", "_").replace("/", "_") + ".log")
    before = time.monotonic()
    print(cmd, flush=True)
    with log.open("w") as stream:
        try:
            rc = subprocess.run(cmd.split(), stdout=stream, stderr=subprocess.STDOUT,
                                timeout=1800).returncode
        except subprocess.TimeoutExpired:
            rc = 124
    return dict(command=cmd, duration_seconds=round(time.monotonic()-before,2),
                exit_code=rc, log=str(log))


def sequence(*tasks):
    return [run(t) for t in tasks]


with ThreadPoolExecutor(max_workers=2) as pool:
    host = pool.submit(sequence, "tests/unit/firmware_audit_test.py", "test-core.sh --sanitize",
                       "test-reference.sh --all", "build-mac.sh", "test-ipad-simulator.sh --verify")
    vm = sequence("check-environment.sh", "test-hid.sh --all", "build-firmware.sh baseline",
                  "build-firmware.sh sebeolsik390", "build-firmware.sh standalone",
                  "build-firmware.sh lang-probe", "verify-uf2.sh --all")
    results = host.result()+vm
ok = all(r["exit_code"] == 0 for r in results)
data = dict(command="bash scripts/eval.sh", result="PASS" if ok else "FAIL", feature_head=head,
            duration_seconds=round(time.monotonic()-start,2), timestamp=datetime.now(timezone.utc).isoformat(),
            runs=results, simulator="Fresh launch, rechecked previously captured iPadOS 26.5 HID observations",
            unverified=["Physical USB/BLE/2.4G", "Caps input source change", "bootloader and recovery",
                        "Standalone redistribution rights"])
(out/"results.json").write_text(json.dumps(data,indent=2)+"\n")
summary=["# 071A 로컬 검사", "", head, "", data["result"], ""]
for r in results:
    summary.append("- "+("성공" if not r["exit_code"] else "실패")+"  "+r["command"]+
                   f' ({r["duration_seconds"]}초)')
summary.extend(["", "가상 iPad는 앱을 새로 실행하고 기존 UIKit 키별 실측과 다시 대조했다.",
                "실물 연결, 한영 전환, 복구 및 플래싱, 재배포 권리 승인은 평가 범위 밖이다."])
(out/"summary.md").write_text("\n".join(summary)+"\n")
print("\n".join(summary))
raise SystemExit(0 if ok else 1)
