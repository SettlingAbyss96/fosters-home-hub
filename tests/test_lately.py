"""Lately (packages/lately.yaml): the drift nobody decides on. Sleep comes from the nightly log
(packages/health.yaml), the house's hours and counts from history_stats, which the bench doesn't
run, so those are set here the way the real ones would read."""
from datetime import date, timedelta

TUESDAY = "2026-10-13"


def nights(n=35, late_from=28, bed=450, late_bed=510, hours=6.5, late_hours=5.4, temp=0.0):
    """n nights up to the night before TUESDAY: asleep at 1:30 AM (bed 450) and then, for the last
    ones, at 2:30 AM with less sleep"""
    end = date.fromisoformat(TUESDAY) - timedelta(days=1)
    out = []
    for i in range(n):
        d = end - timedelta(days=n - 1 - i)
        late = i >= late_from
        out.append({"night": d.isoformat(), "wd": d.weekday(), "bed": late_bed if late else bed, "up": 480,
                    "hours": late_hours if late else hours, "score": 60, "readiness": 60, "hrv": 40 if late else 50,
                    "rhr": 55, "latency": 15, "deep": 1.0, "temp": temp if i == n - 1 else 0.0})
    return out


async def lately(house, log=None):
    if log is not None:
        house.hass.bus.async_fire("sleep_log_seed", {"nights": log})
        await house.settle()
    house.hass.bus.async_fire("lately_refresh")
    await house.settle()
    return {f["key"]: f for f in house.hass.states.get("sensor.lately").attributes["facts"]}


async def test_a_later_week_of_sleep_says_so(house_at):
    house = await house_at(f"{TUESDAY} 12:00", {"input_number.sleep_goal": "7.5"})
    f = await lately(house, nights())
    assert f["bedtime"]["text"] == "Asleep around 2:45 AM", "in bed at 2:30, asleep a quarter of an hour later"
    assert f["bedtime"]["vs"] == "1 h later than the four weeks before" and f["bedtime"]["tone"] == "bad"
    assert f["sleep_hours"]["vs"].startswith("1.1 h less")
    assert f["sleep_debt"]["text"].startswith("15 h short of your 7.5 h goal over 7 nights")
    assert f["hrv"]["tone"] == "bad"
    assert "rhr" in f and f["rhr"]["dir"] == "same"


async def test_a_slow_drift_shows_as_a_trend(house_at):
    house = await house_at(f"{TUESDAY} 12:00", {})
    log = nights(late_from=99)
    for i, n in enumerate(log):
        n["bed"] = 400 + i * 3          # 21 minutes later each week
    f = await lately(house, log)
    assert f["bed_drift"]["text"] == "Falling asleep 21 min later every week"


async def test_a_fever_night_is_flagged(house_at):
    house = await house_at(f"{TUESDAY} 12:00", {})
    f = await lately(house, nights(late_from=99, temp=0.7))
    assert f["temp"]["text"] == "Skin temperature +0.7 °C off your normal last night" and f["temp"]["tone"] == "bad"


async def test_nights_with_no_sleep_count_as_none_not_as_missing(house_at):
    """Two nights up all night: left out, the week averaged 6.5 h and looked fine. They're 0 h for
    how much, nothing for when, and said out loud"""
    house = await house_at(f"{TUESDAY} 12:00", {"input_number.sleep_goal": "7.5"})
    log = nights(late_from=99)
    for n in log[-2:]:
        for k in ("bed", "up", "score", "readiness", "hrv", "rhr", "latency", "deep", "temp"):
            n.pop(k)
        n.update(hours=0, ring="none")
    f = await lately(house, log)
    assert f["no_sleep"]["text"] == "2 nights with no sleep the ring could find in the last week"
    assert f["no_sleep"]["vs"] == "none in the four weeks before" and f["no_sleep"]["tone"] == "bad"
    assert f["sleep_hours"]["text"] == "4.6 h asleep a night"
    assert f["sleep_debt"]["text"].startswith("20 h short")
    assert f["bedtime"]["text"] == "Asleep around 1:45 AM", "the sleepless nights have no bedtime to count"


async def test_time_out_of_the_house_and_the_laundry(house_at):
    house = await house_at(f"{TUESDAY} 12:00", {
        "sensor.lately_home": "100", "sensor.lately_home_before": "420",
        "sensor.lately_washer": "0", "sensor.lately_washer_before": "6",
        "sensor.lately_desk": "30", "sensor.lately_desk_before": "60",
        "sensor.lately_tv": "3", "sensor.lately_tv_before": "9",
        "input_datetime.washer_done_at": "2026-10-01 10:00:00"})
    f = await lately(house)
    assert f["away"]["text"] == "Out of the house 68 h this week"
    assert f["away"]["vs"] == "40 h more than a usual week lately"
    assert f["laundry_gap"]["text"] == "12 days since the last wash" and f["laundry_gap"]["vs"] == "usually about every 4 days"
    assert f["desk"]["vs"] == "10 h more than a usual week lately"
    assert f["tv"]["dir"] == "same"


async def test_home_gets_the_biggest_moves(house_at):
    house = await house_at(f"{TUESDAY} 12:00", {"sensor.lately_home": "167", "sensor.lately_home_before": "500"})
    f = await lately(house, nights())
    top = sorted((x for x in f.values() if "home" in x["pages"]), key=lambda x: -x["score"])[:4]
    assert "bedtime" in [x["key"] for x in top]


async def test_no_ring_and_nothing_recorded_is_just_no_lines(house_at):
    house = await house_at(f"{TUESDAY} 12:00", {})
    f = await lately(house)
    assert "bedtime" not in f and "away" not in f


async def test_one_night_at_work_till_dawn_doesnt_make_the_week_late(house_at):
    """4 December 2026: at work until 5:41 AM, asleep at 6:38. On a mean that one night took the
    week's bedtime 43 minutes later; the week was really a minute off"""
    house = await house_at(f"{TUESDAY} 12:00", {})
    log = nights(late_from=99)
    log[-3]["bed"] = 760                     # asleep at 6:40 AM, once
    f = await lately(house, log)
    assert f["bedtime"]["text"] == "Asleep around 1:45 AM"
    assert f["bedtime"]["dir"] == "same", f["bedtime"]
