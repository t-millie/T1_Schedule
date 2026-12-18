#!/usr/bin/env python3
"""Pull T1 matches from the LoL Esports schedule and merge them into schedule.json.

Runs daily in GitHub Actions (.github/workflows/sync.yml). Only items whose id starts
with "lol-" are managed here; tickets, goods, fan events and tournament notes that were
added by hand are left untouched.

Run from the repo root: python3 tools/sync_lol.py
"""
import json, sys, urllib.request, urllib.parse, datetime as dt, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = "https://esports-api.lolesports.com/persisted/gw/"
KEY = "0TvQnueqKa5mxJntVWt0w4LpLfEkrV1Ta8rQBb9Z"  # public key used by lolesports.com itself
TEAM = "T1"
KST = dt.timezone(dt.timedelta(hours=9))
INTL = ("msi", "worlds", "first_stand", "ewc_lol")
SINCE = dt.datetime(dt.datetime.now(KST).year - 1, 1, 1, tzinfo=KST)  # keep last season + this one
LCK_VENUE = "CHZZK 롤파크 (서울 종로구 그랑서울)"


def get(endpoint, **params):
    params.setdefault("hl", "ko-KR")
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"x-api-key": KEY, "User-Agent": "t1-schedule-fan-app"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["data"]


def leagues():
    """Korean and international leagues (LCK, LCK Cup, First Stand, MSI, Worlds...)."""
    out = {}
    for lg in get("getLeagues", hl="en-US")["leagues"]:  # English: region names are not translated
        region = (lg.get("region") or "").upper()
        if region in ("KOREA", "INTERNATIONAL") or lg.get("slug", "").startswith("lck") or lg.get("slug") in INTL:
            out[lg["id"]] = lg
    return out


def schedule(league_ids):
    """Current page plus a few newer pages (future matches)."""
    events, ids = [], ",".join(league_ids)
    data = get("getSchedule", leagueId=ids)["schedule"]
    events += data.get("events", [])
    older = data.get("pages", {}).get("older")
    newer = data.get("pages", {}).get("newer")
    for _ in range(6):
        if not newer:
            break
        data = get("getSchedule", leagueId=ids, pageToken=newer)["schedule"]
        events += data.get("events", [])
        newer = data.get("pages", {}).get("newer")
    # Older pages back to Jan 1 of last year, so past seasons keep their full results.
    since = SINCE
    for _ in range(40):
        if not older:
            break
        data = get("getSchedule", leagueId=ids, pageToken=older)["schedule"]
        page = data.get("events", [])
        events += page
        older = data.get("pages", {}).get("older")
        starts = [dt.datetime.fromisoformat(e["startTime"].replace("Z", "+00:00")) for e in page if e.get("startTime")]
        if not starts or min(starts) < since:
            break
    return events


def to_item(ev, league_info):
    m = ev.get("match") or {}
    teams = m.get("teams") or []
    codes = [t.get("code") for t in teams]
    if TEAM not in codes or len(teams) != 2:
        return None
    me = teams[codes.index(TEAM)]
    opp = teams[1 - codes.index(TEAM)]
    lg = ev.get("league") or {}
    slug = lg.get("slug", "")
    region = (league_info.get(slug, {}).get("region") or "").upper()
    intl = region == "INTERNATIONAL" or slug in INTL
    start = dt.datetime.fromisoformat(ev["startTime"].replace("Z", "+00:00")).astimezone(KST)
    strat = m.get("strategy") or {}
    item = {
        "id": f"lol-{m.get('id') or ev.get('id')}",
        "kind": "match",
        "cat": "intl" if intl else "league",
        "status": "confirmed",
        # The LCK Cup (Jan-Mar) is published under the LCK league; label it so fans can tell.
        "tour": " ".join(x for x in [("LCK컵" if slug == "lck" and start.month <= 3 else lg.get("name")), ev.get("blockName")] if x),
        "start": start.isoformat(timespec="minutes"),
        "opp": opp.get("name") if opp.get("code") != "TBD" else "미정",
        "oppCode": opp.get("code") if opp.get("code") not in (None, "", "TBD") else None,
        "bo": f"BO{strat['count']}" if strat.get("type") == "bestOf" and strat.get("count") else None,
        "streams": "intl_streams" if intl else "lck_streams",
        "source": f"https://lolesports.com/ko-KR/leagues/{slug}" if slug else "https://lolesports.com/ko-KR",
        "auto": True,
    }
    if not intl:
        item["venue"] = LCK_VENUE
        item["tickets"] = "lck_tickets"
    res = me.get("result") or {}
    ores = opp.get("result") or {}
    if ev.get("state") == "completed" and res.get("outcome") in ("win", "loss"):
        item["result"] = {"win": res["outcome"] == "win", "score": f"{res.get('gameWins', 0)}:{ores.get('gameWins', 0)}"}
    return {k: v for k, v in item.items() if v is not None}


def main():
    path = ROOT / "schedule.json"
    D = json.loads(path.read_text(encoding="utf-8"))
    try:
        lgs = leagues()
        by_slug = {lg["slug"]: lg for lg in lgs.values()}
        fetched = [x for x in (to_item(e, by_slug) for e in schedule(list(lgs))) if x and x["start"] >= SINCE.isoformat()[:10]]
    except Exception as e:  # API down: keep what we have
        print("LoL Esports API failed:", e)
        return 0
    old = {e["id"]: e for e in D["events"] if e["id"].startswith("lol-")}
    new = {e["id"]: e for e in fetched}
    for k, e in new.items():  # keep hand-added extras (vod, note, ticketNote) on auto items
        for extra in ("vod", "note", "ticketNote", "venue"):
            if extra in old.get(k, {}) and extra not in e:
                e[extra] = old[k][extra]
    old = {k: v for k, v in old.items() if v["start"] >= SINCE.isoformat()[:10]}
    merged = {**old, **new}  # matches that dropped off the API window stay as they were
    manual = [e for e in D["events"] if not e["id"].startswith("lol-")]
    D["events"] = manual + sorted(merged.values(), key=lambda e: e["start"])
    D["updated"] = dt.datetime.now(KST).isoformat(timespec="minutes")
    path.write_text(json.dumps(D, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    added = len(set(new) - set(old))
    print(f"T1 matches from API: {len(new)} (new {added}); total events: {len(D['events'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
