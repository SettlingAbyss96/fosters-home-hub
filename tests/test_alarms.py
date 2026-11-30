"""Alarm times on top of the plan (packages/alarms.yaml), through the same trigger path a real morning
takes. The bench's workday wake is 5:25 (tests/house.py), so the sunrise starts at 4:55."""

import asyncio

from homeassistant.core import ServiceCall, SupportsResponse

TUESDAY = "2026-10-13"
SATURDAY = "2026-10-17"


async def test_a_time_just_this_once_moves_the_morning(house_at):
    house = await house_at(f"{TUESDAY} 04:40", {"input_select.house_mode": "Night"})
    await house.run("wake_once_set", time="06:00:00")
    assert house.attr("sensor.bedtime_plan", "source") == "once"
    await house.advance(minutes=20)                          # 5:00
    assert house.state("script.wake_up") == "off", "not at the planned time"
    await house.advance(minutes=31)                          # 5:31
    assert house.state("script.wake_up") == "on", "30 minutes before the time set"
    await house.advance(minutes=31)                          # 6:02
    assert house.said("Good morning")


async def test_a_day_set_to_no_alarm_stays_quiet_backstop_and_all(house_at):
    house = await house_at(f"{TUESDAY} 04:40", {"input_select.house_mode": "Night"})
    house.set("input_select.wake_tuesday", "No alarm")
    await house.advance(minutes=2)
    assert house.attr("sensor.bedtime_plan", "setting") == "Off"
    await house.advance(minutes=60)                          # 5:42, past the backstop's 3 minutes
    assert house.state("script.wake_up") == "off"
    assert not house.said("Good morning")
    assert not house.phoned("backup alarm")


async def test_a_set_time_on_a_day_off_is_an_alarm(house_at):
    house = await house_at(f"{SATURDAY} 06:10", {"input_select.house_mode": "Night",
                                                  "input_select.wake_up_weekends": "Off"})
    await house.hass.services.async_call("input_datetime", "set_datetime",
                                         {"entity_id": "input_datetime.wake_saturday_at", "time": "07:00:00"}, blocking=True)
    house.set("input_select.wake_saturday", "Set time")
    await house.advance(minutes=22)                          # 6:32
    assert house.state("script.wake_up") == "on"
    await house.advance(minutes=30)                          # 7:02
    assert house.said("Good morning")
    await house.advance(minutes=10)                          # 7:12, nobody seen
    assert house.said("Time to get up"), "a time set on purpose is the full alarm"


async def test_a_nudge_moves_the_next_morning_and_back_again(house_at):
    house = await house_at(f"{TUESDAY} 04:30", {"input_select.house_mode": "Night"})
    await house.run("wake_nudge", minutes=15)
    assert house.attr("sensor.bedtime_plan", "wake").startswith(f"{TUESDAY}T05:40")
    await house.run("wake_nudge", minutes=-30)
    assert house.attr("sensor.bedtime_plan", "wake").startswith(f"{TUESDAY}T05:10")
    await house.run("wake_once_clear")
    assert house.attr("sensor.bedtime_plan", "wake").startswith(f"{TUESDAY}T05:25")


async def test_the_week_lays_out_each_morning(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    await house.hass.services.async_call("input_datetime", "set_datetime",
                                         {"entity_id": "input_datetime.wake_thursday_at", "time": "05:30:00"}, blocking=True)
    house.set("input_select.wake_thursday", "Set time")
    house.set("input_select.wake_friday", "No alarm")
    await house.advance(minutes=2)
    days = house.attr("sensor.wake_ups_this_week", "days")
    assert [d["day"] for d in days] == ["Wed", "Thu", "Fri", "Sat", "Sun", "Mon", "Tue"]
    assert (days[0]["time"], days[0]["what"]) == ("5:25", "sunrise and alarm")
    assert (days[1]["time"], days[1]["source"]) == ("5:30", "week")
    assert days[2]["what"] == "nothing"
    assert days[3]["what"] == "nothing", "days off are Off on the bench"
    assert house.state("sensor.wake_ups_this_week") == "Wed 5:25"


async def test_the_preview_puts_the_bedroom_back(house_at):
    house = await house_at(f"{TUESDAY} 21:00", {"input_select.house_mode": "Calm"})
    house.job("light.living_room_lamp", "dawn")
    # a hand's hold to keep, the way the by-hand check leaves one
    house.hass.bus.async_fire("light_hold", {"entity": "light.living_room_lamp", "priority": 2, "minutes": 180,
                                             "source": "manual"})
    await house.advance(seconds=30)
    held = (house.attr("sensor.light_arbiter", "holds") or {}).get("light.living_room_lamp")
    assert held and held["source"] == "manual"
    await house.hass.services.async_call("script", "turn_on", {"entity_id": "script.wake_up_preview",
                                                              "variables": {"minutes": 2}})
    await house.advance(seconds=20)
    lamp = "light.living_room_lamp"
    assert house.is_on(lamp) and house.attr(lamp, "hs_color")[0] < 8, "it starts red"
    await house.advance(minutes=2.5, step=1)
    assert house.state("script.wake_up_preview") == "off"
    holds = house.attr("sensor.light_arbiter", "holds") or {}
    assert all(h["source"] != "preview" for h in holds.values()), "the preview lets go"
    assert holds.get("light.living_room_lamp", {}).get("source") == "manual", "the hand's hold is back"
    assert house.called("scene.turn_on"), "and the lights back as they were"
    assert not house.said("Good morning")



async def test_two_changes_while_the_calendar_answers_both_count(house_at):
    # the plan stops to ask the work calendar. When that was the sensor's own action, it ran one at
    # a time: a second change while the first was waiting got turned away, and the sensor rendered
    # with no plan at all (a restart's one-minute wait did the same)
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening", "calendar.work": "off"})
    answer = asyncio.Event()

    async def slow_calendar(call: ServiceCall):
        await answer.wait()
        return {"calendar.work": {"events": []}}

    house.hass.services.async_register("calendar", "get_events", slow_calendar, supports_response=SupportsResponse.ONLY)
    house.set("input_select.wake_thursday", "No alarm")       # tonight plans Wednesday, so not this one
    await house.settle()
    await house.hass.services.async_call("input_datetime", "set_datetime",
                                         {"entity_id": "input_datetime.wake_wednesday_at", "time": "06:15:00"}, blocking=True)
    house.set("input_select.wake_wednesday", "Set time")
    await house.settle()
    answer.set()
    await house.advance(seconds=30)
    assert house.state("sensor.bedtime_plan") not in ("unavailable", "unknown")
    assert house.attr("sensor.bedtime_plan", "wake").startswith("2026-10-14T06:15"), "the last change got through"
