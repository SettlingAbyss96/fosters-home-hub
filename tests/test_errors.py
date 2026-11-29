"""The error alert, and the "Error in" it leaves on the attention line."""

TUESDAY = "2026-10-13"
BLEND = "homeassistant.components.automation.lights_blend_toward_the_look"


async def broke(house, name=BLEND):
    house.hass.bus.async_fire("system_log_event", {"name": name, "level": "ERROR", "message": ["Action house_control.look not found"]})
    await house.settle()


async def test_an_error_is_one_alert_and_clears_once_it_runs_again(house_at):
    house = await house_at(f"{TUESDAY} 17:00:10", {"input_select.house_mode": "Day", "input_text.lights_look": "day"})
    await broke(house)
    await broke(house)
    alerts = house.phoned("Something broke")
    assert len(alerts) == 1 and "Lights blend toward the look" in str(alerts[0].data)
    assert "Error in lights blend toward the look" in house.state("sensor.needs_attention")

    await house.advance(minutes=1)                    # 17:01:10, the blend's ticked since
    assert "Error in" not in house.state("sensor.needs_attention")

    await broke(house)                                # and broke again
    assert "Error in lights blend toward the look" in house.state("sensor.needs_attention")
    assert len(house.phoned("Something broke")) == 1, "one alert per thing per six hours"
