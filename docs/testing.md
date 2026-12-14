# Testing the house against a clock

*Level 2 to 3. Scenario tests on a real Home Assistant with a frozen clock, why they're built that
way, and what they've caught.*

The first real morning the alarm was supposed to run, it didn't. The automation that starts it
errored every minute from its first tick, because a time handed through a variable comes out as text
and you can't subtract text from a time, and a stray quote mark meant that even fixed, it would have
decided I was already up. Every test I'd done before that called the wake-up script directly. The
script was fine. The trigger was what broke, and nothing had ever pulled it.

There's a research line on exactly this. Ur and colleagues (CHI 2014) found trigger-action rules
easy to write and easy to get subtly wrong, and Brackenbury and colleagues (CHI 2019) sorted the
bugs people make into ten classes, with timing and "the trigger fired but a condition disagreed"
among the worst. So the tests here run the house the way it runs every day: its own packages, its
own triggers, a clock that moves forward minute by minute, and only the outside world faked.

## The bench

```mermaid
flowchart LR
    T[A test<br/>4:50 on a Tuesday] --> H[Home Assistant 2026.10.0<br/>the real packages]
    H --> L[Bench lights<br/>answer like Matter]
    H --> R[Everything else<br/>recorded, not called]
    C[Frozen clock<br/>30 s ticks] --> H
    H --> Q[Asserts: said it?<br/>bedroom at 100?]
```

It runs on the Hub (`host/90-test-env.sh`): Home Assistant itself, the same version as the VM,
installed through `pytest-homeassistant-custom-component` 0.13.371 in its own Python 3.14, so the
template engine under test is the one that runs the house.

`tests/house.py` builds a house on it, a made-up one with its own rooms, lights and routine (an early
start, so a workday's wake time is 5:25 and the tests can name the minutes). Every package loads
the way `tools/build.py --bench` makes it for a house with nothing filled in, no form of address and
every thing called by its plain name, with the custom templates and the helpers (input booleans,
selects, timers), and the areas, labels and the generated light lists are set up the way
`tools/setup_ha.py` sets them up from a `house.toml`, so the looks find their lights by layer and
job. The
lights are fakes that answer like Matter ones: a command changes the state inside the same tick and
carries the command's context, a person changing one carries none, and a colour light keeps its last
colour when it's only given a brightness, the way real colour lamps do. That difference is what the
by-hand detector keys on, so the fakes have to get it right. A fake that dims also says it can fade,
because Home Assistant drops the transition for a light that doesn't, and for a while that meant the
tests checking a fade only ever saw 0. `house.cant_fade` makes one ignore a fade and
`house.lands_short` makes one land a point under a new level, the way the Govee floor lamp does both.
`house.answers_late` has one take its time answering. The TV is a small fake on the far end of the
ADB connection (`BenchTV`), which wakes up and opens apps a few questions after it was asked to, like
the real one. Everything else (notifications, announcements, the vacuum) is recorded instead of called, so a test can ask "did it send
that to the phone?" or "did it say good morning?". And time only moves when a test says so, in 30-second ticks,
each one firing Home Assistant's time listeners the way a minute on the wall would.

One trap worth writing down. The obvious way to wait for the house to finish reacting is
`hass.async_block_till_done()`, and it deadlocks here: the wake-up sits in a one-minute delay that
only the next tick of the frozen clock can release, and the clock doesn't tick while the test is
waiting. So the bench lets things settle by yielding to the event loop a couple of hundred times
instead.

And one it fell into. The bench used to set a starting state for `binary_sensor.at_the_desk`, the
"At the desk" template, before the packages loaded. Home Assistant saw the name taken and gave the
real template `at_the_desk_2`, so every asleep and wake-up test read a desk that was always off,
and the bug that kept the house from noticing I was asleep ([sensing.md](sensing.md#asleep))
couldn't show up here. The bench leaves it alone now, and the night it broke is a test that fails
with the old 35 W line. Then it fell in again with `sensor.tv_status` and `binary_sensor.tv_picture`,
so the TV tests were reading stand-ins, and that's when the bench learned to refuse to build at all
when a package's entity comes up as `_2`. Its cousin turned up when my own house moved onto this
repo: a template's id comes from its name unless `default_entity_id` pins it, and "Phone on the home
Wi-Fi" was coming up as `binary_sensor.phone_on_the_home_wi_fi` while every package read
`binary_sensor.phone_on_home_wifi`. No test arrives by the Wi-Fi name alone, so nothing noticed, and
now the bench refuses a package entity sitting under an id nothing reads when the packages read its
unique id.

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

## Errors in the log fail the test

An automation that errors usually just looks like it did nothing, and a test that expects nothing
then passes. The by-hand detector did exactly that: it errored on every light without a brightness,
and its tests passed. So any error, failed condition or undefined template variable logged by the
house's own automations, scripts or templates fails the test now (`no_silent_errors` in
`tests/conftest.py`). A test that's meant to see an error, like the wake-up with a dead bedroom
light, says so with `@pytest.mark.expect_errors(...)`.

## What's covered

| File | Tests | What it pins down |
|---|---|---|
| `test_wake.py` | 29 | the wake-up from its real trigger, the backstop, a dead light, a broken plan, every way of saying you're up, the morning briefing written ahead and with no chores in it, the night in it (the doorbell, a reminder three times as one line), stale words written again, asking again getting the whole briefing, asking before the Hub sees you, a reminder already dealt with left out, a bad night said plainly against the month, an ordinary night just its numbers, a restart only when something didn't come back from it, the backup only when it failed, a few minutes up at 4 AM not being the morning, a dawn lamp starting the sunrise in colour and carrying on after a restart, and never going back to red when the whole alarm gets slept through or the dawn gets called off, the alarm's own voice on the computer not counting as you up, nor the Hub's motion going off right after it speaks, up then back to bed getting the whole house, a dead cloud key going straight to the house's own briefing |
| `test_lights.py` | 32 | nobody waiting for a bulb to answer, two commands to one light staying in order, one that never answers still getting the next try, the gate, holds, by hand against by the house (a hand on a dimmer mid-fade too), the colour and brightness split, a no-dim kitchen left alone, a look never switching a task light on, the light curve through a day, nothing below 2700 K, Calm the hour before bed, blend steps too small to see, a lamp that can't fade getting its steps straight there and never a fade, a step a lamp didn't take not sent again, a lamp that restarted going straight back, a few more tries at a light that stayed on while you're out, an overhead standing in for a dead lamp, dark for a film, a lamp that restarts in the middle of a fade going back too, a colour never going without its brightness, a colour picked in the app staying and one the house asked for not counting as a hand |
| `test_asleep.py` | 11 | the filter: it takes a while, has memory, wakes for a real sign of life, not for a phone finishing its charge or a computer charging on the desk, the bedroom radar over the desk plug, the desk counting when it's in use without chattering, and the desk's power with the agent down not being anyone |
| `test_blocks.py` | 10 | the control core's pieces alone, as plain Python: the Bayes step, hysteresis, the low-pass step response, PID with and without windup, the gate, a light reporting back against a hand, the light curve through a day and without a plan, one step of the asleep filter |
| `test_core.py` | 1 | a house on the old templates moving over to the control core: the same entity ids and history, no `_2` copies, the holds it had, and the old by-hand automation gone |
| `test_presence.py` | 35 | a restart while I'm out not counting as the front door, leaving and arriving, with and without the phone, a guest left behind, a lamp switched off from the app on the way out, every light off on the way out and how soon, Away picked by hand (and then out of the door), the car, the doorbell then the door, a door that opens late, the GPS alone not being home, a dead door sensor, the room lit before the door opens, the vacuum started on the way out, the welcome home (from the digest's kit and retired once heard, the old way with no kit, nothing written from it or no Hub address) and the floor lamp's colour coming in, a meeting that's already started being on now rather than next, "more like that" and "less like that" reaching the digest, a phone that stopped reporting not keeping the house home |
| `test_doors.py` | 10 | the vacuum and shut doors, the bathroom, the bedroom door in the morning, on the way home |
| `test_reminders.py` | 2 | reminders go off on time, in order |
| `test_alarms.py` | 7 | the alarm times: one just this once moving the morning, a day set to no alarm staying quiet backstop and all, a set time on a day off still being an alarm, a nudge moving the next morning and back, the week laid out, the sunrise preview putting the bedroom back, two changes close together both counting |
| `test_vacuum.py` | 7 | the house's own record of a run, leaving an hour after a clean not sending it again, the tanks counting washes and learning their size, a dropout not counting as the tank running dry again, a start doing what was picked then going back to the usual, saying when it can't mop, runs from before carrying over |
| `test_lately.py` | 8 | Trends: a later week of sleep, one night at work till dawn not making the week late, a slow drift as a trend, a fever night, nights with no sleep counting as 0 h and said out loud, time out of the house and the laundry, Home getting the biggest moves, no ring and nothing recorded being no lines rather than wrong ones |
| `test_patterns.py` | 18 | the night against its plan, a night with the ring on the charger not being a night without sleep, a night with no sleep still closed at noon with its plan, the ring turning up late after that, the new day's score kept out of the night before, tonight's plan written down at 6 PM two evenings running, a screen left on and unlocked not being you on it, input the house caused not being you, a morning from the alarm to the door, when I got to work and a GPS blip overnight not counting as arriving, the target stepping from where you are, the nudge going by it, to the phone when I'm up away from the Hub and skipped with a reason after half an hour quiet, a 2 AM calendar event not being the first meeting, the pattern lines |
| `test_places.py` | 7 | the timeline on its own: the car found by its Wi-Fi without breaking home, trips with a mode and a commute, a park you stopped going to, a week away not being a usual week, today as a timeline, places you name beating the map, time with friends as a line |
| `test_why.py` | 4 | why, on made-up nights: a bar night's real effect found and the TV's non-effect not claimed, a late night saying where you were, the week put down to the extra bar nights, too few nights saying nothing |
| `test_errors.py` | 1 | an error being one alert that clears once it runs again |
| `test_digest.py` | 33 | the digest on its own: nothing said twice, a kit nobody heard retiring nothing, a repo only ever what's new since last time, the same story from a fork, a forum post and a write-up a week later, the way of telling it never one of the last two, shelves taking turns, late being one thing, old news dropping out, feeds coming in clean, chores and help requests left out, the morning's own openers, a quiet market left out, a big day leading with how big and the why, a move said once and back only when it kept going, a repo that kept growing, a story two more sources picked up, late being only the strongest, market data coming in clean, the care model: your own things first, a commit that touches your printer's modules marked, the interest filter's exact Kalman steps, a source you like coming up more, habituation wearing off, a car recall first and once, a slow slide caught by the CUSUM, a fall weighing more than a rise, other sources on a story counted, points and recalls parsed, a word every post on a forum says counting for nothing there, a recall on a daily driver taking its turn on the shelf |
| `test_journal.py` | 31 | the journal: one position and then the next place is a stay that ended about a drive earlier, a stop and home itself aren't stays, the place the stay most likely was, a crowded block with a poor fix being nowhere in particular (or the market the phone says it's in), the map's tags, work and a new cafe in one question with work first, never the pharmacy, the petrol station or somewhere off the map, somewhere familiar only after a while, the weekly shop only the first time, work once a day, silence asked and an unheard question back next time, an answer kept and the rest of the trip gone with it, never the same question three times running, a location log as history, today read back, no question saying how long you were anywhere, the Hub's own listening (a pause to think not ending it, a key press not starting it, nothing said ending at the wait, three minutes at the most, a long answer to Parakeet in pieces and back whole), and the house asking: after the welcome and through a ramble with the TV quiet, "no, that's it", "not now", silence against a Hub that didn't listen, never with guests, at night, muted or switched off, "ask me about my day", a note and today's journal by voice, every position reaching the Hub, no REST call naming a variable after a Jinja built-in, and nothing sent without the Hub's address |
| `test_car.py` | 32 | a finished charge with the plug still in, every 10 minutes until it's out, plugged in without a session left alone, Unplugged and 15 more minutes from the notification, the home charger's deadline from the car's own plug-in time and nothing away from home, its reminder at 45 minutes and the alarm at 30 through a movie and at night, asleep without Night getting the lights and critical from the first round, quiet from waking through the walk down and into the car (asking the car once in it, the backstop keeping the quiet too), out and back without unplugging ringing again, On my way and the car having the last word, the backstop when the alarm never started, going to Night with the deadline ahead, the car's own estimate starting it early, bedtime and the morning after, a snapshot reaching the Hub and nothing sent when the car has no data, the status line and what Jarvis says, a dead login reloaded after half an hour, a car left unlocked at bedtime said once, and tomorrow short and covered |
| `test_car_hub.py` | 13 | the car's history on its own, over three made-up weeks: snapshots kept only on a change or an hour, miles and °F going in as km and °C and coming back out, a trip that grows, drives named from the phone even when the car reports one hours late, an hour at a cafe splitting one trip into two drives, somebody else's car left out, a charge from plug in to plug out, a usual day and tomorrow, the cold fit, what the battery holds from stretches between charges, and being left plugged in longer lately |
| `test_tv.py` | 23 | the volume and the mute against a soundbar that takes one step a press, with the house's own shell commands really run, power and apps against a TV that takes its time, one key press and never a second, waking it first when it's off, an app that needs the other way in, giving up and saying so, the slow way round when the integration's connection isn't where it was, a TV dozing after its own sleep timer reading as off, "off" when it already is being done, and a TV asleep only asked if it's awake, keeping its volume and mute |
| `test_hub.py` | 4 | the Hub restarting itself after a screen freeze, and only at a quiet moment |
| `test_parakeet.py` | 10 | a "Spotify." heard in an empty room coming out as nothing, mumbling as what it was, and really saying a house word still working |
| `test_sound.py` | 10 | the sound check on a made-up room: every speaker back at its own level and time, the TV's clock running fast, a speaker that's off, a microphone whose gain moved, which way the advice turns things, and the bass prediction against a box with an answer on paper, the sub and the seat swapping places, and the best spot being somewhere a sub can stand |
| `test_quiet.py` | 4 | the big wake word model resting in a silent room: nothing it would have heard going missing, and the order kept |
| `test_smoke.py` | 1 | everything loads |

343 in all, 78 seconds on the Hub, four at a time (`TEST_WORKERS`) and at the lowest priority, which
leaves the house on the same box first in line. Run it again with nothing changed and it's done in
0.2 s, because `tools/test.sh` keeps a fingerprint of every file that went into the last full pass
(`TEST_FRESH=1` runs it anyway). It used to take six and a half minutes, and nearly all of that was the
bench being rebuilt: every test makes a new Home Assistant, and each one read every package again,
compiled the same few hundred templates again and held on to the last one's memory after it was done.
The PID test is the closest thing here to hardware in the
loop: it closes the loop around a simulated room (first order, two-minute time constant) and checks
it settles with no offset and doesn't wind up, so the block is known to work before anything real
depends on it.

## Running it before every deploy

`tools/ha-apps.sh` runs the whole bench before anything gets copied to Home Assistant, and stops
if anything fails (`SKIP_TESTS=1` gets past it, for when the bench itself is the problem).
`tools/test.sh` runs it on its own and passes arguments through, under a memory cap, because
[one run without it took the house down](lessons.md#the-box):

```bash
tools/test.sh -k wake -x
```

Writing the first batch found four real problems before anything shipped, including the alarm's own
sunrise blocking itself in the arbiter and the clock-started hole in the by-hand detector. The check
I cared about most: put the original alarm bug back, and the morning test fails straight away.

The bench doesn't run on Windows or macOS, because Home Assistant itself doesn't, which is why it
lives on the Hub. If you'd rather not give it the 900 MB, skip `host/90-test-env.sh` and deploy with
`SKIP_TESTS=1`; the house runs the same either way, you just lose the net under changes to the
packages.

## What I'd like to build next

- Replaying real days: Home Assistant's recorder has every state change, so a day could be fed back
  through the bench and the new logic's decisions compared with what actually happened
- The voice path in the same harness. Today it's tested by replaying saved turns through the models
  ([voice.md](voice.md)), which covers the math but not the satellite's protocol, and both voice bugs
  so far were protocol bugs

## References

- [Ur et al., practical trigger-action programming in the smart home (CHI 2014)](https://www.springerprofessional.de/doi/10.1145/2556288.2557420): rules are easy to write and easy to get wrong
- [Brackenbury et al., how users interpret bugs in trigger-action programming (CHI 2019)](https://par.nsf.gov/biblio/10106413): ten classes of rule bugs, timing among the worst
- [pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component): Home Assistant's own test harness, packaged

Next: [what broke along the way](lessons.md), the long list.
