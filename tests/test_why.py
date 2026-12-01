"""Why (hub/hub_why.py): forty made-up nights in which a bar evening really does mean falling asleep
an hour and a half later and the TV past the plan makes no difference. It should find the first,
not invent the second, and explain the nights and the week with them."""
import os
import random
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hub"))
import hub_why  # noqa: E402

END = datetime(2026, 11, 29)


def made_up(bar_recent=4):
    rng = random.Random(7)
    nights, stays = [], []
    for i in range(40):
        day = END - timedelta(days=39 - i)
        recent = i >= 33
        bar = (i % 9 == 0) if not recent else (i - 33) < bar_recent
        bed = 330 + rng.randint(-25, 25) + (90 if bar else 0) + (40 if day.weekday() in (4, 5) else 0)
        nights.append({"night": day.date().isoformat(), "wd": day.weekday(), "bed": bed, "up": 420, "hours": 7 - (1.5 if bar else 0),
                       "hrv": 50 - (10 if bar else 0) + rng.randint(-2, 2), "rhr": 54, "latency": 15,
                       "tv": 60 if i % 3 == 0 else 0, "pc": 0})
        t = day.timestamp()
        if bar:
            stays.append({"place": 7, "home": False, "far": False, "start": t + 20 * 3600, "end": t + 23.5 * 3600})
            stays.append({"place": "home", "home": True, "far": False, "start": t + 23.75 * 3600, "end": t + 31 * 3600})
        else:
            stays.append({"place": "home", "home": True, "far": False, "start": t + 17 * 3600, "end": t + 31 * 3600})
    label = lambda pid: "home" if pid == "home" else "The Local"
    kind = lambda pid: None if pid == "home" else "bar"
    return nights, stays, label, kind


def run(**kw):
    nights, stays, label, kind = made_up(**kw)
    return hub_why.why(nights, stays, [], label, kind, (END + timedelta(days=1)).timestamp())


def test_it_finds_what_a_bar_night_does_and_not_what_the_tv_doesnt():
    out = run()
    found = {(e["driver"], e["outcome"]) for e in out["effects"]}
    assert ("bar", "bed") in found and ("bar", "hrv") in found
    assert not any(d == "tv" for d, _ in found), "the TV made no difference, so it isn't claimed"
    bed = next(e for e in out["effects"] if (e["driver"], e["outcome"]) == ("bar", "bed"))
    assert 70 <= bed["diff"] <= 110


def test_a_late_night_says_where_you_were():
    out = run()
    late = [n for n in out["nights"] if n["off"] >= 30]
    assert late and any("The Local, a bar, until 11:30 PM" in r for r in late[0]["reasons"])


def test_the_week_is_put_down_to_the_extra_bar_nights():
    out = run()
    why = next(f for f in out["facts"] if f["key"] == "why_bedtime")
    assert why["text"].startswith("Likely why bedtime moved: at a bar 4 nights (usually")
    assert why["tone"] == "bad"


def test_too_few_nights_says_nothing():
    nights, stays, label, kind = made_up()
    out = hub_why.why(nights[:6], stays, [], label, kind, END.timestamp())
    assert out == {"facts": [], "nights": [], "effects": []}
