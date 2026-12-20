"""Upload one native manager to an existing GitHub draft. Never replace or retry."""
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import subprocess

REPO = "GuruJung/b1pro-sebeolsik-firmware"
TAG = "v1.1.0"
ARCHIVES = {target: f"b1fw-{TAG.removeprefix('v')}-{target}.zip"
            for target in ("macos-arm64", "macos-amd64", "windows-amd64")}


def request(path, data=None):
    # Fixed hosts only. Never forward credentials on a redirect or follow response URLs.
    upload = data is not None
    host = "uploads.github.com" if upload else "api.github.com"
    headers = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
               "User-Agent": "b1fw-draft-upload", "Accept": "application/vnd.github+json"}
    if upload:
        headers["Content-Type"] = "application/zip"
    conn = HTTPSConnection(host, timeout=60)
    try:
        conn.request("POST" if upload else "GET", f"/repos/{REPO}/{path}", data, headers)
        response = conn.getresponse()
        if response.status != (201 if upload else 200):
            raise SystemExit(f"GitHub HTTP {response.status}. 재실행 전에 초안을 확인하세요.")
        return json.load(response)
    finally:
        conn.close()


def validate_draft(draft_id, sha):
    if request("git/ref/heads/main")["object"]["sha"] != sha:
        raise SystemExit("원격 main이 바뀌었습니다.")
    if any(ref["ref"] == f"refs/tags/{TAG}" for ref in request(f"git/matching-refs/tags/{TAG}")):
        raise SystemExit("이미 태그가 있습니다.")
    draft = request(f"releases/{draft_id}")
    if (draft["id"] != int(draft_id) or draft["draft"] is not True or draft["prerelease"] is not False
            or draft["tag_name"] != TAG or draft["target_commitish"] != sha):
        raise SystemExit("지정한 커밋의 정식 릴리스 초안이 아닙니다.")
    assets = {item["name"]: item for item in draft["assets"]}
    if not assets.keys() <= set(ARCHIVES.values()) or len(assets) != len(draft["assets"]):
        raise SystemExit("초안에 예상하지 못한 파일이 있습니다.")
    return assets


def stage(sha, draft_id, target, head):
    if (os.environ["GITHUB_REPOSITORY"] != REPO or os.environ["GITHUB_REF"] != "refs/heads/main"
            or os.environ["GITHUB_EVENT_NAME"] != "workflow_dispatch"
            or not re.fullmatch("[a-f0-9]{40}", sha) or sha != os.environ["GITHUB_SHA"] or sha != head
            or not re.fullmatch("[1-9][0-9]*", draft_id) or target not in ARCHIVES):
        raise SystemExit("수동 배포 대상과 승인한 커밋을 확인하세요.")
    name = ARCHIVES[target]
    path = Path("build/cli") / name
    if not path.is_file() or path.is_symlink():
        raise SystemExit("검사한 관리자 ZIP을 찾을 수 없습니다.")
    data = path.read_bytes()
    digest = sha256(data).hexdigest()
    if not data or digest != os.environ["TESTED_SHA256"]:
        raise SystemExit("검사한 ZIP의 해시와 다릅니다.")
    if name in validate_draft(draft_id, sha):
        raise SystemExit("같은 이름의 파일을 덮어쓰지 않습니다.")
    receipt = request(f"releases/{draft_id}/assets?name={name}", data)
    asset = validate_draft(draft_id, sha).get(name)
    if (not asset or asset["id"] != receipt["id"] or asset["state"] != "uploaded"
            or asset["size"] != len(data) or asset["digest"] != f"sha256:{digest}"):
        raise SystemExit("업로드 결과가 불확실합니다. 재실행 전에 초안을 확인하세요.")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print(f"Draft {draft_id} · {sha}\n\n```\n{digest}  {name}\n```", file=summary)


if __name__ == "__main__":
    stage(os.environ["APPROVED_SHA"], os.environ["DRAFT_ID"], os.environ["TARGET"],
          subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
