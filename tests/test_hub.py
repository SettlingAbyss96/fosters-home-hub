"""The Hub box restarting itself at a quiet moment after the kiosk watchdog asks (packages/hub.yaml)"""
from test_car import TUESDAY, charging, on_the_home_charger

QUIET = {"binary_sensor.hub_500_restart_wanted": "off", "binary_sensor.hub_500_motion": "off",
         "assist_satellite.hub_500_voice_assist_satellite": "idle",
         "media_player.hub_500_voice_media_player": "idle", "input_select.house_mode": "Night"}


def restarts(house):
    return house.called("button.press", entity_id="button.hub_500_restart")


async def test_it_restarts_once_the_watchdog_asks_and_nothing_is_going_on(house_at):
    house = await house_at(f"{TUESDAY} 01:40", QUIET)
    await house.advance(minutes=10)
    assert not restarts(house), "nobody asked"
    house.set("binary_sensor.hub_500_restart_wanted", "on")
    await house.advance(minutes=2)
    assert len(restarts(house)) == 1


async def test_it_waits_for_an_alarm_to_finish(house_at):
    house = await house_at(f"{TUESDAY} 01:40", {**QUIET, "input_boolean.car_charger_alarm": "on"})
    await house.advance(minutes=10)
    house.set("binary_sensor.hub_500_restart_wanted", "on")
    await house.advance(minutes=15)
    assert not restarts(house), "not with the charger alarm going"
    house.set("input_boolean.car_charger_alarm", "off")
    await house.advance(minutes=6)
    assert len(restarts(house)) == 1, "and at the next 5 minutes once it's over"


async def test_it_waits_while_anyone_is_at_the_screen_or_it_is_talking(house_at):
    house = await house_at(f"{TUESDAY} 14:00", {**QUIET, "input_select.house_mode": "Home",
                                                 "binary_sensor.hub_500_restart_wanted": "on"})
    house.set("binary_sensor.hub_500_motion", "on")
    house.set("assist_satellite.hub_500_voice_assist_satellite", "responding")
    await house.advance(minutes=20)
    assert not restarts(house)
    house.set("binary_sensor.hub_500_motion", "off")
    await house.advance(minutes=11)
    assert not restarts(house), "still talking"
    house.set("assist_satellite.hub_500_voice_assist_satellite", "idle")
    await house.advance(minutes=6)
    assert len(restarts(house)) == 1


async def test_not_just_before_the_charger_alarm(house_at):
    # charging from 5 PM, so the session ends at 9 and the alarm is at 9:15, 5 minutes before the fees
    house = await house_at(f"{TUESDAY} 20:30", {**QUIET, **charging("2026-10-14T03:00:00+00:00"),
                                                **on_the_home_charger("2026-10-13T17:00:00"),
                                                "input_number.car_home_charger_grace": "20",
                                                "binary_sensor.hub_500_restart_wanted": "on"})
    await house.advance(minutes=21)                       # 8:51, the 8:45 check went
    assert restarts(house), "half an hour before the alarm is enough to be back up (the bench never restarts, so it keeps pressing)"
    house.forget()
    house.set("binary_sensor.hub_500_restart_wanted", "off")
    await house.advance(minutes=5)                        # 8:56, asked again 19 minutes before the alarm
    house.set("binary_sensor.hub_500_restart_wanted", "on")
    await house.advance(minutes=12)                       # 9:08, past the 9:00 and 9:05 checks
    assert not restarts(house), "too close to the alarm"
