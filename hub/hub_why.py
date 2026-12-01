"""Why: what was going on the days before the nights that went differently (hub/hub_journal.py serves it
inside GET /patterns). Trends say a bedtime moved; this says what moved it, as far as the house saw.

Home Assistant sends the nights (the sleep log: when you fell asleep, for how long, HRV, resting heart
rate, how long it took, the planned bedtime and the minutes of TV and computer past it) and the
mornings (POST /nights). This joins each night to the places and trips of that day (hub_places.py):

  drivers   for each night, what was true that evening: out after 9 PM, home after 11, a bar, out to
            eat, a friend's, a coffee shop after 2 PM, a gym or a park, work past 6:30, the TV on or
            the computer in use past the planned bedtime, away from home, a Friday or Saturday night.
            In use means real keyboard or mouse input in the last 5 minutes and not input the house
            caused itself (binary_sensor.computer_in_use): a screen left on or woken by Windows says
            nothing about you, so it isn't counted
  effects   what each one tends to do, from your own history: the nights with it against the nights
            without, compared like with like (weekend nights against weekend nights, weeknights
            against weeknights, because a Saturday is late for its own reasons) and kept only when
            there are at least three nights each way and the difference is at least one and a half
            times its standard error and big enough to matter. Forty nights is a small sample, so it
            says "tends to", gives the counts, and drops anything it can't stand behind
  nights    the last seven, each against your usual, with the drivers that were there and point the
            same way, in plain words ("out until 1:10 AM at Twain's, a bar; home at 1:25")
  why       for this week's bedtime against a usual week: which drivers happened more often, times
            what each tends to do, biggest first

It's association, not proof. Nobody's randomly assigning bar nights. But it's the same question you'd
ask yourself looking back at the week, with the week actually in front of it.
"""
import math
import statistics
from collections import defaultdict
from datetime import datetime, timedelta

DAY = 86400.0
P = ["sleep", "home"]
# the outcomes, how much of a difference matters, and which way is better
OUTCOMES = {"bed": (20, "down", "asleep {amt} {dir}", ("later", "earlier")),
            "hours": (0.3, "up", "{amt} {dir} sleep", ("more", "less")),
            "hrv": (3, "up", "HRV {amt} {dir}", ("higher", "lower")),
            "rhr": (2, "down", "resting heart rate {amt} {dir}", ("higher", "lower")),
            "latency": (5, "down", "{amt} {dir} to fall asleep", ("longer", "quicker"))}
# when two drivers explain the same nights equally well (a bar night is also out late), the more
# specific one is taken first
SPECIFIC = ["bar", "friends", "eat_out", "cafe_pm", "work_late", "travel", "tv", "pc", "active", "home_late", "out_late"]
WORDS = {"out_late": "out after 9 PM", "home_late": "home after 11 PM", "bar": "at a bar", "eat_out": "out to eat in the evening",
         "friends": "at a friend's in the evening", "cafe_pm": "a coffee shop after 2 PM", "active": "a gym or a park",
         "work_late": "at work past 6:30 PM", "tv": "the TV on past the planned bedtime",
         "pc": "on the computer past the planned bedtime", "travel": "away from home", "weekend": "a Friday or Saturday night"}


def hm(minutes):
    h, m = divmod(int(round(minutes)) % 1440, 60)
    return f"{h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def clock(t):
    d = datetime.fromtimestamp(t)
    return hm(d.hour * 60 + d.minute)


def dur(m):
    m = abs(round(m))
    return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")


def amount(o, v):
    if o == "bed" or o == "latency":
        return dur(v)
    if o == "hours":
        return f"{abs(v):.1f} h"
    return f"{abs(round(v))} {'ms' if o == 'hrv' else 'bpm'}"


def drivers(n, stays, trips, label, kind):
    """What was true the day and evening before night n (a sleep log line). stays have place, far,
    home, start, end; label(place) and kind(place) name them"""
    base = datetime.fromisoformat(n["night"]).timestamp()
    day0, eve, late = base + 6 * 3600, base + 17 * 3600, base + 21 * 3600
    asleep = base + 18 * 3600 + n["bed"] * 60
    out = [s for s in stays if not s["home"] and s["end"] > day0 and s["start"] < asleep]
    k = lambda s: kind(s["place"])
    d, said = {}, {}

    def note(key, text):
        d[key] = True
        said.setdefault(key, text)

    for s in out:
        if s["far"] and s["end"] > asleep - 3600:
            note("travel", "away from home")
        if s["end"] > late and not s["far"]:
            note("out_late", f"out until {clock(min(s['end'], asleep))} at {label(s['place'])}")
        if k(s) == "bar" and s["end"] > eve:
            note("bar", f"{label(s['place'])}, a bar, until {clock(min(s['end'], asleep))}")
        if k(s) == "restaurant" and s["start"] > base + 18 * 3600 - 1800:
            note("eat_out", f"dinner at {label(s['place'])}")
        if k(s) == "friends" and s["end"] > eve:
            note("friends", f"at {label(s['place'])} until {clock(min(s['end'], asleep))}")
        if k(s) == "cafe" and s["start"] > base + 14 * 3600:
            note("cafe_pm", f"{label(s['place'])} at {clock(s['start'])}")
        if k(s) in ("gym", "outdoors"):
            note("active", label(s["place"]))
        if k(s) == "work" and s["end"] > base + 18.5 * 3600:
            note("work_late", f"at work until {clock(s['end'])}")
    home_now = [s for s in stays if s["home"] and s["start"] <= asleep <= s["end"] + 1800]
    if home_now and home_now[0]["start"] > base + 23 * 3600 and home_now[0]["start"] > day0 + 3600:
        note("home_late", f"home at {clock(home_now[0]['start'])}")
    if (n.get("tv") or 0) >= 20:
        note("tv", f"the TV {dur(n['tv'])} past the plan")
    if (n.get("pc") or 0) >= 20:
        note("pc", f"on the computer {dur(n['pc'])} past the plan")
    if n.get("wd") in (4, 5):
        d["weekend"] = True
    return d, said


def effects(rows):
    """rows: (drivers dict, outcomes dict). The difference each driver makes to each outcome, like
    with like on weekend. Drivers come together (a bar night is also out late, and happens to be a TV
    night), so it's done one at a time: the strongest driver first, its difference taken out of those
    nights, then whatever still explains what's left, until nothing does. A driver that only looked
    like it mattered because it shares nights with a real one drops out that way. Kept only when
    there are at least three nights each way and the difference is at least one and a half times its
    standard error and big enough to matter"""
    out = []
    keys = [k for k in WORDS if k != "weekend"]
    for o, (meaningful, _, _, _) in OUTCOMES.items():
        idx = [i for i, r in enumerate(rows) if r[1].get(o) is not None]
        if len(idx) < 8:
            continue
        resid = {i: rows[i][1][o] for i in idx}
        sd = statistics.pstdev(resid.values()) or 1
        chosen = set()
        while True:
            best = None
            for key in keys:
                if key in chosen:
                    continue
                num = den = 0.0
                n1 = n0 = 0
                for wk in (True, False):
                    a = [resid[i] for i in idx if bool(rows[i][0].get("weekend")) == wk and rows[i][0].get(key)]
                    b = [resid[i] for i in idx if bool(rows[i][0].get("weekend")) == wk and not rows[i][0].get(key)]
                    n1, n0 = n1 + len(a), n0 + len(b)
                    if a and b:
                        w = 1 / (1 / len(a) + 1 / len(b))
                        num += w * (statistics.fmean(a) - statistics.fmean(b))
                        den += w
                if n1 < 3 or n0 < 3 or not den:
                    continue
                diff = num / den
                se = sd * math.sqrt(1 / n1 + 1 / n0)
                if abs(diff) >= meaningful and abs(diff) >= 1.5 * se:
                    cand = (round(abs(diff) / se, 1), -SPECIFIC.index(key), key, diff, n1, n0)
                    best = max(best, cand) if best else cand
            if not best:
                break
            strength, _, key, diff, n1, n0 = best
            chosen.add(key)
            for i in idx:
                if rows[i][0].get(key):
                    resid[i] -= diff
            out.append({"driver": key, "outcome": o, "diff": round(diff, 2), "with": n1, "without": n0, "strength": strength})
    return sorted(out, key=lambda e: -e["strength"])


def effect_text(e):
    o = OUTCOMES[e["outcome"]]
    more, less = o[3]
    what = o[2].format(amt=amount(e["outcome"], e["diff"]), dir=more if e["diff"] > 0 else less)
    return f"{WORDS[e['driver']][0].upper() + WORDS[e['driver']][1:]}: {what}", f"{e['with']} nights with it, {e['without']} without"


def why(nights, stays, trips, label, kind, now):
    """The lines, the last few nights explained, and the effects (see the top of this file)"""
    nights = [n for n in nights if (n.get("hours") or 0) > 2 and n.get("bed") is not None]
    if len(nights) < 10:
        return {"facts": [], "nights": [], "effects": []}
    rows, said_by_night = [], {}
    for n in nights:
        d, said = drivers(n, stays, trips, label, kind)
        outcomes = {"bed": n["bed"], "hours": n.get("hours"), "hrv": n.get("hrv") or None, "rhr": n.get("rhr") or None,
                    "latency": n.get("latency")}
        rows.append((d, outcomes))
        said_by_night[n["night"]] = said
    eff = effects(rows)
    by = defaultdict(dict)
    for e in eff:
        by[e["driver"]][e["outcome"]] = e["diff"]

    # the last seven nights, each against the four weeks before it
    recent = []
    for i, n in enumerate(nights[-7:]):
        idx = len(nights) - 7 + i
        before = nights[max(0, idx - 28): idx]
        if len(before) < 5:
            continue
        same = [b for b in before if (b.get("wd") in (4, 5)) == (n.get("wd") in (4, 5))] or before
        usual = statistics.median(b["bed"] for b in same)
        off = n["bed"] - usual
        said = said_by_night[n["night"]]
        # only a night that moved gets reasons. A late one gets everything that was there and keeps
        # you up (whether or not the history has proved it yet: one evening out is still the reason
        # for that evening); an early one gets what's been seen to bring sleep on
        if abs(off) < 30:
            reasons = []
        elif off > 0:
            reasons = [said[k] for k in said if k != "active" and by.get(k, {}).get("bed", 1) > 0]
        else:
            reasons = [said[k] for k in said if by.get(k, {}).get("bed", 0) < 0 or k == "active"]
        if abs(off) >= 30 and not reasons:
            reasons = ["nothing the house saw (a phone in bed doesn't show up)"]
        day = datetime.fromisoformat(n["night"])
        recent.append({"night": n["night"], "day": day.strftime("%a"), "asleep": hm(n["bed"] + 1080), "off": round(off),
                       "hours": n.get("hours"), "reasons": reasons})

    # this week's bedtime against a usual week: which drivers happened more, times what they do
    facts = []
    week, base = rows[-7:], rows[-35:-7]
    if len(base) >= 10:
        parts = []
        for key, ef in by.items():
            if "bed" not in ef:
                continue
            a = sum(1 for r in week if r[0].get(key)) / len(week)
            b = sum(1 for r in base if r[0].get(key)) / len(base)
            contrib = (a - b) * ef["bed"]
            if abs(contrib) >= 8:
                parts.append((contrib, key, round(a * len(week)), b * 7, ef["bed"]))
        parts.sort(key=lambda x: -abs(x[0]))
        if parts:
            c, key, n_a, n_b, ef = parts[0]
            more = ", ".join(f"{WORDS[k]} {na} night{'s' if na != 1 else ''} (usually {nb:.0f})" for _, k, na, nb, _ in parts[:3])
            facts.append({"key": "why_bedtime", "pages": P, "icon": "mdi:head-lightbulb-outline",
                          "text": "Likely why bedtime moved: " + more,
                          "vs": f"{WORDS[key]} tends to mean falling asleep {dur(ef)} {'later' if ef > 0 else 'earlier'}",
                          "dir": "up" if c > 0 else "down", "tone": "bad" if c > 0 else "good",
                          "score": round(min(abs(c) / 30, 3), 2)})
    for e in eff[:4]:
        text, vs = effect_text(e)
        good = OUTCOMES[e["outcome"]][1]
        facts.append({"key": f"effect_{e['driver']}_{e['outcome']}", "pages": ["sleep"], "icon": "mdi:function-variant",
                      "text": text, "vs": vs, "dir": "up" if e["diff"] > 0 else "down",
                      "tone": "good" if (e["diff"] > 0) == (good == "up") else "bad", "score": 0})
    return {"facts": facts, "nights": recent,
            "effects": [{**e, "text": effect_text(e)[0], "counts": effect_text(e)[1]} for e in eff[:8]]}
