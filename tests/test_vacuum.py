"""The vacuum (packages/vacuum.yaml): the house's own record of each run, the tanks counted in mop
washes, and a clean started the way the page has it picked. The record is there because the robot's
own "last clean" sat on 31 October all of November, and the leaving routine went by it."""

TUESDAY = "2026-10-13"

ROBOT = {
    "vacuum.robot_vacuum": ("docked", {"fan_speed_list": ["quiet", "balanced", "turbo", "max", "off"], "fan_speed": "balanced"}),
    "select.robot_vacuum_mop_intensity": ("medium", {"options": ["off", "low", "medium", "high"]}),
    "select.robot_vacuum_mop_mode": ("standard", {"options": ["standard", "deep_plus", "fast"]}),
    "binary_sensor.robot_vacuum_cleaning": "off",
    "binary_sensor.robot_vacuum_mop_attached": "on",
    "sensor.robot_vacuum_status": "charging",
    "sensor.robot_vacuum_current_room": "Kitchen",
    "sensor.robot_vacuum_dock_dock_error": "ok",
    "sensor.robot_vacuum_cleaning_time": "0",
    "sensor.robot_vacuum_cleaning_area": "0",
    "binary_sensor.bedroom_door": "on",
    "binary_sensor.bathroom_door": "on",
}


async def a_run(house, rooms=("Living room", "Bedroom", "Kitchen"), washes=2, minutes=49, area=32.7):
    """One clean the way the robot reports it: off the dock, room to room, back to wash the mop"""
    house.set("binary_sensor.robot_vacuum_cleaning", "on")
    house.set("vacuum.robot_vacuum", "cleaning")
    house.set("sensor.robot_vacuum_status", "cleaning")
    await house.settle()
    for r in rooms:
        house.set("sensor.robot_vacuum_current_room", r)
        await house.advance(minutes=5)
    for _ in range(washes):
        house.set("sensor.robot_vacuum_status", "washing_the_mop")
        await house.settle()
        house.set("sensor.robot_vacuum_status", "cleaning")
        await house.advance(minutes=2)
    house.set("sensor.robot_vacuum_cleaning_time", str(minutes))
    house.set("sensor.robot_vacuum_cleaning_area", str(area))
    house.set("binary_sensor.robot_vacuum_cleaning", "off")
    house.set("vacuum.robot_vacuum", "docked")
    house.set("sensor.robot_vacuum_status", "charging")
    await house.advance(seconds=30)


async def test_the_house_keeps_its_own_record_of_a_run(house_at):
    house = await house_at(f"{TUESDAY} 09:00", ROBOT)
    await a_run(house)
    run = house.hass.states.get("sensor.vacuum_last_run")
    assert run.state not in ("unknown", "unavailable")
    assert run.attributes["rooms"] == ["Living room", "Bedroom", "Kitchen"]
    assert run.attributes["washes"] == 2 and run.attributes["mopped"] is True
    assert run.attributes["minutes"] == 49 and run.attributes["area"] == 32.7
    assert run.attributes["running"] is False
    assert len(run.attributes["runs"]) == 1


async def test_leaving_an_hour_after_a_clean_doesnt_send_it_again(house_at):
    """30 November: the robot's own last clean said a month ago, so every leaving sent it out"""
    house = await house_at(f"{TUESDAY} 09:00", {**ROBOT, "input_select.house_mode": "Day",
                                                "sensor.robot_vacuum_battery": "90",
                                                "sensor.robot_vacuum_last_clean_end": "2026-09-13T10:00:00+00:00"})
    await a_run(house)
    await house.hass.services.async_call("input_select", "select_option",
                                         {"entity_id": "input_select.vacuum_when_leaving", "option": "Always"}, blocking=True)
    house.forget()
    await house.advance(minutes=60)
    house.set("person.resident", "not_home")
    house.set("sensor.phone_ssid", "Not Connected")
    await house.advance(minutes=4)
    assert house.state("input_select.house_mode") == "Away"
    assert not house.called("vacuum.start") and not house.called("vacuum.clean_area")


async def test_the_tanks_count_washes_and_learn_their_size(house_at):
    house = await house_at(f"{TUESDAY} 09:00", ROBOT)
    for _ in range(5):
        await a_run(house)
    assert house.state("counter.vacuum_clean_tank") == "10"
    assert house.state("counter.vacuum_dirty_tank") == "10"
    assert house.state("counter.vacuum_mop_pads") == "10"
    # the dock says the clean water's run out: ten washes is the tank
    house.set("sensor.robot_vacuum_dock_dock_error", "water_empty")
    house.set("binary_sensor.robot_vacuum_dock_clean_water_box", "on")
    await house.settle()
    assert float(house.state("input_number.vacuum_clean_tank_size")) == 10
    # filled again
    house.set("binary_sensor.robot_vacuum_dock_clean_water_box", "off")
    house.set("sensor.robot_vacuum_dock_dock_error", "ok")
    await house.settle()
    assert house.state("counter.vacuum_clean_tank") == "0"
    assert house.state("counter.vacuum_dirty_tank") == "10", "the dirty tank wasn't touched"


async def test_a_dropout_doesnt_count_as_the_tank_running_dry_again(house_at):
    """21 November: the integration dropped out every few minutes all night, empty tank and all"""
    house = await house_at(f"{TUESDAY} 09:00", {**ROBOT, "sensor.robot_vacuum_dock_dock_error": "water_empty"})
    await house.hass.services.async_call("counter", "set_value", {"entity_id": "counter.vacuum_clean_tank", "value": 2}, blocking=True)
    for _ in range(3):
        house.set("sensor.robot_vacuum_dock_dock_error", "unavailable")
        await house.settle()
        house.set("sensor.robot_vacuum_dock_dock_error", "water_empty")
        await house.settle()
    assert float(house.state("input_number.vacuum_clean_tank_size")) == 0
    assert house.state("counter.vacuum_clean_tank") == "2"


async def test_start_does_what_was_picked_then_goes_back_to_the_usual(house_at):
    house = await house_at(f"{TUESDAY} 09:00", ROBOT)
    await house.hass.services.async_call("input_select", "select_option",
                                         {"entity_id": "input_select.vacuum_plan_what", "option": "Vacuum"}, blocking=True)
    await house.hass.services.async_call("input_select", "select_option",
                                         {"entity_id": "input_select.vacuum_plan_how", "option": "Deep"}, blocking=True)
    await house.run("vacuum_plan_room", room="kitchen")
    await house.run("vacuum_plan_room", room="bedroom")
    await house.run("vacuum_plan_room", room="bedroom")
    assert house.state("input_text.vacuum_plan_rooms") == "kitchen"
    await house.run("vacuum_go")
    assert house.called("vacuum.set_fan_speed", fan_speed="max")
    assert house.called("select.select_option", entity_id="select.robot_vacuum_mop_intensity", option="off")
    (area,) = house.called("vacuum.clean_area")
    assert area.data["cleaning_area_id"] == ["kitchen"]
    assert house.state("input_select.vacuum_plan_what") == "Vacuum and mop"
    assert house.state("input_select.vacuum_plan_how") == "Standard"
    assert house.state("input_text.vacuum_plan_rooms") == ""


async def test_the_house_says_when_it_cant_mop(house_at):
    house = await house_at(f"{TUESDAY} 09:00", {**ROBOT, "sensor.robot_vacuum_dock_dock_error": "water_empty"})
    result = await house.hass.services.async_call("script", "vacuum_clean", {}, blocking=True, return_response=True)
    assert "clean water tank's empty" in result["note"]
    assert "isn't mopping" in house.state("sensor.needs_attention")


async def test_runs_from_before_carry_over(house_at):
    """The history goes in once by hand (vacuum_runs_seed), last run and all"""
    house = await house_at(f"{TUESDAY} 09:00", ROBOT)
    house.hass.bus.async_fire("vacuum_runs_seed", {
        "last": "2026-10-13T12:30:00+00:00", "minutes": 49, "area": 32.7, "mopped": True, "washes": 3,
        "rooms": ["Living room", "Kitchen"],
        "runs": [{"end": "2026-10-1%dT12:00:00+00:00" % d, "minutes": m, "area": 33, "rooms": 5, "washes": 2,
                  "mopped": True, "whole": True} for d, m in [(0, 46), (1, 50), (2, 52)]]})
    await house.settle()
    run = house.hass.states.get("sensor.vacuum_last_run")
    assert run.state.startswith("2026-10-13T12:30")
    assert run.attributes["minutes"] == 49 and run.attributes["mopped"] is True
    assert run.attributes["typical_minutes"] == 50
