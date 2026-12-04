"""The car, kept on the Hub next to the journal (hub/hub_journal.py serves it as POST /car and
GET /car). Home Assistant sends a snapshot whenever the car's data changes (packages/car.yaml): the
battery, the plug, the charging, the odometer, the locks, the outside temperature and the car's last
trip. The car's own cloud only ever says what it is right now, so the history is kept here, and the
journal's own trips from the phone say where each drive went.

  snapshots   one row each time something about the car changed, or once an hour if nothing did
  journeys    the car's short-term trip memory, one row per trip id. The car keeps adding to the same
              trip until it's been parked a couple of hours, so a run to the shop and back with a stop
              in between is one journey and the numbers on it grow as it goes
  charges     a plug in to a plug out, out of the snapshots: from what to what, when it finished, how
              long it sat there after that (the idle fees), how fast it went, and where
  drives      a journey with the legs the phone saw in it (hub_places.segments), so it gets a from and
              a to. A drive in the phone with no journey in the car was somebody else's car
  usual       driving a day, by weekday, from the odometer, and from the phone's drives for the days
              before the car's data started
  battery     the efficiency lately and in the cold, the range that makes at today's temperature, and
              how much the battery really holds, from each drive's energy against the charge it took

Everything is kept in km and kWh, the way the car reports it, and turned into the house's units on
the way out. docs/car.md has the reasoning.
"""
import json
import statistics
from collections import defaultdict
from datetime import datetime, timedelta

import hub_places

DAY = 86400.0
KM_PER_MI = 1.609344
# the defaults for journal.toml's [car]: usable_kwh is what the battery holds new (leave it out and
# charges come out in % only), the reserve is what you'd never want to arrive with, and the margin
# covers a day that's longer than usual
CAR = {"usable_kwh": None, "reserve_km": 25.0, "margin": 1.3}
# a stop the phone saw in the middle of one of the car's trips that's this long or more splits it in two
SPLIT_MIN = 15
P = ["car"]
KEEP_DRIVES, KEEP_CHARGES = 12, 8


def tables(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS car (
            t REAL PRIMARY KEY, seen REAL, soc REAL, range_km REAL, odo_km REAL, plug INTEGER, state TEXT,
            power REAL, type TEXT, locked INTEGER, open TEXT, temp_c REAL);
        CREATE TABLE IF NOT EXISTS car_trips (
            id TEXT PRIMARY KEY, end REAL, km REAL, minutes REAL, kwh100 REAL, kmh REAL, start_km REAL,
            first REAL, temp_c REAL);
    """)


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def when(x):
    """An ISO time or seconds since 1970, as seconds"""
    if x in (None, "", "unknown", "unavailable"):
        return None
    v = num(x)
    if v is not None:
        return v
    try:
        return datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def to_km(v, units):
    return None if v is None else (v * KM_PER_MI if units == "mi" else v)


def to_c(v, tunit):
    return None if v is None else ((v - 32) / 1.8 if "F" in (tunit or "") else v)


# -- in ---------------------------------------------------------------------------------------------
def add(db, s):
    """A snapshot from Home Assistant. Kept when something changed, or an hour on"""
    t = when(s.get("t"))
    if t is None:
        raise ValueError("t")
    units = s.get("units") or "km"
    row = {"t": t, "seen": when(s.get("seen")), "soc": num(s.get("soc")), "range_km": to_km(num(s.get("range")), units),
           "odo_km": to_km(num(s.get("odo")), units), "plug": None if s.get("plug") is None else int(bool(s.get("plug"))),
           "state": s.get("state"), "power": num(s.get("power")), "type": s.get("type"),
           "locked": None if s.get("locked") is None else int(bool(s.get("locked"))),
           "open": json.dumps(sorted(s.get("open") or [])), "temp_c": to_c(num(s.get("temp")), s.get("tunit"))}
    if row["soc"] is None and row["odo_km"] is None:
        raise ValueError("no battery or odometer: the car's data isn't there")
    last = db.execute("SELECT * FROM car ORDER BY t DESC LIMIT 1").fetchone()
    same = last is not None and all(
        (last[k] == row[k]) if k not in ("power", "odo_km") else (round(last[k] or 0, 1) == round(row[k] or 0, 1))
        for k in ("soc", "plug", "state", "power", "odo_km", "locked", "open"))
    kept = False
    if not (same and t - last["t"] < 3600):
        db.execute("INSERT OR REPLACE INTO car VALUES (:t, :seen, :soc, :range_km, :odo_km, :plug, :state, :power, :type, "
                   ":locked, :open, :temp_c)", row)
        kept = True
    trip = s.get("trip") or {}
    tid, end = trip.get("id"), when(trip.get("end"))
    if tid not in (None, "", "unknown") and end is not None and num(trip.get("km")) is not None:
        old = db.execute("SELECT first, temp_c FROM car_trips WHERE id = ?", (str(tid),)).fetchone()
        db.execute("INSERT OR REPLACE INTO car_trips VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (str(tid), end, num(trip.get("km")), num(trip.get("minutes")), num(trip.get("kwh100")),
                    num(trip.get("kmh")), num(trip.get("start_km")), old["first"] if old else t,
                    old["temp_c"] if old and old["temp_c"] is not None else row["temp_c"]))
    db.commit()
    return kept


# -- charges ----------------------------------------------------------------------------------------
def charges(rows, usable_kwh=None):
    """Plug in to plug out, oldest first. Times are when the house saw it, so up to one fetch late"""
    out, cur, prev = [], None, None
    for r in rows:
        if r["plug"] is None:
            continue
        if r["plug"] and cur is None:
            socs = [x for x in ((prev or {}).get("soc"), r["soc"]) if x is not None]
            cur = {"start": r["t"], "soc0": min(socs) if socs else None,
                   "soc1": r["soc"], "peak_kw": 0.0, "charged": False, "done": None, "dc": False, "end": None,
                   "temp_c": r["temp_c"]}
        if cur is not None:
            if r["plug"]:
                if r["soc"] is not None:
                    cur["soc1"] = max(cur["soc1"] or 0, r["soc"])
                cur["peak_kw"] = max(cur["peak_kw"], r["power"] or 0)
                if (r["type"] or "").lower() == "dc":
                    cur["dc"] = True
                if r["state"] == "charging":
                    cur["charged"], cur["done"] = True, None
                elif cur["charged"] and cur["done"] is None:
                    cur["done"] = r["t"]
            else:
                cur["end"] = r["t"]
                out.append(cur)
                cur = None
        prev = r
    if cur is not None:
        out.append(cur)
    for c in out:
        c["dc"] = c["dc"] or c["peak_kw"] > 22
        added = (c["soc1"] or 0) - (c["soc0"] or 0)
        c["added_pct"] = max(0.0, added)
        c["kwh"] = round(c["added_pct"] / 100 * usable_kwh, 1) if usable_kwh else None
        c["idle_min"] = round((c["end"] - c["done"]) / 60) if c["end"] and c["done"] else None
    return out


# -- drives -----------------------------------------------------------------------------------------
def anchor(journeys, rows):
    """The car stamps a trip when it reports it, and that can be hours after the drive (a car that's
    been asleep, the integration reloaded), so the odometer says when it really was. The trip ends at
    start_km + km, so it ended between the last snapshot short of that and the first one at it, and
    started after the last snapshot at or below its start. `win` is that window, with None for an end
    the snapshots don't reach, and the trip's end moves back to the odometer's if that's earlier"""
    odo = [(r["t"], r["odo_km"]) for r in rows if r.get("odo_km") is not None]
    out = []
    for j in journeys:
        j = dict(j)
        if odo and j.get("start_km") is not None and j.get("km"):
            end_km = j["start_km"] + j["km"] - 0.5
            hi = next((t for t, o in odo if o >= end_km), None)
            lo = max((t for t, o in odo if o <= j["start_km"] + 0.5 and (hi is None or t < hi)), default=None)
            if hi is not None:
                j["win"] = (lo, hi)
                j["end"] = min(j["end"], hi)
        out.append(j)
    return sorted(out, key=lambda x: x["end"])


def window(j):
    """Where a journey's legs can be: the odometer's window give or take a fetch, or else back from
    when the car stamped it, by its own minutes and the couple of hours it keeps a trip open"""
    lo, hi = j.get("win") or (None, None)
    if hi is not None and lo is not None:
        return lo - 900, hi + 900
    end = j["end"] if hi is None else min(j["end"], hi)
    return end - ((j["minutes"] or 0) + 150) * 60, end + 900


def drives(journeys, segs):
    """Each journey with the phone's legs in it: a leg belongs to the first journey that ended
    after it (give or take a fetch), and not to the one before. The car keeps one trip going until
    it's been parked a couple of hours, so a run to the shop and back is one trip to the car, and
    wherever the phone stopped for SPLIT_MIN or more in the middle of one it's split into drives
    there, the distance and the minutes shared out by the phone's legs and the kWh per 100 km the
    trip's average for each"""
    legs = [s for s in segs if s["kind"] == "trip" and s["mode"] == "car"]
    stays = [s for s in segs if s["kind"] == "stay"]
    out, prev_end = [], 0.0
    for j in sorted(journeys, key=lambda x: x["end"]):
        a, b = window(j)
        mine = [g for g in legs if prev_end < g["end"] <= b and g["start"] >= a]
        if not mine:
            out.append({**j, "legs": [], "from": None, "to": None, "stops": [], "start": j["end"] - (j["minutes"] or 0) * 60})
            prev_end = max(prev_end, j["end"])
            continue
        groups = [[mine[0]]]
        for g in mine[1:]:
            if g["start"] - groups[-1][-1]["end"] >= SPLIT_MIN * 60:
                groups.append([g])
            else:
                groups[-1].append(g)
        km_all = sum(g.get("km") or 0 for g in mine)
        min_all = sum(g["end"] - g["start"] for g in mine)
        for grp in groups:
            share = (sum(g.get("km") or 0 for g in grp) / km_all if km_all
                     else sum(g["end"] - g["start"] for g in grp) / min_all if min_all else 1 / len(groups))
            share_t = sum(g["end"] - g["start"] for g in grp) / min_all if min_all else share
            before = [s for s in stays if s["end"] <= grp[0]["start"] + 60]
            after = [s for s in stays if s["start"] >= grp[-1]["end"] - 60]
            d = {**j, "legs": grp, "part": len(groups) > 1,
                 "km": j["km"] * share if j.get("km") is not None else None,
                 "minutes": j["minutes"] * share_t if j.get("minutes") is not None else None,
                 "from": before[-1] if before else None, "to": after[0] if after else None,
                 "stops": [s for s in stays if grp[0]["end"] - 60 <= s["start"] and s["end"] <= grp[-1]["start"] + 60],
                 # the phone's times, since the car's stamp is when it reported the trip
                 "start": grp[0]["start"], "end": grp[-1]["end"]}
            out.append(d)
        prev_end = max(prev_end, mine[-1]["end"])
    return out


def mine(legs, journeys):
    """The phone's car legs that were this car (or are from before the car's data started)"""
    if not journeys:
        return legs
    first = min(j["first"] or j["end"] for j in journeys)
    out = []
    for g in legs:
        if g["end"] < first - 3600:
            out.append(g)
        elif any(window(j)[0] <= g["start"] and g["end"] <= window(j)[1] for j in journeys):
            out.append(g)
    return out


# -- usual driving ----------------------------------------------------------------------------------
def local_day(t):
    return datetime.fromtimestamp(t).date()


def daily_km(rows, legs, now, days=42, since=None):
    """km a day for the last `days` days: the odometer where there is one, and the phone's drives
    for the time before it started (a little longer than the phone makes them, since the line
    between positions is straighter than the road). None for a day there's nothing to go on"""
    today = local_day(now)
    odo = [(r["t"], r["odo_km"]) for r in rows if r["odo_km"] is not None]
    first = odo[0][0] if odo else None
    leg_km = defaultdict(float)
    for g in legs:
        if first is None or g["end"] < first:
            leg_km[local_day(g["end"])] += g["km"] * 1.1

    def at(t):
        v = [x for tt, x in odo if tt <= t]
        return v[-1] if v else None

    out = {}
    for k in range(days, -1, -1):
        d = today - timedelta(days=k)
        start = datetime.combine(d, datetime.min.time()).timestamp()
        end = min(start + DAY, now)
        a, b = at(start), at(end)
        if a is None and b is not None:
            a = odo[0][1]                     # the odometer started part way through the day
        km = max(0.0, b - a) if a is not None and b is not None else 0.0
        known = (since is not None and end > since) or (first is not None and end > first)
        out[d] = km + leg_km.get(d, 0.0) if known else None
    return out


def usual(days_km, now):
    """A usual day, a usual one of tomorrow's weekday, and this week against a usual week"""
    today = local_day(now)
    past = {d: v for d, v in days_km.items() if d < today and v is not None}
    if len(past) < 7:
        return None
    last28 = [v for d, v in past.items() if (today - d).days <= 28]
    tomorrow = today + timedelta(days=1)
    same = [v for d, v in sorted(past.items()) if d.weekday() == tomorrow.weekday()][-4:]
    week = sum(v for d, v in days_km.items() if v is not None and 0 <= (today - d).days < 7)
    weeks = []
    for w in (1, 2, 3):
        vals = [v for d, v in days_km.items() if v is not None and 7 * w <= (today - d).days < 7 * (w + 1)]
        if len(vals) == 7:
            weeks.append(sum(vals))
    return {"day_km": statistics.mean(last28) if last28 else None,
            "tomorrow_km": statistics.median(same) if len(same) >= 3 else (statistics.mean(last28) if last28 else None),
            "week_km": week, "usual_week_km": statistics.median(weeks) if weeks else None, "weeks": len(weeks)}


# -- the battery ------------------------------------------------------------------------------------
def efficiency(journeys, now, days=28):
    """kWh/100 km, by distance, over drives of 3 km or more"""
    js = [j for j in journeys if (j["km"] or 0) >= 3 and j["kwh100"] and now - j["end"] < days * DAY]
    km = sum(j["km"] for j in js)
    return (sum(j["kwh100"] * j["km"] for j in js) / km, len(js)) if km else (None, 0)


def cold_model(journeys):
    """kWh/100 km = a + b x degrees below 20 C, by least squares over drives with a temperature, once
    there are 8 of them spread over 6 degrees or more. Heating the cabin and a cold battery are most
    of what winter costs an EV, and both grow with how cold it is, which this is a straight line of"""
    pts = [(max(0.0, 20 - j["temp_c"]), j["kwh100"], j["km"]) for j in journeys
           if j.get("temp_c") is not None and j["kwh100"] and (j["km"] or 0) >= 3]
    if len(pts) < 8 or max(p[0] for p in pts) - min(p[0] for p in pts) < 6:
        return None
    w = sum(p[2] for p in pts)
    mx = sum(p[0] * p[2] for p in pts) / w
    my = sum(p[1] * p[2] for p in pts) / w
    sxx = sum(p[2] * (p[0] - mx) ** 2 for p in pts)
    if sxx == 0:
        return None
    b = sum(p[2] * (p[0] - mx) * (p[1] - my) for p in pts) / sxx
    return {"a": my - b * mx, "b": b, "n": len(pts)}


def capacity(journeys, rows):
    """What the battery holds: the energy the car says its drives took between one charge and the
    next, over the charge that came off in that time. A single commute takes a few percent and the
    charge is in whole percent, so it's whole stretches between charges, 15% or more of them, with
    the car's trips accounting for nearly all the odometer. Anything drawn while parked (the cabin
    warmed from the app, the battery keeping itself warm) counts against the drives, so it comes out
    a little low if anything. Two stretches make an estimate, the median of the last six is it"""
    stretches, cur = [], []
    for r in rows:
        if r["plug"]:
            if len(cur) >= 2:
                stretches.append(cur)
            cur = []
        elif r["soc"] is not None and r["odo_km"] is not None:
            cur.append(r)
    if len(cur) >= 2:
        stretches.append(cur)
    est = []
    for s in stretches:
        a, b = s[0], s[-1]
        dsoc, dkm = a["soc"] - b["soc"], b["odo_km"] - a["odo_km"]
        if dsoc < 15 or dkm < 20:
            continue
        inside = [j for j in journeys if j["start_km"] is not None and j["kwh100"] and j["km"]
                  and j["start_km"] >= a["odo_km"] - 1 and j["start_km"] + j["km"] <= b["odo_km"] + 1]
        km = sum(j["km"] for j in inside)
        if km < 0.9 * dkm:
            continue
        kwh = sum(j["km"] * j["kwh100"] / 100 for j in inside)
        est.append(kwh / (dsoc / 100))
    est = est[-6:]
    return (statistics.median(est), len(est)) if len(est) >= 2 else (None, len(est))


# -- out --------------------------------------------------------------------------------------------
class Units:
    def __init__(self, units, tunit):
        self.mi = units == "mi"
        self.f = "F" in (tunit or "")

    def dist(self, km, nd=0):
        if km is None:
            return None
        v = km / KM_PER_MI if self.mi else km
        return round(v, nd) if nd else round(v)

    def eff(self, kwh100):
        """mi/kWh in miles, kWh/100 km in km, the way each is usually said"""
        if not kwh100:
            return None
        return round(100 / kwh100 / KM_PER_MI, 2) if self.mi else round(kwh100, 1)

    def temp(self, c):
        return None if c is None else round(c * 1.8 + 32 if self.f else c)

    @property
    def names(self):
        return {"dist": "mi" if self.mi else "km", "eff": "mi/kWh" if self.mi else "kWh/100 km", "temp": "°F" if self.f else "°C"}


def stay_at(segs, t, slack=900):
    """The stay a moment fell in, or the nearest one within `slack` seconds of it"""
    best, gap = None, slack + 1
    for s in segs:
        if s["kind"] != "stay":
            continue
        g = 0 if s["start"] <= t <= s["end"] else min(abs(t - s["start"]), abs(t - s["end"]))
        if g < gap:
            best, gap = s, g
    return best


def iso(t):
    return None if t is None else datetime.fromtimestamp(t).astimezone().isoformat(timespec="minutes")


def summary(db, cfg, segs, label, now, units="km", tunit="°C"):
    """Everything the car page and the house need, in the house's units"""
    car = {**CAR, **(cfg.get("car") or {})}
    u = Units(units, tunit)
    rows = [dict(r) for r in db.execute("SELECT * FROM car ORDER BY t")]
    journeys = anchor([dict(r) for r in db.execute("SELECT * FROM car_trips ORDER BY end")], rows)
    legs_all = [s for s in segs if s["kind"] == "trip" and s["mode"] == "car"]
    legs = mine(legs_all, journeys)
    ids = {id(g) for g in legs}
    segs_mine = [s for s in segs if s["kind"] == "stay" or id(s) in ids]
    ds = drives(journeys, segs_mine)
    cs = charges(rows, car["usable_kwh"])
    last = rows[-1] if rows else None

    def lab(s):
        return label(s) if s else None

    # where it is: the end of the last drive the phone followed it on
    parked = None
    if ds and ds[-1]["to"] is not None:
        parked = {"at": lab(ds[-1]["to"]), "since": iso(ds[-1]["to"]["start"])}
    elif cs and cs[-1]["end"] is None:
        stay = stay_at(segs, cs[-1]["start"])
        parked = {"at": lab(stay), "since": iso(cs[-1]["start"])} if stay else None

    kwh100_now, n_eff = efficiency(journeys, now)
    model = cold_model(journeys)
    cap, n_cap = capacity(journeys, rows)
    usable = cap or car["usable_kwh"]
    temp_now = last["temp_c"] if last else None
    kwh100_today = (model["a"] + model["b"] * max(0.0, 20 - temp_now)) if model and temp_now is not None else kwh100_now
    range_est = (last["soc"] / 100 * usable / (kwh100_today / 100)) if last and last["soc"] is not None and usable and kwh100_today else None

    dkm = daily_km(rows, legs, now, since=min((s["start"] for s in segs), default=None))
    us = usual(dkm, now)
    range_km = last["range_km"] if last else None
    honest_range = min(x for x in (range_km, range_est) if x is not None) if (range_km or range_est) else None
    need = None
    if us and us["tomorrow_km"] is not None:
        need = us["tomorrow_km"] * car["margin"] + car["reserve_km"]

    today = local_day(now)
    today_drives = [d for d in ds if local_day(d["end"]) == today]

    def drive_out(d):
        return {"start": iso(d["start"]), "end": iso(d["end"]), "from": lab(d["from"]), "to": lab(d["to"]),
                "stops": [lab(s) for s in d["stops"]][:3], "dist": u.dist(d["km"], 1), "minutes": round(d["minutes"] or 0),
                "eff": u.eff(d["kwh100"]), "kwh": round(d["km"] * d["kwh100"] / 100, 1) if d["km"] and d["kwh100"] else None,
                "temp": u.temp(d.get("temp_c"))}

    def charge_out(c):
        stay = stay_at(segs, c["start"])
        return {"start": iso(c["start"]), "end": iso(c["end"]), "done": iso(c["done"]), "from": c["soc0"], "to": c["soc1"],
                "kwh": c["kwh"], "peak_kw": round(c["peak_kw"]) if c["peak_kw"] else None, "dc": c["dc"],
                "idle_min": c["idle_min"], "at": lab(stay), "open": c["end"] is None}

    facts = car_facts(ds, cs, us, journeys, now, u)
    return {
        "updated": iso(now),
        "units": u.names,
        "now": {"soc": last["soc"] if last else None, "range": u.dist(range_km), "seen": iso(last["seen"] or last["t"]) if last else None,
                "plug": bool(last["plug"]) if last and last["plug"] is not None else None, "state": last["state"] if last else None,
                "locked": bool(last["locked"]) if last and last["locked"] is not None else None,
                "open": json.loads(last["open"]) if last and last["open"] else [], "parked": parked},
        "today": {"dist": u.dist(sum(d["km"] or 0 for d in today_drives), 1), "drives": len(today_drives),
                  "kwh": round(sum((d["km"] or 0) * (d["kwh100"] or 0) / 100 for d in today_drives), 1)},
        "drives": [drive_out(d) for d in ds[-KEEP_DRIVES:]][::-1],
        "charges": [charge_out(c) for c in cs[-KEEP_CHARGES:]][::-1],
        "usual": None if not us else {
            "day": u.dist(us["day_km"], 1), "tomorrow": u.dist(us["tomorrow_km"], 1), "week": u.dist(us["week_km"]),
            "usual_week": u.dist(us["usual_week_km"]), "need_tomorrow": u.dist(need),
            "days_left": round(honest_range / us["day_km"], 1) if honest_range and us["day_km"] else None,
            "enough_for_tomorrow": None if need is None or honest_range is None else honest_range >= need},
        "battery": {"eff": u.eff(kwh100_now), "eff_drives": n_eff, "eff_today": u.eff(kwh100_today),
                    "cold": None if not model else {"per_10": u.eff(model["a"] + model["b"] * 10), "warm": u.eff(model["a"]), "n": model["n"]},
                    "range_est": u.dist(range_est), "usable_kwh": round(cap, 1) if cap else None, "usable_from": n_cap,
                    "new_kwh": car["usable_kwh"],
                    "health_pct": round(100 * cap / car["usable_kwh"]) if cap and car["usable_kwh"] else None,
                    "temp": u.temp(temp_now)},
        "facts": facts,
    }


def car_facts(ds, cs, us, journeys, now, u):
    """Lines in the shape of sensor.lately's facts, for drift you wouldn't notice from the seat"""
    out = []
    if us and us["usual_week_km"] is not None and us["weeks"] >= 2:
        out.append(hub_places.fact("car_week", "mdi:car", f"Drove {u.dist(us['week_km'])} {u.names['dist']} this week",
                                   u.dist(us["week_km"]), u.dist(us["usual_week_km"]), max(10, u.dist(us["usual_week_km"]) * 0.15),
                                   unit=f" {u.names['dist']}", pages=P))
    week = [j for j in journeys if now - j["end"] < 7 * DAY]
    before = [j for j in journeys if 7 * DAY <= now - j["end"] < 35 * DAY]
    e_now, n_now = efficiency(week, now, 7)
    e_before, n_before = efficiency(before, now - 7 * DAY, 28)
    if e_now and e_before and n_now >= 3 and n_before >= 5:
        t_now = [j["temp_c"] for j in week if j.get("temp_c") is not None]
        t_bef = [j["temp_c"] for j in before if j.get("temp_c") is not None]
        why = ""
        if t_now and t_bef and abs(statistics.mean(t_now) - statistics.mean(t_bef)) >= 3:
            why = f", at {u.temp(statistics.mean(t_now))}{u.names['temp']} against {u.temp(statistics.mean(t_bef))}{u.names['temp']}"
        a, b = u.eff(e_now), u.eff(e_before)
        # better is more miles a kWh, or fewer kWh a 100 km; the number keeps its decimal either way
        f = hub_places.fact("car_eff", "mdi:lightning-bolt-outline", f"{a} {u.names['eff']} this week{why}", a, b,
                            0.1 if u.mi else 1.0, better="up" if u.mi else "down", pages=P)
        if f["dir"] != "same":
            f["vs"] = f"{abs(a - b):.1f} {'better' if f['tone'] == 'good' else 'worse'} than the 4 weeks before, {b} {u.names['eff']}"
        out.append(f)
    idles = [c["idle_min"] for c in cs if c["idle_min"] is not None]
    if len(idles) >= 4:
        last3, earlier = idles[-3:], idles[:-3]
        out.append(hub_places.fact("car_idle", "mdi:ev-plug-type1", f"Left plugged in {round(statistics.median(last3))} min after charging finished",
                                   statistics.median(last3), statistics.median(earlier), 5, better="down", unit=" min",
                                   than="the charges before", pages=P))
    return out
