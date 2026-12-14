"""The TV's status and power as the house reads them from dumpsys (packages/tv.yaml)."""

from homeassistant.core import SupportsResponse

from house import BenchTV

TUESDAY = "2026-10-13"


async def run(house, script, seconds=40, **data):
    """The script to its end, with the clock running, and what it answered"""
    call = house.hass.async_create_task(house.hass.services.async_call(
        "script", script, data, blocking=True, return_response=True))
    took = 0
    await house.settle()
    while not call.done() and took < seconds:
        await house.advance(seconds=1, step=1)
        took += 1
    return (await call), took


async def test_off_takes_one_key_and_no_waiting_around(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = BenchTV(house.hass, "Awake")
    said, took = await run(house, "tv_power", power="off")
    assert said["done"] is True and tv.keys == ["KEYCODE_SLEEP"]
    assert took <= 2, "the TV was off on the first trip, nothing left to wait for"
    assert house.state("sensor.tv_status") == "Off"


async def test_a_slow_tv_gets_the_key_once_and_is_waited_for(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = BenchTV(house.hass, "Asleep", slow=3)
    said, _ = await run(house, "tv_power", power="on")
    assert said["done"] is True and said["woken"] is True
    assert tv.keys == ["KEYCODE_POWER"], "POWER is a flip, a second one would put it in ambient mode"


async def test_ambient_from_off_goes_through_awake(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = BenchTV(house.hass, "Asleep", slow=1)
    said, took = await run(house, "tv_power", power="ambient")
    assert said["done"] is True and tv.keys == ["KEYCODE_POWER", "KEYCODE_POWER"]
    assert took >= 2, "it needs a moment after waking before it takes the second one"
    assert house.state("sensor.tv_status") == "Ambient mode"


async def test_ambient_when_its_already_there_is_left_alone(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = BenchTV(house.hass, "Dreaming")
    said, _ = await run(house, "tv_power", power="ambient")
    assert said["done"] is True and not tv.keys


async def test_an_app_on_a_tv_thats_on_opens_on_the_first_trip(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = BenchTV(house.hass, "Awake")
    said, took = await run(house, "tv_open_app", app="Netflix")
    assert said == {"opened": True, "app": "Netflix"}
    assert tv.launched == ["LAUNCHER"] and not tv.keys and took == 0


async def test_an_app_on_a_tv_thats_off_wakes_it_first(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = BenchTV(house.hass, "Asleep", slow=1)
    said, _ = await run(house, "tv_disney_plus")
    assert said["opened"] is True
    assert tv.keys == ["KEYCODE_POWER"] and tv.launched == ["LAUNCHER"]


async def test_an_app_that_never_comes_up_says_so(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = BenchTV(house.hass, "Awake", slow=99)
    said, _ = await run(house, "tv_open_app", app="Spotify")
    assert said["opened"] is False
    assert tv.launched == ["LAUNCHER", "LEANBACK_LAUNCHER", "LEANBACK_LAUNCHER"], "three goes"


async def test_a_tv_that_stops_answering_is_not_done(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = BenchTV(house.hass, "Awake")

    async def gone(command):
        tv.sent.append(command)
        raise TimeoutError

    tv.adb_shell = gone
    said, _ = await run(house, "tv_power", power="off")
    assert said["done"] is False
    assert sum("KEYCODE_SLEEP" in c for c in tv.sent) == 1, "the key may have landed, so it's never sent twice"


def answers(house, response):
    """The TV answering every command with this"""
    return BenchTV(house.hass, says=response)


async def test_a_tv_dozing_after_its_sleep_timer_is_off(house_at):
    # off on its own timer, a TV can sit in a screen-off doze, which read as On until this
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    answers(house, "  mWakefulness=Dozing\n  mCurrentFocus=null\n")
    house.hass.bus.async_fire("tv_changed", {})
    await house.advance(seconds=2)
    assert house.state("sensor.tv_status") == "Off"


async def test_off_when_its_already_dozing_is_done(house_at):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = answers(house, "  mWakefulness=Dozing\n")
    response = await house.hass.services.async_call("script", "tv_power", {"power": "off"}, blocking=True, return_response=True)
    await house.settle()
    assert response["done"] is True
    assert all("if ! is 'Asleep|Dozing'; then input keyevent" in c for c in tv.sent if "KEYCODE" in c), "no key unless it's on"


async def test_an_asleep_tv_only_gets_asked_if_its_awake_and_keeps_its_volume(house_at):
    # the whole reading every 15 s comes to about 5,800 a day, mostly to a TV that's off. Asleep it
    # only answers the first question, and its volume and mute stay
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = answers(house, "")
    home = "mWakefulness=Awake\n  mCurrentFocus=Window{1 u0 com.amazon.tv.launcher/x}\n"
    for muted, volume in (("true", None), ("false", 12)):
        tv.says = home + f"   Muted: {muted}\n   streamVolume:12\n"
        house.hass.bus.async_fire("tv_changed", {})
        await house.advance(seconds=2)
        assert house.state("sensor.tv_status") == "Home screen"
        tv.says = "mWakefulness=Asleep\n"
        house.hass.bus.async_fire("tv_changed", {})
        await house.advance(seconds=2)
        assert house.state("sensor.tv_status") == "Off"
        assert house.attr("sensor.tv_status", "muted") is (muted == "true")
        assert house.attr("sensor.tv_status", "volume") == volume
    command = tv.sent[-1]
    assert "*Asleep*|*Dozing*) ;;" in command, "asleep, nothing past the first question"


async def test_without_its_connection_the_tv_is_asked_the_slow_way(house_at):
    # the connection is the androidtv integration's own, and an update could move it
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})

    async def adb_command(call):
        house.set("media_player.fire_tv", "off", adb_response="  mWakefulness=Asleep\n")

    house.hass.services.async_register("androidtv", "adb_command", adb_command, supports_response=SupportsResponse.OPTIONAL)
    said = await house.hass.services.async_call("house_control", "tv", {"command": "dumpsys power"},
                                                blocking=True, return_response=True)
    assert said == {"answer": "mWakefulness=Asleep"}
