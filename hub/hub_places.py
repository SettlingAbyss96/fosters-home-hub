"""Places and trips from the journal's positions, and the patterns in them (hub/hub_journal.py serves
it as GET /patterns). The way Google's Timeline and Apple's Significant Locations are described to
work, done here with what the phone already sends (docs/journal.md has the reasoning):

  1. clean    positions worse than max_acc_m go, and so does a jump no car could make
  2. stays    a run of positions that stay put: the same zone, within radius_m of where the run
              started, or on the same Wi-Fi access point (which beats GPS indoors, where it wanders).
              A network that's mostly on while the phone says it's driving is the car's, and being
              on it away from home is never a stay, so a traffic jam isn't a visit (parked at
              home the car's Wi-Fi still reaches the phone, so there it means nothing)
  3. places   stays are matched to places the journal already keeps (zones, the map, areas of
              interest, somewhere with no name), so the same spot keeps the same name
  4. trips    whatever's between two stays: how far along the positions, how long, and how (the
              car, on foot, or just travelling), plus the grid squares it went through, about 280 m
              a side, so two trips between the same places can be told apart by their route
  5. patterns the last 7 days against a usual week of the 3 before: new places, ones you've stopped
              going to, how far from home you range (the radius of gyration, the spread of where you
              spend your time), driving and walking, the commute and its route, evenings out

Each pattern comes out as a line in the same shape as Home Assistant's sensor.lately facts (key,
pages, icon, text, vs, dir, tone, score), so the dashboard shows them the same way.
"""
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta

DAY = 86400.0
CELL_LAT, CELL_LON = 0.0025, 0.003
FAST_MPS = 70                       # faster than this between two positions is a bad position
P = ["places", "home"]


def dist(a_lat, a_lon, b_lat, b_lon):
    r = 6371000.0
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(h)))


def cell(lat, lon):
    return (round(lat / CELL_LAT), round(lon / CELL_LON))


def clean(points, max_acc):
    out = []
    for p in points:
        if p["lat"] is None or (p["acc"] or 0) > max_acc:
            continue
        if out:
            q = out[-1]
            dt = max(p["t"] - q["t"], 1)
            if dist(q["lat"], q["lon"], p["lat"], p["lon"]) / dt > FAST_MPS:
                continue
        out.append(p)
    return out


def car_networks(points):
    """A Wi-Fi network you're mostly on while the phone says it's driving"""
    seen, driving = Counter(), Counter()
    for p in points:
        s = p.get("ssid")
        if s and s not in ("Not Connected", "unknown", "unavailable"):
            seen[s] += 1
            driving[s] += p.get("act") == "Automotive"
    return {s for s, n in seen.items() if n >= 5 and driving[s] / n >= 0.4}


def segments(points, cfg, home, cars):
    """The positions as stays and the trips between them, oldest first"""
    s = cfg["stays"]
    pts = clean(points, s["max_acc_m"])

    def where(p):
        if p["zone"] == "home" or (home and dist(p["lat"], p["lon"], *home) < s["near_home_m"]):
            return "home"
        return p["zone"] if p["zone"] not in ("not_home", "", None) else None

    # the car's Wi-Fi reaches into the house from the drive, so it only means driving away from home
    # and the other zones
    def in_car(p):
        return p.get("ssid") in cars and where(p) is None

    stays, i = [], 0
    while i < len(pts):
        p = pts[i]
        if in_car(p):
            i += 1
            continue
        label, ap = where(p), p.get("bssid")
        ap = ap if ap and ap not in ("Not Connected", "unknown", "unavailable") else None
        j, lat, lon = i, p["lat"], p["lon"]
        while j + 1 < len(pts):
            q = pts[j + 1]
            if in_car(q):
                break
            ql = where(q)
            same_ap = ap is not None and q.get("bssid") == ap
            if label is not None:
                if ql != label and not same_ap:
                    break
            elif ql is not None or (dist(lat, lon, q["lat"], q["lon"]) > s["radius_m"] and not same_ap):
                break
            j += 1
            run = pts[i: j + 1]
            lat, lon = statistics.median(x["lat"] for x in run), statistics.median(x["lon"] for x in run)
        last = pts[j]
        nxt = pts[j + 1] if j + 1 < len(pts) else None
        end = last["t"] if nxt is None else max(last["t"], nxt["t"] - dist(last["lat"], last["lon"], nxt["lat"], nxt["lon"]) / s["travel_mps"])
        if label == "home" or end - p["t"] >= s["min_minutes"] * 60:
            run = pts[i: j + 1]
            aois = Counter(x["aoi"] for x in run if x["aoi"])
            addrs = Counter(x.get("addr") for x in run if x.get("addr"))
            stays.append({"addr": addrs.most_common(1)[0][0] if addrs else None, "kind": "stay", "start": p["t"], "end": end, "open": nxt is None, "lat": lat, "lon": lon,
                          "acc": statistics.median(x["acc"] or 0 for x in run), "zone": label if label not in (None, "home") else None,
                          "home": label == "home", "aoi": aois.most_common(1)[0][0] if aois else None})
        i = j + 1
    # the same place again within merge_minutes is one stay
    merged = []
    for st in stays:
        m = merged[-1] if merged else None
        if m and ((m["home"] and st["home"]) or (m["zone"] and m["zone"] == st["zone"])
                  or (not m["home"] and not m["zone"] and not st["home"] and not st["zone"]
                      and dist(m["lat"], m["lon"], st["lat"], st["lon"]) <= s["radius_m"])) \
                and st["start"] - m["end"] < s["merge_minutes"] * 60:
            m["end"], m["open"] = st["end"], st["open"]
        else:
            merged.append(st)
    # the trips between
    out = []
    for a, b in zip(merged, merged[1:]):
        out.append(a)
        path = [p for p in pts if a["end"] <= p["t"] <= b["start"]]
        way = [(a["lat"], a["lon"])] + [(p["lat"], p["lon"]) for p in path] + [(b["lat"], b["lon"])]
        km = sum(dist(*x, *y) for x, y in zip(way, way[1:])) / 1000
        mins = max((b["start"] - a["end"]) / 60, 1)
        acts = Counter(p.get("act") for p in path if p.get("act") not in (None, "Unknown", "Stationary"))
        kmh = km / (mins / 60)
        if km > 150 and kmh > 150:
            mode = "flight"
        elif mins > 180 and len(path) < 3:
            mode = "gap"                      # the phone said nothing for hours: how isn't known
        elif any(in_car(p) for p in path) or acts.get("Automotive") or kmh > 25:
            mode = "car"
        elif acts.get("Walking") or acts.get("Running") or (km / (mins / 60) < 7 and km < 5):
            mode = "foot"
        else:
            mode = "travel"
        cells = set()
        for (x0, y0), (x1, y1) in zip(way, way[1:]):
            n = max(1, int(dist(x0, y0, x1, y1) / 150))
            for k in range(n + 1):
                cells.add(cell(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n))
        out.append({"kind": "trip", "start": a["end"], "end": b["start"], "km": round(km, 1), "mode": mode, "cells": cells})
    if merged:
        out.append(merged[-1])
    return out


def gyration(stays):
    """The radius of gyration in km: how far, time-weighted, the places you spent time were from
    the middle of them all. A week at home and work is small; a week of going places is big"""
    w = [(max(s["end"] - s["start"], 60), s["lat"], s["lon"]) for s in stays]
    if not w:
        return 0.0
    tot = sum(x[0] for x in w)
    clat, clon = sum(x[0] * x[1] for x in w) / tot, sum(x[0] * x[2] for x in w) / tot
    return math.sqrt(sum(x[0] * dist(x[1], x[2], clat, clon) ** 2 for x in w) / tot) / 1000


def fact(key, icon, text, now, before, tol, better="", unit="", more="more", less="less", than="a usual week lately", scale=None, pages=P):
    d = now - before
    dir_ = "same" if abs(d) < tol else ("up" if d > 0 else "down")
    amt = abs(d)
    amt = (f"{amt:.1f}" if amt < 10 and unit.strip() in ("km", "h") else f"{round(amt)}") + unit
    if dir_ == "same":
        vs = f"about the same as {than}"
    elif before == 0:
        vs = f"none {than}"
    else:
        vs = f"{amt} {more if d > 0 else less} than {than}"
    tone = "neutral" if dir_ == "same" or not better else ("good" if dir_ == better else "bad")
    sc = 0 if dir_ == "same" else min(abs(d) / (scale or max(abs(before), tol * 2)), 3)
    return {"key": key, "pages": pages, "icon": icon, "text": text, "vs": vs, "dir": dir_, "tone": tone,
            "score": round(sc * (1.5 if tone == "bad" else 1), 2)}


def hm(minutes):
    h, m = divmod(int(round(minutes)) % 1440, 60)
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def clock(t):
    d = datetime.fromtimestamp(t)
    return hm(d.hour * 60 + d.minute)


def dur(m):
    m = round(m)
    return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")


def names(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


AWAY_KM = 150                       # further than this from home is a trip away, not your week


def patterns(segs, place_of, info, now, home=None, work_kind="work"):
    """The lines, today's timeline and the top places. place_of(stay) gives a place id, info(id)
    its name and kind (name None for somewhere with no name on the map).

    "Usual" is the median of three ordinary weeks before this one: a week with more than a day
    spent over AWAY_KM from home was a trip, and a trip's week says nothing about your habits, so
    it's skipped, looking back up to eight weeks for three that weren't"""
    wk0 = now - 7 * DAY
    stays = [s for s in segs if s["kind"] == "stay"]
    trips = [s for s in segs if s["kind"] == "trip"]
    for s in stays:
        s["place"] = "home" if s["home"] else place_of(s)
        s["far"] = home is not None and dist(s["lat"], s["lon"], *home) > AWAY_KM * 1000
    first_seen = {}
    for s in stays:
        first_seen.setdefault(s["place"], s["start"])
    weeks = [(wk0 - (k + 1) * 7 * DAY, wk0 - k * 7 * DAY) for k in range(8)]
    away = lambda w: sum(max(0, min(s["end"], w[1]) - max(s["start"], w[0])) for s in stays if s["far"]) > DAY
    base = [w for w in weeks if not away(w) and any(w[0] < s["end"] <= w[1] for s in stays)][:3] or weeks[:3]
    within = lambda xs, w: [x for x in xs if w[0] < x["end"] <= w[1]]
    usual = lambda fn: statistics.median(fn(w) for w in base)
    this = [s for s in stays if s["end"] > wk0]
    before = [s for w in base for s in within(stays, w)]
    f = []

    streets = defaultdict(Counter)
    for s in stays:
        if s.get("addr"):
            streets[s["place"]][s["addr"]] += 1

    def label(pid):
        if pid == "home":
            return "home"
        n, k = info(pid)
        if n:
            return n
        return f"somewhere on {streets[pid].most_common(1)[0][0]}" if streets[pid] else "somewhere with no name"

    # new places, and how many different ones
    out_this = {s["place"] for s in this if s["place"] != "home"}
    new = [p for p in out_this if first_seen[p] > wk0 and first_seen[p] > stays[0]["start"] + 7 * DAY]
    usual_n = usual(lambda w: len({s["place"] for s in within(stays, w) if s["place"] != "home"}))
    if this or before:
        named_new = [label(p) for p in new if info(p)[0]]
        rest = len(new) - len(named_new)
        txt = (f"{len(out_this)} different place{'' if len(out_this) == 1 else 's'} outside home this week"
               + (f", {len(new)} new" if new else ""))
        f.append(fact("places_count", "mdi:map-marker-multiple", txt, len(out_this), usual_n, 1.5, "", "", "more", "fewer",
                      scale=max(usual_n, 3)))
        if new:
            f.append({"key": "places_new", "pages": P, "icon": "mdi:map-marker-star",
                      "text": "New this week: " + names(named_new + ([f"{rest} with no name on the map"] if rest else [])),
                      "vs": "first time at each", "dir": "up", "tone": "good", "score": min(len(new) / 2, 2)})
    # places you've stopped going to: a regular before (seen in two or more of the five weeks before
    # this one), not seen for well past its usual gap
    by_place = defaultdict(list)
    for s in stays:
        if s["place"] != "home" and not s["far"] and info(s["place"])[1] != work_kind:
            by_place[s["place"]].append(s["start"])
    missing = []
    for pid, ts in by_place.items():
        ts = sorted(ts)
        weeks = {int((now - t) // (7 * DAY)) for t in ts if now - 42 * DAY < t <= wk0}
        if len(weeks) < 2 or len(ts) < 3:
            continue
        gaps = [(b - a) / DAY for a, b in zip(ts, ts[1:]) if (b - a) > DAY / 2]
        usual_gap = statistics.median(gaps) if gaps else 7
        since = (now - ts[-1]) / DAY
        if since > max(10, 2 * usual_gap):
            missing.append((since / max(usual_gap, 1), pid, since, usual_gap))
    for _, pid, since, gap in sorted(missing, reverse=True)[:2]:
        f.append({"key": f"missing_{pid}", "pages": P, "icon": "mdi:map-marker-question",
                  "text": f"Not been to {label(pid)} in {round(since)} days",
                  "vs": "it used to be about every " + (f"{round(gap)} days" if gap >= 2 else "day or two"),
                  "dir": "down", "tone": "neutral", "score": round(min(since / max(gap, 1) / 3, 2), 2)})
    # how far you range
    g_this = gyration(this)
    g_before = usual(lambda w: gyration(within(stays, w)))
    if this and before:
        f.append(fact("roaming", "mdi:radius-outline", f"Ranged about {g_this:.1f} km from the middle of your week",
                      g_this, g_before, max(1.0, g_before * 0.25), "", " km", "further", "less far",
                      scale=max(g_before, 2)))
    # driving and walking
    t_this = [t for t in trips if t["end"] > wk0]
    # time on the move: a drive's own length, unless it's far longer than the distance needs at town
    # speeds (35 km/h), which means a stop too short to show up as one is hiding in it
    def moving(t):
        h = (t["end"] - t["start"]) / 3600
        return min(h, t["km"] / 35 + 0.1) if t["mode"] == "car" else h

    for mode, key, icon, words in [("car", "driving", "mdi:car", "Driving"), ("foot", "walking", "mdi:walk", "On foot between places")]:
        a = sum(moving(t) for t in t_this if t["mode"] == mode)
        b = usual(lambda w: sum(moving(t) for t in within(trips, w) if t["mode"] == mode))
        km = sum(t["km"] for t in t_this if t["mode"] == mode)
        if a >= 0.1 or b >= 0.1:
            f.append(fact(key, icon, f"{words} {a:.1f} h this week" + (f", {round(km)} km" if mode == "car" and km else ""),
                          a, b, 1 if mode == "car" else 0.5, "" if mode == "car" else "up", " h", scale=max(b, 2)))
    # the commute: home to work and back, how long, when, and whether the route was the usual one
    work_ids = {p for p in {s["place"] for s in stays} if p != "home" and info(p)[1] == work_kind}
    seq = segs
    legs = defaultdict(list)
    for i in range(1, len(seq) - 1):
        a, t, b = seq[i - 1], seq[i], seq[i + 1]
        if t["kind"] == "trip" and a["kind"] == "stay" and b["kind"] == "stay" and t["mode"] in ("car", "foot", "travel")                 and t["end"] - t["start"] < 2.5 * 3600:
            if a.get("place") == "home" and b.get("place") in work_ids:
                legs["to_work"].append(t)
            elif a.get("place") in work_ids and b.get("place") == "home":
                legs["home"].append(t)
    for leg, words, icon in [("to_work", "Getting to work", "mdi:briefcase-clock"), ("home", "Getting home from work", "mdi:home-clock")]:
        ts = legs[leg]
        a = [t for t in ts if t["end"] > wk0]
        b = [t for w in base for t in within(ts, w)]
        if len(a) >= 1 and len(b) >= 2:
            ma = statistics.median((t["end"] - t["start"]) / 60 for t in a)
            mb = statistics.median((t["end"] - t["start"]) / 60 for t in b)
            f.append(fact(f"commute_{leg}", icon, f"{words} took {dur(ma)}", ma, mb, 5, "down", " min", "longer", "shorter",
                          than="usual", scale=max(mb * 0.3, 10)))
            seen = Counter(c for t in b for c in t["cells"])
            common = {c for c, n in seen.items() if n >= max(2, len(b) / 2)}
            if common:
                odd = [t for t in a if len(t["cells"] & common) / max(len(t["cells"] | common), 1) < 0.4]
                if odd:
                    f.append({"key": f"route_{leg}", "pages": P, "icon": "mdi:map-marker-path",
                              "text": f"A different way {'to work' if leg == 'to_work' else 'home'} {len(odd)} of {len(a)} times",
                              "vs": "against the route you usually take", "dir": "up", "tone": "neutral",
                              "score": round(len(odd) / len(a), 2)})
            if leg == "home":
                arr = lambda xs: statistics.median(((datetime.fromtimestamp(t["end"]).hour * 60 + datetime.fromtimestamp(t["end"]).minute)) for t in xs)
                aa, ab = arr(a), arr(b)
                f.append(fact("home_from_work", "mdi:home-import-outline",
                              f"Home from work around {hm(aa)}",
                              aa, ab, 20, "", " min", "later", "earlier", than="usual", scale=60))
    # evenings out: somewhere that isn't home after 9 PM
    def evenings(xs):
        days = set()
        for s in xs:
            if s["place"] == "home":
                continue
            st, en = datetime.fromtimestamp(s["start"]), datetime.fromtimestamp(s["end"])
            if en.hour >= 21 or en.hour < 4 or st.hour < 4 or (en - st) >= timedelta(hours=20):
                days.add((st - timedelta(hours=4)).date())
        return len(days)
    e_this, e_before = evenings(this), usual(lambda w: evenings(within(stays, w)))
    if this or before:
        f.append(fact("evenings_out", "mdi:weather-night", f"Out after 9 PM on {e_this} evening{'s' if e_this != 1 else ''}",
                      e_this, e_before, 1, "", "", "more", "fewer", scale=max(e_before, 2)))
    # friends' places (kind "friends" in journal.toml's [[places]]) and cafes: time with people and
    # the places you go for yourself are the first things a busy month squeezes out
    def kind_h(xs, kind):
        return sum((s["end"] - s["start"]) / 3600 for s in xs if s["place"] != "home" and info(s["place"])[1] == kind)

    def kind_n(xs, kind):
        return len([s for s in xs if s["place"] != "home" and info(s["place"])[1] == kind])

    # counted in visits, because dropping round for twenty minutes matters as much as a whole evening
    fr_this, fr_usual = kind_n(this, "friends"), usual(lambda w: kind_n(within(stays, w), "friends"))
    if fr_this or fr_usual:
        who = sorted({label(s["place"]) for s in this if s["place"] != "home" and info(s["place"])[1] == "friends"})
        h = kind_h(this, "friends")
        f.append(fact("friends", "mdi:account-heart-outline",
                      (f"{fr_this} visit{'' if fr_this == 1 else 's'} to friends this week ({names(who)}, {h:.1f} h)" if fr_this
                       else "No visits to friends' places this week"),
                      fr_this, fr_usual, 1, "", "", "more", "fewer", scale=max(fr_usual, 2)))
    cf_this, cf_usual = kind_n(this, "cafe"), usual(lambda w: kind_n(within(stays, w), "cafe"))
    if cf_this or cf_usual:
        where_ = sorted({label(s["place"]) for s in this if s["place"] != "home" and info(s["place"])[1] == "cafe"})
        f.append(fact("cafes", "mdi:coffee-outline", f"{cf_this} coffee shop visit{'' if cf_this == 1 else 's'} this week"
                      + (f" ({names(where_)})" if where_ else ""), cf_this, cf_usual, 1, "", "", "more", "fewer",
                      scale=max(cf_usual, 2)))
    # time at places with no name on the map that aren't yours: mostly other people's homes
    def unnamed_h(xs):
        return sum((s["end"] - s["start"]) / 3600 for s in xs if s["place"] != "home" and not s["far"]
                   and not info(s["place"])[0] and info(s["place"])[1] != work_kind)
    u_this, u_before = unnamed_h(this), usual(lambda w: unnamed_h(within(stays, w)))
    if u_this or u_before:
        f.append(fact("unnamed_time", "mdi:account-group-outline", f"{u_this:.1f} h at places with no name on the map",
                      u_this, u_before, 2, "", " h", than="a usual week (often someone's home)", scale=max(u_before, 3)))

    # today, for the timeline
    d0 = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    today = []
    for s in segs:
        if s["end"] < d0:
            continue
        if s["kind"] == "stay":
            today.append({"kind": "stay", "name": label(s["place"]), "start": max(s["start"], d0), "end": s["end"],
                          "open": s.get("open", False), "place_kind": None if s["place"] == "home" else info(s["place"])[1]})
        else:
            today.append({"kind": "trip", "mode": s["mode"], "km": s["km"], "start": max(s["start"], d0), "end": s["end"]})
    # the places you spend time at, the last four weeks
    tot = defaultdict(float)
    cnt_this, cnt_before = Counter(), Counter()
    for s in stays:
        if s["place"] == "home" or s["far"]:
            continue
        if s["end"] > now - 28 * DAY:
            tot[s["place"]] += (min(s["end"], now) - max(s["start"], now - 28 * DAY)) / 3600
        if s["end"] > wk0:
            cnt_this[s["place"]] += 1
    for s in before:
        if s["place"] != "home":
            cnt_before[s["place"]] += 1
    places = [{"name": label(p), "kind": info(p)[1], "hours_4w": round(h, 1), "visits_week": cnt_this[p],
               "visits_usual": round(cnt_before[p] / len(base), 1)} for p, h in sorted(tot.items(), key=lambda x: -x[1])[:10]]
    trips_away = sorted({(datetime.fromtimestamp(s["start"]).date().isoformat()) for s in stays if s["far"] and s["end"] > now - 56 * DAY})
    return {"facts": f, "today": today, "places": places, "usual_weeks": [datetime.fromtimestamp(w[0]).date().isoformat() for w in base],
            "away_days": trips_away}
