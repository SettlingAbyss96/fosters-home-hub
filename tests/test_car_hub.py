"""The car on the Hub (hub/hub_car.py, served by hub_journal.py), on three made-up weeks: to work and
back on weekdays, 22 km each way, a stop at a cafe on the way home on Wednesdays, a charge at a
public charger on Saturdays, and once a ride home in somebody else's car."""
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hub"))
import hub_car  # noqa: E402
import hub_journal  # noqa: E402

HOME, WORK, CAFE, CHARGER = (33.60, -84.40), (33.78, -84.39), (33.70, -84.35), (33.66, -84.42)
NOW = datetime(2026, 11, 28, 20, 0)          # a Saturday evening
USABLE = 83.6


def pt(t, where, zone, **kw):
    return {"t": t.timestamp(), "lat": where[0], "lon": where[1], "acc": 10, "zone": zone, "aoi": None, **kw}


def drive_pts(t0, a, b, minutes=30):
    return [pt(t0 + timedelta(minutes=m), (a[0] + (b[0] - a[0]) * m / minutes, a[1] + (b[1] - a[1]) * m / minutes),
               "not_home", act="Automotive") for m in range(5, minutes, 5)]


def snap(t, soc, odo, plug=False, state="notReadyForCharging", power=0, temp=10, trip=None, **kw):
    return {"t": t.timestamp(), "soc": soc, "odo": odo, "units": "km", "plug": plug, "state": state, "power": power,
            "type": kw.get("type", "off"), "locked": True, "open": [], "temp": temp, "tunit": "°C", "trip": trip}


class Car:
    """The made-up car and phone, written into a journal database the way the services would"""
    def __init__(self, db):
        self.db, self.soc, self.odo, self.trip = db, 90.0, 40000.0, 1000

    def point(self, p):
        hub_journal.add_point(self.db, p)

    def drive(self, t0, a, b, km, minutes=30, kwh100=20.0, temp=10, same_trip=False, temp_override=None):
        for p in drive_pts(t0, a, b, minutes):
            self.point(p)
        if not same_trip:
            self.trip += 1
            self.trip_km, self.trip_min, self.start_km = 0.0, 0.0, self.odo
        self.trip_km += km
        self.trip_min += minutes
        self.odo += km
        self.soc -= km * kwh100 / 100 / USABLE * 100
        end = t0 + timedelta(minutes=minutes)
        hub_car.add(self.db, snap(end + timedelta(minutes=2), round(self.soc), self.odo, temp=temp if temp_override is None else temp_override,
                                  trip={"id": self.trip, "end": end.timestamp(), "km": self.trip_km, "minutes": self.trip_min,
                                        "kwh100": kwh100, "kmh": 44, "start_km": self.start_km}))

    def stay(self, t0, hours, where, zone, **kw):
        for k in range(int(hours * 4) + 1):
            self.point(pt(t0 + timedelta(minutes=15 * k), where, zone, **kw))

    def charge(self, t0, to=80, idle_min=25):
        start = round(self.soc)
        hub_car.add(self.db, snap(t0, start, self.odo, plug=True, state="charging", power=48, type="dc"))
        done = t0 + timedelta(minutes=40)
        hub_car.add(self.db, snap(t0 + timedelta(minutes=20), (start + to) // 2, self.odo, plug=True, state="charging", power=45, type="dc"))
        hub_car.add(self.db, snap(done, to, self.odo, plug=True, state="chargePurposeReachedAndNotConservationCharging", type="dc"))
        hub_car.add(self.db, snap(done + timedelta(minutes=idle_min), to, self.odo, plug=False))
        self.soc = to


def three_weeks(tmp_path, cold_last_week=False):
    db = hub_journal.connect(str(tmp_path / "j.db"))
    car = Car(db)
    for back in range(21, -1, -1):
        day = (NOW - timedelta(days=back)).replace(hour=0, minute=0)
        temp = 2 if cold_last_week and back < 7 else 12
        use = 20 + 0.5 * (20 - temp)
        at = lambda h, m=0: day + timedelta(hours=h, minutes=m)  # noqa: E731
        if day.weekday() < 5:
            car.stay(day, 6.75, HOME, "home")
            car.drive(at(7), HOME, WORK, 22, kwh100=use, temp=temp)
            car.stay(at(7, 30), 9, WORK, "Work")
            if day.weekday() == 2:
                car.drive(at(16, 30), WORK, CAFE, 12, minutes=20, kwh100=use, temp=temp)
                car.stay(at(16, 50), 1, CAFE, "not_home", aoi="Corner Cafe")
                car.drive(at(17, 50), CAFE, HOME, 12, minutes=20, kwh100=use, temp=temp, same_trip=True)
                car.stay(at(18, 10), 5.75, HOME, "home")
            else:
                if back == 8:
                    # a ride home with a friend: the phone drives, the car doesn't
                    for p in drive_pts(at(16, 30), WORK, HOME):
                        car.point(p)
                    hub_car.add(db, snap(at(17), round(car.soc), car.odo))
                else:
                    car.drive(at(16, 30), WORK, HOME, 22, kwh100=use, temp=temp)
                car.stay(at(17), 6.75, HOME, "home")
        elif day.weekday() == 5 and at(12) < NOW:
            car.stay(day, 9.75, HOME, "home")
            car.drive(at(10), HOME, CHARGER, 6, minutes=12, kwh100=use, temp=temp)
            car.stay(at(10, 12), 1.25, CHARGER, "not_home", aoi="Plug Station")
            car.charge(at(10, 15), idle_min=25 if back > 14 else 45)
            car.drive(at(11, 30), CHARGER, HOME, 6, minutes=12, kwh100=use, temp=temp)
            car.stay(at(11, 42), 12, HOME, "home")
        else:
            car.stay(day, 23.75, HOME, "home")
    return db, car


def page(db, units="km", tunit="°C"):
    cfg = hub_journal.load_config(os.path.join(os.path.dirname(__file__), "..", "hub", "journal.example.toml"))
    cfg["car"]["usable_kwh"] = USABLE
    return hub_journal.car(db, cfg, units, tunit, now=NOW.timestamp())


def test_a_snapshot_is_kept_when_something_changed_or_an_hour_on(tmp_path):
    db = hub_journal.connect(str(tmp_path / "j.db"))
    t = NOW - timedelta(hours=3)
    assert hub_car.add(db, snap(t, 60, 40000))
    assert not hub_car.add(db, snap(t + timedelta(minutes=15), 60, 40000)), "nothing changed"
    assert hub_car.add(db, snap(t + timedelta(minutes=30), 59, 40000))
    assert hub_car.add(db, snap(t + timedelta(minutes=95), 59, 40000)), "an hour on, kept anyway"
    assert db.execute("SELECT COUNT(*) FROM car").fetchone()[0] == 3


def test_miles_and_fahrenheit_go_in_as_km_and_celsius(tmp_path):
    db = hub_journal.connect(str(tmp_path / "j.db"))
    hub_car.add(db, {"t": NOW.timestamp(), "soc": 67, "range": 100, "odo": 1000, "units": "mi", "temp": 50, "tunit": "°F"})
    r = db.execute("SELECT * FROM car").fetchone()
    assert round(r["range_km"], 1) == 160.9 and round(r["odo_km"]) == 1609 and round(r["temp_c"]) == 10


def test_a_journey_keeps_growing_under_one_id(tmp_path):
    db = hub_journal.connect(str(tmp_path / "j.db"))
    t = NOW - timedelta(hours=3)
    hub_car.add(db, snap(t, 60, 40000, trip={"id": 7, "end": t.timestamp(), "km": 10, "minutes": 15, "kwh100": 20, "start_km": 39990}))
    hub_car.add(db, snap(t + timedelta(hours=1), 55, 40010, temp=3,
                         trip={"id": 7, "end": (t + timedelta(hours=1)).timestamp(), "km": 20, "minutes": 30, "kwh100": 21, "start_km": 39990}))
    rows = db.execute("SELECT * FROM car_trips").fetchall()
    assert len(rows) == 1 and rows[0]["km"] == 20 and rows[0]["first"] == t.timestamp()
    assert rows[0]["temp_c"] == 10, "the temperature from when it started"


def test_a_charge_from_plug_in_to_plug_out(tmp_path):
    db, car = three_weeks(tmp_path)
    p = page(db)
    c = p["charges"][0]
    assert c["to"] == 80 and c["dc"] and c["peak_kw"] == 48
    assert c["idle_min"] == 45, "sat there 45 minutes after it finished"
    assert c["kwh"] == round((80 - c["from"]) / 100 * USABLE, 1)
    assert c["at"] == "Plug Station"


def test_drives_get_where_they_went_from_the_phone(tmp_path):
    db, car = three_weeks(tmp_path)
    p = page(db)
    last = p["drives"][0]
    assert (last["from"], last["to"]) == ("Plug Station", "home")
    assert p["now"]["parked"]["at"] == "home"


def test_an_hour_at_a_cafe_splits_the_cars_one_trip_into_two_drives(tmp_path):
    """The car keeps a trip open until it's been parked a couple of hours, so Wednesday's work, cafe,
    home is one trip of 24 km to it. The phone saw the hour at the cafe, so it's two drives"""
    db, car = three_weeks(tmp_path)
    p = page(db)
    there = next(i for i, d in enumerate(p["drives"]) if d["to"] == "Corner Cafe")
    back, there = p["drives"][there - 1], p["drives"][there]           # newest first
    assert (there["from"], there["to"]) == ("Work", "Corner Cafe")
    assert (back["from"], back["to"]) == ("Corner Cafe", "home")
    # shared out by the phone's legs, and the cafe is nearer work than home on this made-up map
    assert round(there["dist"] + back["dist"], 1) == 24.0 and there["dist"] < back["dist"]
    assert there["eff"] == back["eff"], "the car only gives the trip's average"
    assert datetime.fromisoformat(back["start"]) - datetime.fromisoformat(there["end"]) >= timedelta(minutes=50)


def test_a_trip_the_car_reports_hours_late_still_finds_its_drive(tmp_path):
    """The car stamps a trip when it reports it, which after a reload or a sleepy car is hours after
    the drive, so the odometer around it says when it was"""
    db, car = three_weeks(tmp_path)
    last = db.execute("SELECT id, end FROM car_trips ORDER BY end DESC LIMIT 1").fetchone()
    db.execute("UPDATE car_trips SET end = ? WHERE id = ?", (last["end"] + 4 * 3600, last["id"]))
    db.commit()
    d = page(db)["drives"][0]
    assert (d["from"], d["to"]) == ("Plug Station", "home")
    assert abs(datetime.fromisoformat(d["end"]).timestamp() - last["end"]) < 900, "the phone's end, not the car's stamp"


def test_somebody_elses_car_isnt_this_one(tmp_path):
    db, car = three_weeks(tmp_path)
    segs = hub_journal.hub_places.segments([dict(r) for r in db.execute("SELECT * FROM points ORDER BY t")],
                                           hub_journal.load_config(os.path.join(os.path.dirname(__file__), "..", "hub", "journal.example.toml")),
                                           hub_journal.home_of(db), set())
    legs = [s for s in segs if s["kind"] == "trip" and s["mode"] == "car"]
    journeys = [dict(r) for r in db.execute("SELECT * FROM car_trips")]
    mine = hub_car.mine(legs, journeys)
    assert len(legs) - len(mine) == 1, "the ride home with a friend"


def test_usual_driving_and_whether_its_enough_for_tomorrow(tmp_path):
    db, car = three_weeks(tmp_path)
    p = page(db)
    assert p["usual"]["tomorrow"] == 0, "Sunday: the car doesn't usually go anywhere"
    assert 30 <= p["usual"]["day"] <= 40
    assert p["usual"]["enough_for_tomorrow"] is True
    # Sunday evening, nearly empty, and Monday is work
    sunday = NOW + timedelta(days=1)
    hub_car.add(db, snap(sunday, 8, car.odo, temp=10))
    cfg = hub_journal.load_config(os.path.join(os.path.dirname(__file__), "..", "hub", "journal.example.toml"))
    cfg["car"]["usable_kwh"] = USABLE
    q = hub_journal.car(db, cfg, now=sunday.timestamp())
    assert q["usual"]["tomorrow"] == 44
    assert q["usual"]["enough_for_tomorrow"] is False


def test_efficiency_in_the_cold_and_the_range_it_makes(tmp_path):
    db, car = three_weeks(tmp_path, cold_last_week=True)
    p = page(db)
    cold = p["battery"]["cold"]
    assert cold is not None
    assert abs(cold["warm"] - 20) < 0.35 and abs(cold["per_10"] - 25) < 0.35, "20 kWh/100 km warm, 0.5 more a degree under 20"
    assert p["battery"]["eff_today"] > p["battery"]["eff"] - 0.1
    eff = next(f for f in p["facts"] if f["key"] == "car_eff")
    assert eff["tone"] == "bad" and "°C" in eff["text"], "worse, and the cold is why"


def test_the_battery_holds_what_the_drives_say(tmp_path):
    db, car = three_weeks(tmp_path)
    p = page(db)
    assert p["battery"]["usable_kwh"] is not None
    assert abs(p["battery"]["usable_kwh"] - USABLE) / USABLE < 0.1
    assert 90 <= p["battery"]["health_pct"] <= 110


def test_in_miles(tmp_path):
    db, car = three_weeks(tmp_path)
    p = page(db, "mi", "°F")
    assert p["units"] == {"dist": "mi", "eff": "mi/kWh", "temp": "°F"}
    assert p["drives"][0]["dist"] == round(6 / 1.609344, 1)
    assert p["battery"]["eff"] == round(100 / 25 / 1.609344, 2) or p["battery"]["eff"] > 1.5
    assert p["drives"][0]["temp"] == 54


def test_left_plugged_in_longer_lately(tmp_path):
    db, car = three_weeks(tmp_path)
    p = page(db)
    idle = next(f for f in p["facts"] if f["key"] == "car_idle")
    assert idle["dir"] == "up" and idle["tone"] == "bad" and "45 min" in idle["text"]
