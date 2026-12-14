# Testing the house against a clock

The first real morning the alarm was supposed to run, it didn't. Every test I'd done before that
called the wake-up script directly, and the script was fine. The trigger was what broke, and nothing
had ever pulled it. So the tests here run the house the way it runs every day, with its own
packages, its own triggers and a clock that moves forward minute by minute, and only the outside
world faked.

## The bench

```mermaid
flowchart LR
    T[A test<br/>4:50 on a Tuesday] --> H[Home Assistant 2026.10.0<br/>the real packages]
    H --> L[Bench lights<br/>answer like Matter]
    H --> R[Everything else<br/>recorded, not called]
    C[Frozen clock<br/>30 s ticks] --> H
    H --> Q[Asserts: said it?<br/>bedroom at 100?]
```

It runs on the Hub (`host/90-test-env.sh`), because Home Assistant doesn't run on Windows or macOS.
`tests/house.py` builds a made-up house on it, from the packages as `tools/build.py --bench` makes
them. The lights answer like Matter ones, in the same tick and carrying the command's context,
because that's what the by-hand detector keys on. Everything else is recorded, so a test can ask
"did it send that to the phone?", and time only moves when a test says so.

Three things about it that would bite again:

- `hass.async_block_till_done()` deadlocks here. The wake-up sits in a one-minute delay that only the
  next tick of the frozen clock can release, so the bench yields to the event loop a couple of hundred
  times instead
- A starting state set for an entity that a package makes itself takes the name, and the real one
  comes up as `_2` with nothing reading it. The bench refuses to build when that happens
- A template's id comes from its name unless `default_entity_id` pins it, so the bench also refuses an
  entity sitting under an id nothing reads

## What a test looks like

```python
async def test_walking_out_of_the_bedroom_stops_the_alarm(house_at):
    house = await house_at("2026-10-13 04:50", {"input_select.house_mode": "Night",
                                                "binary_sensor.bedroom_door": "off"})
    await house.advance(minutes=37)                      # 5:27, good morning said
    assert house.said("Good morning")
    house.forget()
    house.set("binary_sensor.bedroom_door", "on")
    await house.settle()
    assert house.attr("sensor.seen_up", "how") == "out of the bedroom"
    await house.advance(minutes=15)
    assert not house.said("Time to get up")
```

Nothing in it calls a script. It sets the world, moves the clock, and checks what the house did.

An automation that errors usually just looks like it did nothing, and a test that expects nothing
then passes. So any error, failed condition or undefined template variable logged by the house's own
automations, scripts or templates fails the test (`no_silent_errors` in `tests/conftest.py`). A test
that's meant to see one says so with `@pytest.mark.expect_errors(...)`.

## Running it

`tools/ha-apps.sh` runs the whole bench before anything gets copied to Home Assistant, and stops if
anything fails. `tools/test.sh` runs it on its own and passes arguments through:

```bash
tools/test.sh -k wake -x
```

It runs four at a time (`TEST_WORKERS`), at the lowest priority and under a memory cap, because
[one run without it took the house down](lessons.md). With nothing changed since the last full pass
it skips the run, and `TEST_FRESH=1` runs it anyway.

If you'd rather not give it the 900 MB, skip `host/90-test-env.sh` and deploy with `SKIP_TESTS=1`.
The house runs the same either way, you just lose the net under changes to the packages.
