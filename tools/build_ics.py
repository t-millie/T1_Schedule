#!/usr/bin/env python3
"""Build subscribable calendar feeds (cal/*.ics) from schedule.json.

Run from the repo root: python3 tools/build_ics.py
"""
import json, datetime as dt, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
KST = dt.timezone(dt.timedelta(hours=9))
D = json.loads((ROOT / "schedule.json").read_text(encoding="utf-8"))

def title(e):
    if e.get("kind") == "match":
        t = f"T1 vs {e.get('oppCode') or e.get('opp') or '미정'}"
        r = e.get("result")
        return t + (f" ({'승' if r.get('win') else '패'} {r.get('score','')})" if r else "")
    if e.get("kind") == "ticket":
        return "🎫 " + (e.get("title") or f"{e.get('tour','')} 티켓 오픈")
    return e.get("title") or e.get("tour") or "T1 일정"

def esc(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

def link(v):
    v = D.get("links", {}).get(v) if isinstance(v, str) else v
    if isinstance(v, list):
        return " / ".join(f"{x['name']} {x['url']}" for x in v)
    return f"{v['name']} {v['url']}" if v else ""

def vevent(e, stamp):
    s = dt.datetime.fromisoformat(e["start"]).astimezone(dt.timezone.utc)
    lines = ["BEGIN:VEVENT", f"UID:{e['id']}@t1-milly", f"DTSTAMP:{stamp}", f"SUMMARY:{esc(title(e))}"]
    if e.get("allDay"):
        sd = dt.datetime.fromisoformat(e["start"]).astimezone(KST).date()
        ed = dt.datetime.fromisoformat(e.get("end") or e["start"]).astimezone(KST).date() + dt.timedelta(days=1)
        lines += [f"DTSTART;VALUE=DATE:{sd:%Y%m%d}", f"DTEND;VALUE=DATE:{ed:%Y%m%d}"]
    else:
        hours = {"BO1": 1.5, "BO3": 3, "BO5": 5}.get(e.get("bo"), 3 if e.get("kind") == "match" else 0.5)
        en = dt.datetime.fromisoformat(e["end"]).astimezone(dt.timezone.utc) if e.get("end") else s + dt.timedelta(hours=hours)
        lines += [f"DTSTART:{s:%Y%m%dT%H%M%SZ}", f"DTEND:{en:%Y%m%dT%H%M%SZ}",
                  "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{esc(title(e))}", "TRIGGER:-PT30M", "END:VALARM"]
    loc = e.get("venue") or e.get("place")
    if loc:
        lines.append(f"LOCATION:{esc(loc)}")
    desc = [e.get("tour"), e.get("bo"), e.get("phase"), e.get("price"), e.get("note"),
            ("생중계: " + link(e["streams"])) if e.get("streams") and e.get("kind") == "match" else None,
            ("예매: " + link(e["tickets"])) if e.get("tickets") else None, "비공식 팬 제작 · 티밀리"]
    lines.append("DESCRIPTION:" + esc("\n".join(x for x in desc if x)))
    if e.get("source"):
        lines.append(f"URL:{e['source']}")
    return lines + ["END:VEVENT"]

FEEDS = {
    "all": ("티밀리 · T1 전체 일정", lambda e: True),
    "matches": ("티밀리 · T1 경기", lambda e: e.get("kind") in ("match", "event")),
    "tickets": ("티밀리 · T1 티켓팅", lambda e: e.get("kind") == "ticket"),
    "events": ("티밀리 · T1 굿즈·이벤트", lambda e: e.get("kind") in ("goods", "fan", "bday")),
}
# Player birthdays: this year and next, as all-day items.
_y = dt.date.today().year
D["events"] += [{"id": f"bday-{b['md']}-{y}", "kind": "bday", "title": f"{b['name']} 생일", "allDay": True,
                 "start": f"{y}-{b['md']}T00:00+09:00"} for b in D.get("birthdays", []) for y in (_y, _y + 1)]
stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = ROOT / "cal"
out.mkdir(exist_ok=True)
for name, (cal_name, keep) in FEEDS.items():
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//t1-milly//KO", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:{cal_name}", "X-WR-TIMEZONE:Asia/Seoul", "REFRESH-INTERVAL;VALUE=DURATION:PT6H"]
    for e in D["events"]:
        if e.get("start") and keep(e):
            lines += vevent(e, stamp)
    lines.append("END:VCALENDAR")
    (out / f"{name}.ics").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
# One file per dated item, for "애플 캘린더에 추가" buttons.
single = out / "e"
single.mkdir(exist_ok=True)
for f in single.glob("*.ics"):
    f.unlink()
for e in D["events"]:
    if e.get("start"):
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//t1-milly//KO", "METHOD:PUBLISH"] + vevent(e, stamp) + ["END:VCALENDAR"]
        (single / f"{e['id']}.ics").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
print("built", ", ".join(f"cal/{n}.ics" for n in FEEDS))
