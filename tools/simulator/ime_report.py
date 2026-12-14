"""Classify measured UIKit outcomes separately from the Mac transmission trace."""
import csv
import html
import io
import math
import statistics
from collections import Counter
from ime_device import read, save
from ime_trials import DELAYS, SCENES, language


def gap(pair):
    return round(pair[1]["down"] - pair[0]["up"], 3)


def classify(row):
    scene, case = row["scene"], row["case"]
    editor = scene == "editor"
    before, prior, after = row["before"], row["prior"], row["after"]
    field = "main" if editor else "side"
    if before[field] != "가" or language(before) != "ko" or before["focus"] != field:
        raise ValueError("invalid starting observation")
    keys = ["esc", row["route"]]
    if case != "A":
        keys.reverse()
    if [e["key"] for e in row["pair"]] != keys or row["delay"] != DELAYS[case]:
        raise ValueError("incorrectly labelled trial")
    if any(s["trial"] != before["trial"] or s["session"] != before["session"]
           or s["pid"] != before["pid"] or s["scene"] != scene or not s["active"]
           or s["interrupted"] for s in (before, prior, after)):
        raise ValueError("invalid observation identity")
    events = after["events"]
    if events[:len(prior["events"])] != prior["events"] or prior["events"][:len(before["events"])] != before["events"]:
        raise ValueError("non-contiguous event trace")
    observed = events[len(before["events"]):]
    suffix = events[len(prior["events"]):]
    literal = any("UIKeyInputEscape" in e[k] for e in [*events, prior, after] for k in ("main", "side"))
    esc = [e for e in observed if e["hid"] == 41 and e["event"] == "down"]
    closed = sum(e["event"] == "closed" for e in observed)
    ok_focus = prior["focus"] == after["focus"] == "main"
    esc_ok = (len(esc) == 1 and closed == int(not editor) and after["closed"] == (not editor)
              and ok_focus and (not editor or not any(e["event"] == "end" for e in observed)))
    kept = prior[field] == "가" and (editor or (prior["main"] == "" and after["side"] == "가"))
    downs = [e["hid"] for e in suffix if e["event"] == "down" and e["hid"] in (14, 21)]
    sent = bool(row["suffix"])
    hid_mismatch = sent and downs != [21, 14]
    # Two correct key-down events need not produce two characters. Count the
    # typed suffix separately. Korean composition is a language outcome.
    text = after["main"].removeprefix(prior["main"]).replace("UIKeyInputEscape", "")
    text_mismatch = (sent and language(after) == "en" and set(text) <= {"r", "k"}
                     and text != "rk")
    mismatch = hid_mismatch or text_mismatch
    expected = "가rk" if editor else "rk"
    english = language(after) == "en" and ok_focus and after["main"] == expected and bool(row["suffix"])
    issues = []
    for bad, label in ((not ok_focus, "focus"), (not esc_ok, "esc"), (literal, "literal"),
                       (not kept, "composition"), (not row["suffix"], "no-followup"),
                       (mismatch, "missing-or-duplicate"), (bool(row["suffix"]) and not english, "english")):
        if bad:
            issues.append(label)
    def stamp(name):
        return next((e["t"] for e in observed if e["event"] == name), None)
    # A Globe event may be consumed by the OS. Never manufacture an app-side gap.
    trigger = 145 if row["route"] == "eisu" else None
    first, second = (41, trigger) if case == "A" else (trigger, 41)
    release = next((e["t"] for e in observed if e["hid"] == first and e["event"] == "up"), None)
    arrival = next((e["t"] for e in observed if e["hid"] == second and e["event"] == "down"), None)
    actual = round(arrival - release, 3) if release is not None and arrival is not None else None
    text_at = next((e["t"] for e in suffix if e["main"] == expected and e["event"] == "text"), None)
    return dict(id=row["id"], scene=scene, case=case, route=row["route"], kind=row["kind"],
                goal_ms=DELAYS[case], mac_ms=gap(row["pair"]), app_ms=actual, english=english,
                escape=esc_ok, literal=literal, mismatch=mismatch, sent=sent,
                hid_mismatch=hid_mismatch, text_mismatch=text_mismatch,
                mode=after["mode"], main=after["main"], side=after["side"], focus=after["focus"],
                notification_at=stamp("mode-notification"), closed_at=stamp("closed"),
                refocus_at=stamp("refocus"), english_text_at=text_at, success=not issues,
                reason=", ".join(issues) or "OK")


LABELS = {"sidebar-auto": "사이드바 · 즉시 복귀", "sidebar-refocus": "사이드바 · 1초 후 선택",
          "editor": "일반 편집기"}


def timing(values):
    nums = sorted(n for n in values if n is not None)
    if not nums:
        return dict(count=0, median=None, p95=None)
    return dict(count=len(nums), median=round(statistics.median(nums), 2),
                p95=round(nums[math.ceil(len(nums)*.95)-1], 2))


def summarize(items):
    total = len(items)
    result = dict(n=total, mac=timing(r["mac_ms"] for r in items),
                  app=timing(r["app_ms"] for r in items))
    for k in ("success", "english", "escape", "literal", "sent", "mismatch"):
        n = sum(r[k] for r in items)
        denominator = result["sent"]["count"] if k == "mismatch" else total
        result[k] = dict(count=n, denominator=denominator,
                         pct=round(n*100/denominator, 2) if denominator else None)
    return result


def report(folder, manifest):
    caps = read(folder / "capabilities.json")
    env = read(folder / "environment.json")
    rows = []
    for key in sorted(manifest["completed"]):
        raw = read(folder / "trials" / (key + ".json"))
        if (raw["id"] != key or key[3:] != raw["scene"]+"-"+raw["case"] or
                (raw["kind"], raw["route"]) != (caps["kind"], caps["route"])):
            raise ValueError("mixed evidence")
        rows.append(classify(raw))
    errors = Counter(read(p)["reason"] for p in (folder / "interruptions").glob("*.json"))
    summary = dict(id=manifest["id"], status=manifest["status"], environment=env,
                   route=caps["route"], kind=caps["kind"], lang2=caps["lang2"],
                   total=summarize(rows), groups={}, errors=errors)
    label = f'{caps["kind"]} / {caps["route"]} · {caps["lang2"]}'
    note = ("가상 iPad에서 관측한 결과다. 실물 Bluetooth, RootShell 및 메모 앱 동작은 별도 확인이 필요하다.")
    if caps["kind"] != "LANG2_VERIFIED":
        note += " LANG2 전달이 확인되지 않아 이 실험으로 펌웨어 지연값을 정할 수 없다."
    samples = caps.get("samples", [])
    ko = [r for r in samples if r["start"] == "ko"]
    switched = sum(language(r["after"]) == "en" and r["after"]["main"] == r["before"]["main"]+"rk"
                   for r in ko)
    hid = sum(any(e["event"] == "down" and e["hid"] == 145 for e in r["after"]["events"])
              for r in samples)
    proof = (f"JIS 영수 키 예비 검사 {len(samples)}회 중 HID 145를 관측한 시행은 {hid}회다. "
             f"한글에서 시작해 영어로 전환되고 rk가 입력된 경우는 {switched}/{len(ko)}회다."
             if samples and ko else "JIS 영수 키 예비 검사를 완료하지 못했다.")
    summary["probe"] = dict(samples=len(samples), hid145=hid, korean_starts=len(ko), english=switched)
    info = (f'{manifest["status"]} · {len(rows)} / {manifest["target"] * len(SCENES) * len(DELAYS)}회 · '
            f'{env["xcode"].splitlines()[0]} · iPadOS 26.5 ({env["runtime"]})')
    intro = "A는 Esc를 먼저 보냈다. B~H는 언어 키를 먼저 보냈다. 간격은 첫 키 해제부터 다음 키 누름까지다."
    definition = ("영문 성공은 입력 언어와 rk 출력이 일치한 경우다. 전체 성공에는 포커스, Esc 동작, "
                  "조합 보존과 키 순서도 포함된다. 후속 입력을 보내지 못한 경우도 분모에 남긴다. "
                  "누락·중복은 후속 키를 보냈을 때 앱의 키 순서와 영문 출력 문자를 각각 검사한다.")
    head = ["조건","목표 ms","전체 성공","영문","Esc","문자열 삽입","누락·중복","미전송","Mac 중앙 / p95 ms","앱 중앙 / p95 ms"]
    reasons = {"focus":"포커스 이탈","esc":"Esc 동작","literal":"문자열 삽입","composition":"조합 변경",
               "no-followup":"후속 키 미전송","missing-or-duplicate":"키 또는 문자 누락·중복","english":"영문 불일치"}
    md = ["# 가상 iPad 입력 실험", "", label, "", info, "", note, "", proof, "", intro, "", definition, ""]
    parts = ["""<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>가상 iPad 입력 실험</title><style>
body{font:15px/1.6 -apple-system,sans-serif;background:#f2f5f8;color:#173044;margin:0}
main{max-width:1140px;margin:3em auto;padding:0 1.3em}h1{letter-spacing:-1px;margin:.3em 0}
section{margin:24px 0;padding:18px 22px;background:white;border-radius:14px;overflow:auto}
table{font-size:14px;font-variant-numeric:tabular-nums;width:100%;border-collapse:collapse;white-space:nowrap}
td,th{text-align:right;border-bottom:1px solid #e2e9ed;padding:9px 7px}th{color:#526679}
td:first-child,th:first-child{text-align:left}h2{margin-top:0;font-size:19px}
b{color:#006858}aside{margin:1.2em 0;padding:14px;background:#fff3d7;color:#6b4806;border-radius:10px}
summary{cursor:pointer}code{font-size:13px}small{color:#466179}
.bar{width:90px;border-radius:4px;background:#eef2f5;display:inline-block;vertical-align:middle;margin-right:8px}
i{height:9px;display:block;background:#168577;border-radius:4px}details{margin:.5em 0}
</style><main><small>B1 PRO &nbsp; / &nbsp; INPUT METHODS</small><h1>가상 iPad 입력 실험</h1>""",
             f"<b>{html.escape(label)}</b><p>{html.escape(info)}</p><aside>{note}</aside><p>{proof}</p><p>{intro}</p><p>{definition}</p>"]
    def fmt(t):
        return f'{t["median"]} / {t["p95"]}' if t["count"] else "미관측"
    for scene in SCENES:
        subset = [r for r in rows if r["scene"] == scene]
        a = [r for r in subset if r["case"] == "A"]
        b = [r for r in subset if r["case"] != "A"]
        summary.setdefault("scenes", {})[scene] = dict(escape_first=summarize(a), language_first=summarize(b))
        def fraction(group):
            return f'{sum(r["success"] for r in group)}/{len(group)}' if group else "—"
        detail = (f"전체 성공  ·  Esc 먼저 {fraction(a)}  ·  언어 키 먼저 {fraction(b)}  ·  "
                  f'포커스 이탈로 후속 입력을 보내지 않은 시행 {sum(not r["sent"] for r in subset)}회')
        md += ["## "+LABELS[scene], "", detail, "", "| "+" | ".join(head)+" |", "|"+"---|"*len(head)]
        parts.append("<section><h2>"+LABELS[scene]+"</h2><p>"+detail+"</p><table><tr>"+"".join(f"<th>{h}</th>" for h in head)+"</tr>")
        for case, delay in DELAYS.items():
            group = [r for r in rows if r["scene"] == scene and r["case"] == case]
            g = summarize(group)
            summary["groups"][scene+"-"+case] = g
            n = len(group)
            def rate(k):
                return f'{g[k]["count"]}/{n} ({g[k]["pct"]:g}%)' if n else "—"
            sent = g["sent"]["count"]
            misses = g["mismatch"]["count"]
            cells = [case,str(delay),rate("success"),rate("english"),rate("escape"),rate("literal"),
                     f"{misses}/{sent}" if sent else "—",str(n-sent),fmt(g["mac"]),fmt(g["app"])]
            md.append("| "+" | ".join(cells)+" |")
            cells[2] = f'<span class="bar"><i style="width:{g["success"]["pct"] or 0}%"></i></span>'+cells[2]
            parts.append("<tr>"+"".join(f"<td>{c}</td>" for c in cells)+"</tr>")
        parts.append("</table></section>")
        md.append("")
    target = manifest["target"]
    order = []
    for case in DELAYS:
        entries = [r for r in rows if r["case"] == case]
        if (target and all(summary["groups"][scene+"-"+case]["n"] == target for scene in SCENES)
                and all(r["success"] for r in entries)):
            order.append((timing(r["mac_ms"] for r in entries)["median"],case))
    summary["clean_conditions"] = [case for _,case in sorted(order)]
    status = (f"세 화면에서 각각 {target}회 모두 성공한 조건은 없다." if not order else
              f"세 화면에서 조건별 {target}회씩 모두 성공한 조건 (Mac 간격 중앙값 순) · "
              + ", ".join(summary["clean_conditions"]))
    if not target or len(rows) < target * len(SCENES) * len(DELAYS):
        status = "전체 실험이 끝나지 않아 일부 결과만 표시한다."
    foot = ("앱 간격은 두 HID 경계가 모두 명확할 때만 계산한다. OS에서 소비한 이벤트는 미관측으로 남긴다. "
            "Mac과 앱의 시계는 별도로 사용한다. 표본에서 실패가 없더라도 실제 환경의 무오류를 보장하지 않는다.")
    failure = "환경 중단 " + str(sum(errors.values())) + "건"
    if errors:
        failure += " · " + str(dict(errors))
    if caps.get("reason"):
        failure += " · " + caps["reason"]
    if manifest.get("change"):
        failure += " · " + manifest["change"]
    md.extend([status, "", foot, "", failure, "", "시행별 실제 결과와 실패 원인은 summary.csv에 기록한다."])
    parts.extend([f"<p>{status}</p><p>{foot}</p><p>{html.escape(failure)}</p>",
                  "<section><h2>실패 사례</h2>"])
    for r in rows:
        if not r["success"]:
            reason = ", ".join(reasons[k] for k in r["reason"].split(", "))
            parts.append("<details><summary>"+html.escape(r["id"]+" · "+reason)+"</summary><code>"+
                         html.escape(f'IME {r["mode"]} / focus {r["focus"]} / main {r["main"]!r} / side {r["side"]!r} / {r["mac_ms"]} ms')+"</code></details>")
    parts.append("</section></main></html>")
    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    save(folder / "summary.json", summary)
    save(folder / "summary.csv", output.getvalue())
    save(folder / "report.md", "\n".join(md)+"\n")
    save(folder / "report.html", "\n".join(parts))
    print(folder, label, info)
