#!/usr/bin/env python3
"""Weekly 티밀리 visitor stats from GoatCounter (site code t-millie).

The API token is NOT in this repo: the cloud environment adds it as a network
secret (Authorization: Bearer ...) to requests for t-millie.goatcounter.com.
Optional: GOATCOUNTER_TOKEN env var for running elsewhere.

Usage: python3 tools/stats.py            # last 7 full days (KST), plus the week before
"""
import json, os, sys, urllib.request, urllib.parse, datetime as dt

API = "https://t-millie.goatcounter.com/api/v0/"
KST = dt.timezone(dt.timedelta(hours=9))
TAB = {"tab/agenda": "경기 일정", "tab/month": "캘린더", "tab/info": "팬 정보"}


def get(path, **params):
    req = urllib.request.Request(API + path + ("?" + urllib.parse.urlencode(params) if params else ""),
                                 headers={"Content-Type": "application/json"})
    if os.environ.get("GOATCOUNTER_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GOATCOUNTER_TOKEN"])
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def week(end):
    start = end - dt.timedelta(days=7)
    rng = {"start": start.isoformat(), "end": end.isoformat()}
    total = get("stats/total", **rng)
    hits = get("stats/hits", limit=20, **rng).get("hits", [])
    refs = get("stats/toprefs", limit=5, **rng).get("stats", [])
    return {
        "range": f"{start:%m.%d} ~ {(end - dt.timedelta(days=1)):%m.%d}",
        "visitors": total.get("total_utc", total.get("total")),
        "pageviews": total.get("total_events", None),
        "tabs": {TAB.get(h["path"].lstrip("/"), h["path"]): h.get("count") for h in hits},
        "refs": [(r.get("name") or "직접 방문", r.get("count")) for r in refs],
        "raw_total": total,
    }


if __name__ == "__main__":
    today = dt.datetime.now(KST).replace(hour=0, minute=0, second=0, microsecond=0)
    out = {"this_week": week(today), "last_week": week(today - dt.timedelta(days=7))}
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
