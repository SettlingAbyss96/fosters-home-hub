# Routines, modes and looks

*Level 2 to 3. What the house does by itself, built so a new light or routine is one row, not a hunt
through forty automations. The control structure under it is in [control.md](control.md).*

From the controls side it's a plain state machine with the outputs split off. The house is always in
one mode, things that happen move it between modes, and each mode maps to a look.

## The four layers

The bottom layer is the lights themselves, each with a room, a layer (ambient, task or accent, see
[lighting.md](lighting.md)) and maybe a job like sunrise, bedside or no-dim
([devices.md](devices.md)). All of them are labels set from `house.toml`, so a new light is one
table there and nothing else.

Looks (`ha/config/packages/lights.yaml`) say how bright each layer should be. "Curve" is the light
curve's level and colour for right now:

| Mode | Ambient | Task | Accent | Colour |
|---|---|---|---|---|
| Morning | curve | the sunrise light at 60 if it's on | 100 | curve |
| Day | curve | the sunrise light off | as it is | curve |
| Evening | curve | 50 if it's on | 70 | curve |
| Movie | 0 | 0 | 25 | |
| Calm | curve | 20 if it's on | 50 | curve |
| Night | 0, the bedside lamp kept at 20 if it's on | 0 | 0 | |

Per-light and per-job entries beat the layer. A look never switches a task light on, only Bright
does, because that's someone asking for everything. A light that can't dim goes on for anything
above 0, and when it gets a dimmer the same looks start dimming it. `script.lights_look` with
`dry_run: true` answers with the plan instead of doing it, which is how to check a look without
switching the whole house around.

The house mode (`house_mode.yaml`) is one select: Morning, Day, Evening, Movie, Calm, Night, Away.
Changing it applies the look with the same name, and the quiet ones (Calm, Movie, Night) turn
Jarvis's voice down and back up after. The clock moves it too: Evening when the sun is 3 degrees up,
Calm the hour before tonight's planned bedtime, Morning when the Hub sees someone up within 45
minutes of the planned wake time, Day at sunrise. When it's the clock, the lights blend into the new
look a small step a minute ([lighting.md](lighting.md#blending-not-switching)), and when it's you
they go straight there.

Routines (`routines.yaml`, `presence.yaml`) are the named things: leaving, arriving, movie night,
calm, goodnight. Each sets the mode through `script.house_mode_set` and does its own extras. Voice,
the dashboard and the cloud agent all call the same scripts.

## Leaving and arriving

Leaving is the front door and the phone together. The door closes and nothing moves inside for 5
minutes, and the phone's off the home Wi-Fi and outside the home zone, and whichever comes last, the
house goes Away that minute. Every light goes off, the alarm's held lights included, the TV all the
way off, and the vacuum gets a notification with buttons, unless it's mid-clean already, low, or
cleaned in the last 20 hours. Guest mode stops all of it, and picking Away by hand runs the same
routine. A light that doesn't answer gets a few more tries at 1, 5, 15 and 60 minutes, sent only if
it still says it's on. Two phone automations make leaving a lot quicker, and they're in
[sensing.md](sensing.md).

Coming home needs more than one step, because a geofence is a "getting close" signal and a phone can
count as home minutes before anyone's at the door. So crossing into the zone only does the prep: the
vacuum heads back, a 15-minute window opens, and the welcome gets written. The Wi-Fi joining means
you're here, and the lights still wait for the door itself to open. The mode goes back to what the
clock says and the lamps come on. The Hub seeing you first does it straight away. A face at the
doorbell can't take the house out of Away by itself, because a lookalike shouldn't get the welcome
lights.

If nothing happens at the door, nothing happens to the lights, because a door sensor that works and
never opened means you never came in. Only with a door sensor that isn't answering, or no sensor at
all, is a minute of the phone on the home Wi-Fi enough.

The door also works without the phone (`packages/occupancy.yaml`). A guest still moving about keeps
the house from going Away, and left without the phone, the house going empty is enough. Coming in
without it gets the lights for the time of day, no welcome home (it might not be you), and "Someone
came in" on the phone with That's a guest and Not me.

### What Jarvis says when you get in

It's a short briefing, with maybe a line about what's going on at home (a print finished, tomorrow's
first meeting, the weather) and then something from outside. A welcome that reads out
`sensor.needs_attention` is a list of chores at the door, so problems stay on the dashboard and in
"anything need my attention?". Bad news stays in, with the reason, since that teaches you something
and a chore doesn't.

The news comes from the digest on the Hub (`host/58-digest.sh`), which reads the sources in
`hub/digest.toml`, about 70 of them in the example. Home Assistant asks it for a kit, which is one
of 11 ways of telling it, a tone, and one to four things off different shelves than last time, and
the AI task in `voice.writer` writes that up in about 3 seconds. Anyone can write anything in a
README, so the writer never gets the house's tools and has the kit and nothing else. Without the
digest (no `hub.address`, no `voice.writer`, or nothing new left) the cloud agent looks up
`news.on_arrival` and `news.interests` instead, and without either it's just "Welcome home".

If the words aren't ready the greeting waits up to 25 seconds, then says a plain welcome home. Back
within three hours of the last full one it's "Welcome back" and that's it, and after 10 PM it's one
thing in two or three sentences. Then Jarvis might ask how it went ([journal.md](journal.md)).

### When something gets said again

Nothing gets said twice unless it has moved, and how far it has to move depends on how much it
normally moves. What's been said is retired for good, and the same story from somewhere else goes
with it. A market series comes back when it leaves a deadband around its own normal day, a story
when at least two more sources pick it up. The math is in [caring.md](caring.md).

### The doors inside

Bedroom and bathroom door sensors are mostly for knowing what can't be true. The vacuum can't clean
a room behind a shut door, so everything that starts it by itself cleans only the rooms it can
reach. The bathroom with its door shut and the light on has someone in it
(`binary_sensor.bathroom_occupied`), so the fell-asleep check never switches it off and the wake-up
counts it as up.

### The vacuum

The house keeps its own record of runs, `sensor.vacuum_last_run` (`packages/vacuum.yaml`), because
mine hands over its last twenty oldest first and the library under Home Assistant 2026.11 reads the
first one as the newest. Leaving and the briefing go by whichever of that and the robot's own is
later.

When the clean water runs out the robot doesn't stop, it carries on vacuum-only. So the house counts
mop washes, learns from the dock how many a tank is good for (here 10 for the clean one and about 12
for the dirty one), and the attention line warns a run before it's out. Topping a tank up early is
invisible to the dock, so that's a tap on the page.

Starting one by hand is what, where and how (`input_select.vacuum_plan_what`,
`input_text.vacuum_plan_rooms`, `input_select.vacuum_plan_how`, then `script.vacuum_go`). Every
clean the house starts sets the suction, the water and the mop route for that run.

## Mornings and bedtime

The briefing waits for someone to be up, once a day: the first time the Hub sees someone once the
house has left Night, or after four hours of nobody in front of it, between 4 and 1. It's the day
ahead, then what came through overnight, then something nobody's said yet from the digest. Overnight
comes from `packages/house_log.yaml`, which keeps every notification the house sends your phone.
Words written ahead get written again if they're more than 90 minutes old, something landed in the
log after them, or Oura has synced a sleep they don't have.

Bedtime is worked backwards from the one thing that doesn't move, which on workdays is being settled
at work. With $`t_a`$ the time you want to be there, $`e`$ how early you like to arrive, $`c`$ the
commute, $`p`$ the morning before leaving, $`g`$ the sleep goal and $`f`$ how long falling asleep
takes,

```math
t_{\text{wake}} = \min(t_a,\ t_{\text{first meeting}}) - e - c - p
\qquad
t_{\text{bed}} = t_{\text{wake}} - g - f
```

The starting values are a 9:00 start, 10 minutes early, a 30-minute commute, 45 minutes of morning
and 8 hours of sleep, with $`f`$ from the Oura ring or 15 minutes without one, so a workday comes
out at 7:35 up and 11:20 to bed until you set yours on the Routines page. Weekends use the usual
wake time, learned from the ring when there is one, starting from 9:00. Half an hour before bedtime
Jarvis says it, and again at bedtime. "Keep me awake" ends that for the night, and "I'm off
tomorrow" makes it a weekend.

A day of the week can also have a set time or no alarm, and any one morning can have a time of its
own, which beats the week (`alarms.yaml`, the Alarms page, or "wake me at 6:30"). A time you set on
purpose is the full alarm even on a day that's normally off.

## Falling asleep with the lights on

A ring only confirms a night afterwards, so the house goes by what it can see: past tonight's
planned bedtime (or after 11), lights or the TV on, the asleep estimate saying so for ten minutes,
and twenty minutes of nothing at all. Reading in bed looks exactly like that, so it's two steps.
First the lights dim and the TV goes to ambient, and anything at all in the next ten minutes stops
it. Still nothing, and it's goodnight, quietly. Then it makes sure the alarm's on for a workday
morning.

## Waking up

This was built for a deep sleeper, so it was never going to be a light that gently coaxes anyone
awake. The phone alarm stays. What `wake.yaml` does is everything around it, and it's built on what
the sleep research backs up:

- Light rising over the last half hour makes waking less groggy (Gimenez et al. 2010, Thompson et
  al. 2014). It rarely wakes a heavy sleeper by itself, so it's the warm-up
- Sleep inertia is the real enemy. The fog lasts 15 to 30 minutes, longer after short sleep
  (Hilditch and McHill's 2019 review), and that's exactly when people go back to bed, so that's the
  window it watches
- Bright light and moving are what clear it, and a voice saying your name gets through better than a
  tone

So 30 minutes out the sunrise lights start to rise, one step a minute, on a squared curve from the
bulbs' first glow to full:

```math
\ell_k = 28 + 72 \left(\frac{k}{30}\right)^{2}, \qquad k = 0 \ldots 30
```

28% because plenty of dimmable bulbs don't glow at all below about that, and squared because a
straight ramp in level looks like it jumps at the start and crawls at the end:

![Level and perceived lightness over the last 30 minutes before the wake time. A straight ramp from 28% looks like it jumps early. The squared ramp starts slow and looks much more even](figures/routines-sunrise.svg)

*Dashed is what the bulb is told, solid is roughly what it looks like.*

A colour lamp with the dawn job takes the first 12 minutes on its own, deep red at 2% and warming to
amber, and then the sunrise lights make their climb in the last 18. At the wake time the house goes
to Morning, the bedroom goes full, and Jarvis says good morning. Then it wants proof, which is the
Hub seeing someone, "I'm up", typing at the computer, or the bedroom door opening. Anything the
house sets off itself doesn't count, so movement while the Hub's talking or in the 30 seconds after
is nobody, and so is the computer in the 75 seconds after Jarvis speaks through it. Until there's
proof it escalates. With $`w`$ the wake time:

| When | What |
|---|---|
| $`w - 30`$ min | the sunrise starts |
| $`w`$ | Morning, the bedroom full, "good morning" |
| $`w + 3`$ | the backstop checks the wake-up is actually running |
| $`w + 10`$ | Jarvis at full volume |
| $`w + 20`$ | a critical alert on the phone (rings through silent and Focus) |
| $`w + 30`$ | another, at full volume |
| up, then 12 quiet minutes | "still with me?" on the Hub and the computer, most of the way up, and the bedroom back to full |
| every 5 quiet minutes after | the same at full volume, and the phone screams |

The watch after you're up runs until an hour after the wake time. "Quiet" means no motion, no lights
switched, the phone still on the charger and the bathroom not occupied (a shower is allowed).
Workdays get all of it, days off get nothing unless you change the setting on the Alarms page.
"Don't wake me tomorrow" skips one morning. Switching the sunrise light off mid-sunrise stops the
fade but not the wake time, because a half-asleep person will absolutely try that.

## Keeping going when something doesn't answer

A deep sleeper doesn't wake up for a notification that something failed, so the thing has to keep
working with a part missing. It's plain redundancy, the boring kind from work:

- Every action that talks to a device carries on past a failure, so the wake-up with a dead sunrise
  light still turns on the bedside lamp, still talks, still escalates
- The alarm has several independent ways of being loud: the Hub, the bedroom lights, the phone, and
  the computer when it's awake
- The backstop shares nothing with the wake-up but the plan. Three minutes past the wake time, if
  the wake-up isn't running and nothing independent says you're up, it goes straight to a critical
  alert, Jarvis at full volume and the bedroom lights
- If the bedtime plan is broken or never rolled over, a workday still has a wake time, the arrival
  time worked back the same way. A missing value in a template gets a fallback instead of an error
- Any error from a wake-up automation between 3 and 10 in the morning is a critical alert by itself.
  Errors from any other automation or script come to the phone, once per thing per six hours

The charger alarm in [car.md](car.md) is built the same way, backstop included.

## Switching things off

Everything the house does by itself has its own switch, on the Routines page under "Runs by itself"
(`packages/controls.yaml`), and each one is a condition at the top of its automations, nothing
cleverer. "Vacuum on its own" off means no vacuuming when you leave, and if it starts anyway it gets
sent back to the dock and the phone offers "let it clean". Anything that's off shows in the
attention line on the Home screen for as long as it's off, because the failure I expect from this is
turning something off in March and wondering in May why it stopped.

The wake-up deliberately isn't one of them, since a second way to quietly turn off the alarm is the
last thing it needs. Instead `sensor.next_wake_up` says in words what tomorrow will do ("7:35
tomorrow, sunrise and alarm"), and "Problem: ..." if something it depends on is missing or switched
off, which also lands in the attention line.

## Adding things

- A light: a `[[light]]` table in `house.toml`, with its layer and any jobs. Which layer, and
  whether it needs to dim, is in [lighting.md](lighting.md)
- A look: an entry in `looks` in `lights.yaml`. If it's a mode, add the mode to the select too
- A routine: a script that calls `script.house_mode_set` and then does its own thing, plus a
  sentence in `custom_sentences/en/routines.yaml`. One intent per routine and no slots, because the
  cloud agent can call intents as tools but can't fill a slot
- Anything that runs by itself: if it's a new kind of thing, an `auto_` switch in `controls.yaml`
  (plus its starting value in `tools/setup_ha.py`), and the switch as the first condition

What I'd like to build next is a speaker in the bedroom, which is the biggest hole in the wake-up,
and blinds that open at the wake time, since real daylight beats any bulb ([ideas.md](ideas.md)).
