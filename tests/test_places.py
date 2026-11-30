"""Places and trips (hub/hub_places.py), on six made-up weeks: home and work on weekdays by car, a park
most Saturdays until a fortnight ago, and a week away a thousand kilometres off. The car's Wi-Fi
reaches into the house, the way a real one in the drive does."""
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hub"))
import hub_places  # noqa: E402

HOME, WORK, PARK, AWAY = (33.60, -84.40), (33.78, -84.39), (33.65, -84.33), (42.0, -84.0)
CFG = {"stays": {"min_minutes": 8, "near_home_m": 350, "radius_m": 120, "travel_mps": 10, "merge_minutes": 30, "max_acc_m": 150}}
NOW = datetime(2026, 11, 30, 18, 0)


def pt(t, where, zone, **kw):
    return {"t": t.timestamp(), "lat": where[0], "lon": where[1], "acc": 10, "zone": zone, "aoi": None, **kw}


def drive(t0, a, b, minutes=30):
    return [pt(t0 + timedelta(minutes=m), (a[0] + (b[0] - a[0]) * m / minutes, a[1] + (b[1] - a[1]) * m / minutes), "not_home",
               ssid="Car", act="Automotive") for m in range(5, minutes, 5)]


def six_weeks(park_until_days=14, away_week=5):
    pts = []
    for back in range(42, -1, -1):
        day = (NOW - timedelta(days=back)).replace(hour=0, minute=0)
        if away_week * 7 <= back < away_week * 7 + 7:
            pts += [pt(day + timedelta(hours=h), AWAY, "not_home", addr="Hotel St, Far Town") for h in range(0, 24, 2)]
            continue
        pts += [pt(day + timedelta(hours=h), HOME, "home", ssid="Car" if h == 6 else "HomeNet") for h in range(0, 7)]
        if day.weekday() < 5 and (day + timedelta(hours=17)) < NOW:
            pts += drive(day + timedelta(hours=7), HOME, WORK)
            pts += [pt(day + timedelta(hours=7, minutes=30 + 30 * k), WORK, "Work") for k in range(18)]
            pts += drive(day + timedelta(hours=16, minutes=30), WORK, HOME)
            pts += [pt(day + timedelta(hours=17, minutes=10 * k), HOME, "home", ssid="HomeNet") for k in range(6)]
        elif day.weekday() == 5 and back >= park_until_days:
            pts += drive(day + timedelta(hours=9, minutes=30), HOME, PARK, 20)
            pts += [pt(day + timedelta(hours=10, minutes=15 * k), PARK, "not_home", addr="Park Rd, Town", act="Walking") for k in range(9)]
            pts += drive(day + timedelta(hours=12, minutes=15), PARK, HOME, 20)
        pts += [pt(day + timedelta(hours=h), HOME, "home", ssid="HomeNet") for h in range(18, 24) if day + timedelta(hours=h) < NOW]
    return sorted(pts, key=lambda p: p["t"])


def run(pts):
    segs = hub_places.segments(pts, CFG, HOME, hub_places.car_networks(pts))
    ids = {}

    def place_of(s):
        key = s["zone"] or (round(s["lat"], 2), round(s["lon"], 2))
        return ids.setdefault(key, len(ids) + 1)

    def info(pid):
        key = next(k for k, v in ids.items() if v == pid)
        return ("Work", "work") if key == "Work" else (None, None)

    return segs, hub_places.patterns(segs, place_of, info, NOW.timestamp(), HOME)


def test_the_car_is_found_by_its_wifi_and_home_isnt_broken_by_it():
    pts = six_weeks()
    assert hub_places.car_networks(pts) == {"Car"}
    segs, _ = run(pts)
    home_stays = [s for s in segs if s["kind"] == "stay" and s["home"]]
    assert all(s["end"] - s["start"] > 3600 for s in home_stays[:-1]), "a car parked in the drive isn't a drive"


def test_trips_have_a_mode_and_a_commute():
    segs, out = run(six_weeks())
    modes = {s["mode"] for s in segs if s["kind"] == "trip"}
    assert "car" in modes and "flight" in modes
    f = {x["key"]: x for x in out["facts"]}
    assert f["commute_to_work"]["text"].startswith("Getting to work took")
    assert f["commute_to_work"]["dir"] == "same"


def test_a_park_you_stopped_going_to_is_missed():
    _, out = run(six_weeks())
    missing = [x for x in out["facts"] if x["key"].startswith("missing_")]
    assert missing and missing[0]["text"].startswith("Not been to somewhere on Park Rd, Town in")
    assert missing[0]["vs"] == "it used to be about every 7 days"


def test_a_week_away_isnt_a_usual_week():
    _, out = run(six_weeks())
    away_week_start = (NOW - timedelta(days=42)).date().isoformat()
    assert len(out["usual_weeks"]) == 3 and away_week_start not in out["usual_weeks"]
    assert not any("Hotel St" in x["text"] for x in out["facts"]), "a trip's hotel isn't a place you stopped going to"


def test_today_is_a_timeline():
    _, out = run(six_weeks())
    kinds = [x["kind"] for x in out["today"]]
    assert kinds[0] == "stay" and "trip" in kinds
