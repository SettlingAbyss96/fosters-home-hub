"""Patterns (packages/patterns.yaml): each night against its plan, each morning from the alarm to the
door, a bedtime target that steps from where you really are, and the runways that put the time on
the screen when it matters."""
from datetime import date, timedelta

TUESDAY = "2026-10-13"


async def plan_tonight(house, hhmm):
    await house.hass.services.async_call("input_datetime", "set_datetime",
                                         {"entity_id": "input_datetime.tonight_plan", "datetime": f"{TUESDAY} {hhmm}:00"}, blocking=True)
    await house.settle()


async def typing(house, minutes):
    """Someone at the keyboard: HASS.Agent's last input moves along every minute"""
    for _ in range(minutes):
        house.set("sensor.computer_last_active", house.now().isoformat())
        await house.advance(minutes=1)


async def test_a_screen_left_on_isnt_you_on_it(house_at):
    """Unlocked with the screen on and nobody touching it (Windows woke it, a video's keeping it up):
    not counted. Typing is"""
    house = await house_at(f"{TUESDAY} 21:00", {"sensor.computer_monitor_power_state": "PowerOn",
                                                "sensor.computer_session_state": "Unlocked", "binary_sensor.tv_picture": "off",
                                                "sensor.computer_last_active": "2026-10-13T20:00:00-04:00"})
    await plan_tonight(house, "21:30")
    await house.advance(minutes=50)
    assert float(house.state("input_number.tonight_screen_minutes")) == 0, "on and unlocked, never touched"
    await typing(house, 20)
    assert 18 <= float(house.state("input_number.tonight_screen_minutes")) <= 22
    house.set("sensor.computer_session_state", "Locked")
    n = float(house.state("input_number.tonight_screen_minutes"))
    await typing(house, 10)
    assert float(house.state("input_number.tonight_screen_minutes")) == n, "a locked computer isn't you on it"


async def test_input_the_house_caused_isnt_you(house_at):
    """Jarvis speaking through the computer can move its last input (the alarm on 30 November)"""
    house = await house_at(f"{TUESDAY} 21:45", {"sensor.computer_session_state": "Unlocked",
                                                "sensor.computer_last_active": "2026-10-13T20:00:00-04:00"})
    await plan_tonight(house, "21:30")
    await house.run("computer_say", message="test")
    house.set("sensor.computer_last_active", house.now().isoformat())
    await house.settle()
    assert house.state("binary_sensor.computer_in_use") == "off"


async def test_the_night_is_written_down_with_its_plan(house_at):
    house = await house_at(f"{TUESDAY} 21:00", {"sensor.computer_monitor_power_state": "PowerOn",
                                                "sensor.computer_session_state": "Unlocked"})
    await plan_tonight(house, "21:30")
    await house.advance(minutes=30)
    await typing(house, 30)
    # the ring syncs the night the next morning
    ring_syncs(house, WEDNESDAY, "05:30", "11:10", hours=5.5)                   # 1:30 AM local
    await house.settle()
    (n,) = house.hass.states.get("sensor.sleep_log").attributes["nights"]
    assert n["night"] == TUESDAY and n["bed"] == 450 and n["plan"] == 210
    assert 28 <= n["pc"] <= 33 and n["hours"] == 5.5 and "ring" not in n


WEDNESDAY = "2026-10-14"


def ring_syncs(house, day, start, end, hours=5.0, score=60, readiness=60):
    """The ring's sensors for the night ending on day (its data_date), times in UTC. Each sensor
    carries its own data_date, the way the Oura integration's do"""
    d = {"data_date": day}
    house.set("sensor.oura_ring_total_sleep_duration", (str(hours), d))
    house.set("sensor.oura_ring_sleep_score", (str(score), d))
    house.set("sensor.oura_ring_readiness_score", (str(readiness), d))
    house.set("sensor.oura_ring_bedtime_start", (f"{day}T{start}:00+00:00", d))
    house.set("sensor.oura_ring_bedtime_end", (f"{day}T{end}:00+00:00", d))


def monday_from_the_ring():
    return [{"night": "2026-10-12", "wd": 0, "bed": 420, "up": 420, "hours": 6.0, "score": 70, "readiness": 68, "hrv": 45,
             "rhr": 55, "latency": 15, "deep": 1.0, "temp": 0, "plan": 210, "tv": 0, "pc": 0}]


async def test_a_night_with_no_sleep_still_gets_its_line(house_at):
    """Up all night: the ring never has a night to sync, so nothing wrote one, and by the evening
    the plan had moved on. Noon closes last night anyway, with its plan and screens, and
    once the ring has synced that afternoon with nothing for it, the night is one with no sleep"""
    house = await house_at(f"{TUESDAY} 21:00", {"sensor.computer_monitor_power_state": "PowerOn",
                                                "sensor.computer_session_state": "Unlocked"})
    house.hass.bus.async_fire("sleep_log_seed", {"nights": monday_from_the_ring()})
    ring_syncs(house, TUESDAY, "04:00", "11:00", hours=6.0, score=70, readiness=68)     # Monday night, already in
    await plan_tonight(house, "21:30")
    await house.advance(minutes=30)
    await typing(house, 30)
    await house.advance(minutes=14 * 60 - 2, step=300)                          # to 11:58 on Wednesday, the real trigger
    await house.advance(minutes=3)
    tue = [n for n in house.attr("sensor.sleep_log", "nights") if n["night"] == TUESDAY]
    assert tue and tue[0]["ring"] == "waiting" and tue[0]["hours"] == 0
    assert tue[0]["plan"] == 210 and 28 <= tue[0]["pc"] <= 33
    # a sync mid-morning could still be before the night's sleep lands: not given up on yet
    house.set("sensor.oura_ring_ring_last_sync", "2026-10-14T15:30:00+00:00")   # 11:30 AM local
    await house.settle()
    assert [n for n in house.attr("sensor.sleep_log", "nights") if n["night"] == TUESDAY][0]["ring"] == "waiting"
    await house.advance(minutes=180, step=300)
    house.set("sensor.oura_ring_ring_last_sync", "2026-10-14T18:40:00+00:00")   # 2:40 PM, nothing for Tuesday
    await house.settle()
    log = house.attr("sensor.sleep_log", "nights")
    (tue,) = [n for n in log if n["night"] == TUESDAY]
    assert tue["ring"] == "none" and tue["plan"] == 210
    assert [n for n in log if n["night"] == "2026-10-12"][0]["score"] == 70, "Monday untouched"


async def test_the_ring_turning_up_late_still_fills_the_night(house_at):
    """Closed at noon as waiting, then the ring syncs the night in the afternoon: the ring's numbers,
    the evening kept"""
    house = await house_at(f"{WEDNESDAY} 11:50")
    await house.hass.services.async_call("input_datetime", "set_datetime",
                                         {"entity_id": "input_datetime.tonight_plan", "datetime": f"{TUESDAY} 21:30:00"}, blocking=True)
    await house.advance(minutes=10)
    ring_syncs(house, WEDNESDAY, "05:30", "11:10", hours=5.5, score=58)
    await house.settle()
    (n,) = house.attr("sensor.sleep_log", "nights")
    assert n["night"] == TUESDAY and n["hours"] == 5.5 and n["score"] == 58 and n["plan"] == 210 and "ring" not in n


async def test_the_new_days_score_doesnt_go_into_the_night_before(house_at):
    """The ring sends the new day's score and readiness hours before its bedtime, and they used to go
    into the night before's line"""
    house = await house_at(f"{WEDNESDAY} 07:00")
    house.hass.bus.async_fire("sleep_log_seed", {"nights": monday_from_the_ring()})
    ring_syncs(house, TUESDAY, "04:00", "11:00", hours=6.0, score=70, readiness=68)
    await house.settle()
    house.set("sensor.oura_ring_sleep_score", ("37", {"data_date": WEDNESDAY}))
    house.set("sensor.oura_ring_readiness_score", ("56", {"data_date": WEDNESDAY}))
    house.set("sensor.oura_ring_total_sleep_duration", ("2.86", {"data_date": WEDNESDAY}))
    await house.settle()
    (mon,) = house.attr("sensor.sleep_log", "nights")
    assert (mon["score"], mon["readiness"], mon["hours"]) == (70, 68, 6.0)
    # then the bedtime catches up, and the numbers go where they belong
    ring_syncs(house, WEDNESDAY, "07:27", "11:09", hours=2.86, score=37, readiness=56)
    await house.settle()
    mon, tue = house.attr("sensor.sleep_log", "nights")
    assert (mon["score"], mon["hours"]) == (70, 6.0) and (tue["night"], tue["score"], tue["readiness"]) == (TUESDAY, 37, 56)


async def test_a_morning_from_the_alarm_to_the_door(house_at):
    house = await house_at(f"{TUESDAY} 05:00", {"person.resident": "home", "sensor.seen_up": "2026-10-12T23:00:00+00:00"})
    await house.hass.services.async_call("input_boolean", "turn_on", {"entity_id": "input_boolean.waking_up"}, blocking=True)
    await house.advance(minutes=40)
    house.set("sensor.seen_up", "2026-10-13T09:40:00+00:00")
    await house.advance(minutes=60)
    assert house.state("binary_sensor.morning_runway") == "on"
    house.set("person.resident", "not_home")
    await house.settle()
    m = house.hass.states.get("sensor.morning_log").attributes["mornings"][-1]
    assert m["alarm"] == 300 and m["up"] == 340 and m["left"] == 400
    assert house.state("binary_sensor.morning_runway") == "off"


async def test_the_morning_log_keeps_when_i_got_to_work(house_at):
    """The first arrival at the work zone before noon, and not the one back from lunch"""
    house = await house_at(f"{TUESDAY} 06:10", {"person.resident": "home", "zone.work": ("0", {"friendly_name": "Work"})})
    house.set("person.resident", "not_home")
    await house.advance(minutes=30)
    house.set("person.resident", "Work")
    await house.advance(minutes=4 * 60 + 10)
    house.set("person.resident", "not_home")
    await house.advance(minutes=40)
    house.set("person.resident", "Work")
    await house.settle()
    m = house.attr("sensor.morning_log", "mornings")[-1]
    assert (m["left"], m["work"]) == (370, 400), m


async def test_the_gps_stepping_out_of_work_overnight_isnt_arriving(house_at):
    """5 December: at work all night, the phone outside the zone for four minutes at 5:41"""
    house = await house_at(f"{TUESDAY} 05:41", {"person.resident": "Work", "zone.work": ("0", {"friendly_name": "Work"})})
    house.set("person.resident", "not_home")
    await house.advance(minutes=4)
    house.set("person.resident", "Work")
    await house.settle()
    assert all("work" not in m for m in house.attr("sensor.morning_log", "mornings") or [])


async def test_a_restart_on_the_drive_in_doesnt_lose_the_arrival(house_at):
    """27 October: a restart on the way reset the away state six minutes before a real 6:55"""
    house = await house_at(f"{TUESDAY} 06:37", {"person.resident": "home", "zone.work": ("0", {"friendly_name": "Work"})})
    house.set("person.resident", "not_home")
    await house.advance(minutes=10)
    house.set("person.resident", "unknown")
    await house.advance(minutes=2)
    house.set("person.resident", "not_home")
    await house.advance(minutes=6)
    house.set("person.resident", "Work")
    await house.settle()
    house.set("person.resident", "not_home")
    await house.advance(minutes=3)
    house.set("person.resident", "Work")
    await house.settle()
    assert house.attr("sensor.morning_log", "mornings")[-1]["work"] == 415


def week(bed, n=7):
    end = date.fromisoformat(TUESDAY) - timedelta(days=1)
    return [{"night": (end - timedelta(days=n - 1 - i)).isoformat(), "wd": (end - timedelta(days=n - 1 - i)).weekday(),
             "bed": bed, "up": 300, "hours": 5.0, "score": 60, "readiness": 60, "hrv": 45, "rhr": 55, "latency": 15,
             "deep": 1.0, "temp": 0, "plan": 210, "tv": 120 if i % 2 else 0, "pc": 0} for i in range(n)]


async def test_tonights_plan_is_written_down_every_evening(house_at):
    """The real path, two evenings running: 6 PM writes tonight's plan down, and the target moves
    with it. Set by hand in the other tests, which is how a TypeError at 6 PM went unseen for four
    nights and left the target, and the nudge with it, on 30 November"""
    plan = ("2026-10-14T01:30:00+00:00", {"wake": "2026-10-14T09:25:00+00:00", "nudge_at": "2026-10-14T01:00:00+00:00"})
    house = await house_at(f"{TUESDAY} 17:58", {"sensor.bedtime_plan": plan})
    house.hass.bus.async_fire("sleep_log_seed", {"nights": week(450)})
    await house.advance(minutes=3)
    assert house.state("input_datetime.tonight_plan") == f"{TUESDAY} 21:30:00"
    from homeassistant.util import dt as dt_util
    t = dt_util.as_local(dt_util.parse_datetime(house.hass.states.get("sensor.bedtime_target").state))
    assert (t.date().isoformat(), t.hour, t.minute) == ("2026-10-14", 1, 15)
    house.set("sensor.bedtime_plan", ("2026-10-15T01:40:00+00:00", {"wake": "2026-10-15T09:25:00+00:00",
                                                                     "nudge_at": "2026-10-15T01:10:00+00:00"}))
    await house.advance(minutes=24 * 60, step=300)    # Wednesday, 6:01 PM
    assert house.state("input_datetime.tonight_plan") == "2026-10-14 21:40:00"
    t = dt_util.as_local(dt_util.parse_datetime(house.hass.states.get("sensor.bedtime_target").state))
    assert t.date().isoformat() == "2026-10-15", "tonight's target, not last night's"


async def test_the_target_steps_from_where_you_are(house_at):
    house = await house_at(f"{TUESDAY} 19:00", {})
    house.hass.bus.async_fire("sleep_log_seed", {"nights": week(450)})          # asleep around 1:30
    await plan_tonight(house, "21:30")
    from homeassistant.util import dt as dt_util
    t = dt_util.as_local(dt_util.parse_datetime(house.hass.states.get("sensor.bedtime_target").state))
    assert (t.date().isoformat(), t.hour, t.minute) == ("2026-10-14", 1, 15), t
    assert house.state("binary_sensor.evening_runway") == "off", "three hours before 1:15 is 10:15"
    await house.advance(minutes=200)
    house.set("binary_sensor.asleep", "off")     # the empty bench house looks asleep by now; someone's up
    await house.settle()
    assert house.state("binary_sensor.evening_runway") == "on"


async def test_the_pattern_lines(house_at):
    house = await house_at(f"{TUESDAY} 12:00", {})
    house.hass.bus.async_fire("sleep_log_seed", {"nights": week(450, 35)})
    ms = [{"date": (date.fromisoformat(TUESDAY) - timedelta(days=i)).isoformat(), "wd": (date.fromisoformat(TUESDAY) - timedelta(days=i)).weekday(),
           "alarm": 300, "up": 360 if i < 7 else 320, "left": 400 + i} for i in range(1, 29)]
    house.hass.bus.async_fire("morning_log_seed", {"mornings": list(reversed(ms))})
    await house.settle()
    house.hass.bus.async_fire("lately_refresh")
    await house.settle()
    f = {x["key"]: x for x in house.hass.states.get("sensor.lately").attributes["facts"]}
    assert f["past_plan"]["text"] == "Asleep after the planned bedtime on 7 of the last 7 nights"
    assert f["past_plan"]["vs"] == "typically 4 h after it" and f["past_plan"]["tone"] == "bad"
    assert f["screens_after"]["text"].startswith("Past the plan: the TV on 3 nights")
    assert f["alarm_to_up"]["text"] == "1 h from the alarm to first seen up, usually" and f["alarm_to_up"]["tone"] == "bad"
    assert f["leaving"]["text"].startswith("Out of the door between")


async def test_the_nudge_goes_by_the_stepped_target(house_at):
    """A week of falling asleep around 1:30 against a 9:30 plan: the nudge comes at 12:45 for 1:15,
    not at 9:00 for a bedtime that hasn't happened in weeks"""
    plan = ("2026-10-14T01:30:00+00:00", {"wake": "2026-10-14T09:25:00+00:00", "nudge_at": "2026-10-14T01:00:00+00:00",
                                          "falling_asleep_minutes": 15})
    house = await house_at(f"{TUESDAY} 20:45", {"sensor.bedtime_plan": plan, "input_select.house_mode": "Evening",
                                                "input_boolean.auto_asleep": "off"})
    house.hass.bus.async_fire("sleep_log_seed", {"nights": week(450)})
    await plan_tonight(house, "21:30")
    house.set("sensor.bedtime_plan", plan)
    await house.advance(minutes=60)
    assert not house.phoned("Bed"), "nothing at 9:00 any more"
    for _ in range(14):                       # up all evening, a sign of life every 20 minutes, to 1:25
        await house.advance(minutes=20)
        house.set("sensor.last_sign_of_life", house.now().isoformat())
        if house.phoned("Asleep by"):
            break
    assert house.phoned("Asleep by 1:15 gives you 4 hours before 5:25")


async def nudge_night(house_at, **extra):
    """A 9:30 plan, the evening at home, the Hub in the cafe seeing nobody"""
    plan = ("2026-10-14T01:30:00+00:00", {"wake": "2026-10-14T09:25:00+00:00", "nudge_at": "2026-10-14T01:00:00+00:00",
                                          "falling_asleep_minutes": 15})
    house = await house_at(f"{TUESDAY} 20:30", {"sensor.bedtime_plan": plan, "input_select.house_mode": "Evening",
                                                "input_boolean.auto_asleep": "off", "binary_sensor.asleep": "off", **extra})
    await plan_tonight(house, "21:30")
    house.set("sensor.bedtime_plan", plan)
    await house.settle()
    return house


def logged(house, words):
    return any(words in (c.data.get("message") or "") for c in house.called("logbook.log"))


async def test_at_bedtime_awake_away_from_the_hub_still_gets_the_nudge(house_at):
    """The second nudge used to be skipped whenever the Hub hadn't seen anyone for 20 minutes, on the
    idea you'd be in bed. The Hub is in the cafe: 17 of the first 57 nudges went nowhere"""
    house = await nudge_night(house_at)
    await house.advance(minutes=55)           # 9:25
    house.set("sensor.last_sign_of_life", house.now().isoformat())     # a lamp touched in the bedroom
    await house.advance(minutes=10)           # past 9:30
    assert house.phoned("It's bedtime"), "up and about, so the phone gets it"


async def test_quiet_for_half_an_hour_the_nudge_is_skipped_and_says_why(house_at):
    """8 December 2026: the stepped target landed 30 minutes after the ring had me asleep, and the
    phone buzzed anyway. Half an hour without a sign of life is someone who's dozed off"""
    house = await nudge_night(house_at, **{"sensor.last_sign_of_life": "2026-10-13T20:20:00-04:00"})
    await house.advance(minutes=35)           # 9:05, the first nudge
    assert not house.phoned("Bed"), "quiet since 8:20"
    assert logged(house, "skipped"), "a nudge that goes nowhere says so in the logbook"


async def test_a_two_am_calendar_event_isnt_the_first_meeting(house_at):
    """17 November 2026: an event at 2:00 AM on the work calendar was taken for the first meeting, the
    wake-up for 0:25 and the plan for 4:47 PM. A meeting is from 4 AM on, with a time"""
    house = await house_at(f"{TUESDAY} 16:59", {"calendar.work": "off"})
    house.replies["calendar.get_events"] = {"calendar.work": {"events": [
        {"start": "2026-10-14T02:00:00-04:00", "end": "2026-10-14T03:00:00-04:00", "summary": "Busy"},
        {"start": "2026-10-14", "end": "2026-10-15", "summary": "Busy"}]}}
    await house.advance(minutes=2)                          # the 5 PM plan, the real trigger
    assert "meeting" not in (house.attr("sensor.bedtime_plan", "reason") or "")
    assert house.attr("sensor.bedtime_plan", "wake").startswith("2026-10-14T05:25"), "the bench's workday wake"
    house.replies["calendar.get_events"] = {"calendar.work": {"events": [
        {"start": "2026-10-14T06:30:00-04:00", "end": "2026-10-14T07:00:00-04:00", "summary": "Busy"}]}}
    house.hass.bus.async_fire("bedtime_plan_refresh")
    await house.advance(minutes=2)
    assert house.attr("sensor.bedtime_plan", "reason") == "first meeting at 6:30", "a real early meeting still counts"


async def test_a_night_with_the_ring_on_the_charger_isnt_a_night_without_sleep(house_at):
    """2 December 2026: the ring had nothing, but the house had me asleep from 11:45 to 5:38. It went
    in the log as 0 h and made a 5.2 h week look like 4.4"""
    house = await house_at(f"{WEDNESDAY} 11:50", {"sensor.asleep_last_night": "5.88"})
    house.hass.bus.async_fire("sleep_log_seed", {"nights": monday_from_the_ring()})
    await house.advance(minutes=10)                         # noon closes Tuesday
    (tue,) = [n for n in house.attr("sensor.sleep_log", "nights") if n["night"] == TUESDAY]
    assert tue["ring"] == "unworn" and tue["house_h"] == 5.88
    house.set("sensor.oura_ring_ring_last_sync", "2026-10-14T18:40:00+00:00")   # 2:40 PM, nothing for Tuesday
    await house.settle()
    (tue,) = [n for n in house.attr("sensor.sleep_log", "nights") if n["night"] == TUESDAY]
    assert tue["ring"] == "unworn", "not turned into a night with no sleep"

