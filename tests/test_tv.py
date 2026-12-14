"""The TV's status and power as the house reads them from dumpsys (packages/tv.yaml)."""

import os
import stat
import subprocess

import pytest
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


class SoundbarTV(BenchTV):
    """A TV on a soundbar, with the house's commands really run, in a shell, against stand-ins for the
    three programs they use. A soundbar on HDMI moves one step for a volume command, whatever level
    the command asks for, and its mute keeps the level (the real one, 14 December 2026). With step
    100 it's the TV's own speakers"""

    def __init__(self, hass, tmp, level=7, muted=False, step=1, wake="Awake"):
        super().__init__(hass, wake)
        self.dir, self.step = tmp, step
        (tmp / "level").write_text(str(level))
        (tmp / "muted").write_text("true" if muted else "false")
        (tmp / "keys").write_text("")
        self._program("dumpsys", f'''cd {tmp}; m=$(cat muted); v=$(cat level); [ $m = true ] && v=0
case $1 in power) echo "  mWakefulness={wake}";; window) echo "  mCurrentFocus=Window{{1 u0 com.amazon.tv.launcher/x}}";;
audio) printf -- "- STREAM_MUSIC:\\n   Muted: $m\\n   Muted Internally: false\\n   Min: 0\\n   Max: 100\\n   streamVolume:$v\\n";; esac''')
        self._program("cmd", f'''cd {tmp}; v=$(cat level); echo press >> keys; d=$(($6 - v)); [ $d -gt {step} ] && d={step}; [ $d -lt -{step} ] && d=-{step}
echo $((v + d)) > level''')
        self._program("input", f'''cd {tmp}; echo $2 >> keys; if [ $(cat muted) = true ]; then echo false > muted; else echo true > muted; fi''')

    def _program(self, name, body):
        f = self.dir / name
        f.write_text("#!/bin/sh\n" + body + "\n")
        f.chmod(f.stat().st_mode | stat.S_IEXEC)

    async def adb_shell(self, command):
        self.sent.append(command)
        env = {**os.environ, "PATH": f"{self.dir}:{os.environ['PATH']}"}
        return subprocess.run(["bash", "-c", command.replace("/data/local/tmp", str(self.dir))],
                              env=env, capture_output=True, text=True, timeout=20).stdout

    level = property(lambda self: int((self.dir / "level").read_text()))
    muted = property(lambda self: (self.dir / "muted").read_text().strip() == "true")
    pressed = property(lambda self: (self.dir / "keys").read_text().split())


@pytest.mark.parametrize(("ask", "start", "muted", "step", "ends"), [
    ({"level": 12}, 7, False, 1, 12),       # a soundbar, walked there
    ({"level": 0}, 7, False, 1, 0),
    ({"level": 12}, 7, False, 100, 12),     # the TV's own speakers, there in one
    ({"step": "up"}, 8, False, 1, 10),
    ({"step": "down"}, 8, False, 1, 6),
    ({"step": "down"}, 0, False, 1, 0),
    ({"step": "up"}, 8, True, 1, 10),       # muted: the sound back first, then a step from where it was
])
async def test_the_volume_gets_to_the_level_it_was_asked_for(house_at, tmp_path, ask, start, muted, step, ends):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = SoundbarTV(house.hass, tmp_path, start, muted, step)
    await run(house, "tv_volume", **ask)
    assert tv.level == ends and not tv.muted
    assert tv.pressed.count("press") == (1 if step == 100 else abs(ends - start)), "never a press too many"


async def test_a_volume_that_wont_move_gives_up(house_at, tmp_path):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = SoundbarTV(house.hass, tmp_path, 7, step=0)
    await run(house, "tv_volume", level=12)
    assert tv.pressed == ["press"]


async def test_jarvis_listening_really_silences_a_soundbar(house_at, tmp_path):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = SoundbarTV(house.hass, tmp_path, 7)
    await run(house, "tv_duck", duck=True)
    await run(house, "tv_duck", duck=True)
    assert tv.muted and tv.level == 7 and len(tv.pressed) == 1, "twice doesn't press it back on"
    await run(house, "tv_duck", duck=False)
    assert not tv.muted and tv.level == 7, "and back where it was"


async def test_a_tv_turned_up_while_jarvis_listens_stays_turned_up(house_at, tmp_path):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = SoundbarTV(house.hass, tmp_path, 8)
    await run(house, "tv_duck", duck=True)
    await run(house, "tv_volume", step="up")
    await run(house, "tv_duck", duck=False)
    assert not tv.muted and tv.level == 10


async def test_a_tv_muted_by_hand_stays_muted_after_jarvis(house_at, tmp_path):
    house = await house_at(f"{TUESDAY} 20:00", {"input_select.house_mode": "Evening"})
    tv = SoundbarTV(house.hass, tmp_path, 8, muted=True)
    await run(house, "tv_duck", duck=True)
    await run(house, "tv_duck", duck=False)
    assert tv.muted and not tv.pressed
