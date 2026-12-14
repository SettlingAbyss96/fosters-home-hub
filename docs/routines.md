# Routines, modes and looks

*Level 2 to 3. What the house does by itself, built so a new light or routine is one row, not a
hunt through forty automations. The control structure under it is in [control.md](control.md).*

The way a house like this usually goes wrong is a pile of automations that each switch specific
lights: "at sunset, turn on the lamp and the strip", "at 10, dim the bedroom", and so on, forty of
them. It works until a lamp gets a dimmer or a new light goes in, and then you're hunting through
all of them for every place it should have been mentioned. This part of the house is the one that's
supposed to grow, so it's built to grow instead.

From the controls side it's a plain state machine with the outputs split off. The house is always
in one mode, things that happen move it between modes, and each mode maps to a look. Nothing
skips a layer.

## The four layers

The bottom layer is the lights themselves, each with a room, a layer and maybe a job. Ambient, task
or accent are the lighting designer's three ([lighting.md](lighting.md)), and the jobs (sunrise,
bedside, no-dim, stand-in, keep) are the handful of things a particular light does on top
([devices.md](devices.md#lights)). All of them are labels set from `house.toml`, so a new light is
one table there and nothing else.

Looks (`ha/config/packages/lights.yaml`) say how bright each layer should be. Written as a function,
a look is a table $`L(\text{mode}, \text{layer})`$, and a light $`e`$ gets

```math
\ell(e) = \begin{cases} L(\text{mode}, \text{layer}(e)) & e \text{ dims} \\ \text{on if } L > 0 \text{, else off} & e \text{ doesn't} \end{cases}
```

unless the entry says "only if it's already on", which is how Evening dims a task light without
turning one on. Per-light and per-job entries beat the layer, and colour and colour temperature
ride along. "Curve" in the table is the light curve's level and colour for right now:

| Mode | Ambient | Task | Accent | Colour |
|---|---|---|---|---|
| Morning | curve | the sunrise light at 60 if it's on | 100 | curve |
| Day | curve | the sunrise light off | as it is | curve |
| Evening | curve | 50 if it's on | 70 | curve |
| Movie | 0 | 0 | 25 | |
| Calm | curve | 20 if it's on | 50 | curve |
| Night | 0, the bedside lamp kept at 20 if it's on | 0 | 0 | |

A look never switches a task light on, only Bright does, because that's someone asking for
everything. The lamps are on whenever someone's home and awake and off for Night, Away and films,
which sounds obvious written down, and a Day look that switches them off at 8 in the morning gets
them switched straight back on by hand. Pausing a film brings the lamps in the TV's room up low and
warm, and play puts them out again. A kitchen ceiling on bulbs that can't dim is the usual case for
the no-dim job: it comes on when someone asks or flips the switch, and only ever at full.

A light that can't dim goes on for anything above 0. When it gets a dimmer it keeps its entity id
and its layer, and the same looks start dimming it. `script.lights_look` with `dry_run: true`
answers with the plan instead of doing it, which is how to check a look without switching the whole
house around. Every light in a look is its own call through the gate
([control.md](control.md#who-gets-the-light)), so one that doesn't answer doesn't hold up the rest.

The house mode (`house_mode.yaml`) is one select: Morning, Day, Evening, Movie, Calm, Night, Away.
Changing it applies the look with the same name, and the quiet ones (Calm, Movie, Night) turn
Jarvis's voice down and back up after. The clock moves it too: Evening when the sun is 3 degrees
up, Calm the hour before tonight's planned bedtime, Morning when the Hub sees someone up within 45
minutes of the planned wake time, Day at sunrise. When it's the clock moving between Morning, Day,
Evening and Calm, the lights blend into the new look a small step a minute instead of switching
([lighting.md](lighting.md#blending-not-switching)); when it's you, they go straight there.

Routines (`routines.yaml`, `presence.yaml`) are the named things: leaving, arriving, movie night,
calm, goodnight. Each sets the mode through `script.house_mode_set` and does its own extras (the
TV, the vacuum, muting Jarvis for a film). Voice, the dashboard and the cloud agent all call the
same scripts.

## Leaving and arriving

Leaving is the front door and the phone together. The door closes and nothing moves inside for 5
minutes, and the phone's off the home Wi-Fi and outside the home zone: whichever comes last, the
house goes Away that minute. Every light goes off, the alarm's held lights included, the TV all the
way off, and the vacuum gets a notification with buttons, unless it's mid-clean already, low, or
cleaned in the last 20 hours. Guest mode stops all of it.

Picking Away by hand, on the dashboard or in the app, runs the same routine. Without that, Away
picked on the way to the car leaves the wake-up's hold on the bedroom lights, and when the phone
leaves a few minutes later the house is already Away, so nothing asks about the vacuum. And a light
that doesn't answer the Away look, one whose Matter connection has dropped, gets a few more tries at
1, 5, 15 and 60 minutes, sent only if it still says it's on, and then it's left alone.

Most of what's left in the timing is the phone's own sensors taking their time. Two phone
automations take it down to about a minute, "when CarPlay connects" running "Car started" and "when
I leave my network" running "Phone left the home Wi-Fi". Either one means you're out of the door,
so the house only needs the door shut with nothing moving inside since.

Coming home needs more than one step, because a geofence is a "getting close" signal, not an
"I'm in" one: a phone can count as home at 20 km/h, 140 m out, minutes before anyone's at the door.
So crossing into the zone (or Proximity saying you're a couple of kilometres out and getting closer)
only does the prep: the vacuum heads back, a 15-minute window opens, and the welcome gets written.
The Wi-Fi joining means you're here, not that you're through the door, so the lights wait for the
door itself. It opening is the moment, and a doorbell seeing movement (or your face) gives it seven
seconds to open before going ahead anyway. The mode goes back to what the clock says and the lamps
come on (the welcome look). The Hub seeing you first does it straight away. A face can't take the
house out of Away by itself, because face matches are wrong now and then and a lookalike shouldn't
get the welcome lights.

If nothing happens at the door, nothing happens to the lights, because a door sensor that works and
never opened means you never came in. Going ahead once a wait ran out used to light an empty flat
for the best part of an hour whenever the GPS said home from just outside. The fallback's only job
now is a door sensor that isn't answering, or a house without one, and then a minute of the phone on
the home Wi-Fi is enough. With neither a door sensor nor the home Wi-Fi in `house.toml`, the GPS is
all there is and the window running out still counts. A door that opens after the waits have run
out still counts too, as long as the house is Away and the phone's home.

The welcome look borrows the mode's colour. Without that, a colour lamp comes back at whatever it
had last, which on a workday is the morning's 4000 K, and getting home before the clock says Evening
means a cold white lamp. Walking out to the car and back doesn't count as anything: leaving needs
the phone outside the zone and off the Wi-Fi as well as the door's check, and every arrival step
needs the house Away or the window open, which a trip to the car never is.

### Without the phone

With a front door sensor, the door decides with the phone (`packages/occupancy.yaml`): Away needs
the phone gone and the house empty by the door, so a guest still moving about keeps everything as
it is, and the phone gets a "Nobody's home" button in case they're just very still. Left without the
phone, the house going empty is enough. Coming in without it, the door and then something moving
inside wakes the house up: the lights for the time of day, no welcome home (it might not be you),
and "Someone came in" on the phone with That's a guest and Not me.

Coming home also puts the whole look for the time of day back, even if the house never went Away,
and lights switched by hand before leaving don't hold any more.

### What Jarvis says when you get in

A welcome home that reads out `sensor.needs_attention` is a list of chores at the door, four times
in an evening if you come and go four times, and none of it is ever urgent. Problems belong on the
dashboard and in "anything need my attention?", where you go looking for them.

So it's a short briefing, with maybe a line about what's going on at home (a
print finished, the vacuum ran, tomorrow's first meeting, the weather, which is tomorrow's from
3 PM) and then something from outside. Asking the cloud agent for "the day's top story and how the
markets did" works, and it's the same briefing every evening, because two web searches find the same
market and the same headlines every time.

One evening it might be Kalico's probe taking a second look at a bad first sample instead of failing
the whole probe, the next a fork of OrcaSlicer that prints pictures on the side walls by varying the
overhang, then what Almost Daily Grant's made of the bond market. Those come from the digest on the
Hub (`host/58-digest.sh`), which reads the sources in `hub/digest.toml`, about 70 of them in the
example, from market letters to the commits and releases of the repos you follow, their forks that
are picking up stars, new projects under GitHub topics, the week's top posts on a few subreddits,
and robotics and AI. On the way in Home Assistant asks it for a kit, which is one of 11 ways of
telling it (never one of the last two), a tone, and one to four things off different shelves than
last time, and the AI task in `voice.writer` writes that up in about 3 seconds where the web
searches took about 20.

Nothing it's said comes back a second time. Once you've heard it the kit goes back to the digest
and everything in it is retired for good. A repo works like a cursor, so hearing about Kalico
retires every commit up to the newest one and the next Kalico is only what landed since, and the
same story from somewhere else goes with it, since a fork, the Reddit post about it and a write-up a
week later share the GitHub repo or most of the headline. Words that went stale before you came in
leave their kit for next time. Anyone can write anything in a README, so the writer is an AI task
rather than Jarvis, which never gets the house's tools and, with its web search off, has the kit and
nothing else. Without the digest (no `hub.address`, no `voice.writer`, or nothing new left) it's the
old way, the cloud agent looking up `news.on_arrival` and `news.interests`.

It's written on the way in, since crossing into the zone comes 6 to 10 minutes before the door and
the Hub tends to see you 8 to 30 seconds after it opens. If the Wi-Fi is the first sign instead, the
greeting waits up to 25 seconds for the words and then says a plain welcome home rather than
nothing. Back within three hours of the last full one it's "Welcome back" and that's it, and after
10 PM it's one thing in two or three sentences. It never mentions how long you've been out. Without
a cloud agent or a writer, it's just "Welcome home".

Bad news stays in. Stocks sliding on interest rate worries is worth hearing at the door, and why,
because it's the kind of thing you'd position yourself around. What stays out is the house's upkeep,
a printer's maintenance and the vacuum's chores, which you already know about and have in hand, and
they're on the dashboard and in "anything need my attention?" when you want them. One teaches you
something and the other's a to-do list, and a prompt that lumps them together as "nothing negative"
ends up leading every down day with whatever went well and never saying why it fell.

Once it's said, Jarvis asks how it went if the trip had somewhere worth asking about in it, work
once a day, a cafe or a restaurant you hadn't been to before, a familiar one after a couple of
weeks, and listens for the answer, which goes in the journal. How it knows where you were, and what
it leaves alone, is in [journal.md](journal.md).

### When something gets said again

Nothing gets said twice unless it has moved, and how far it has to move depends on how much it
normally moves. It's event-triggered sampling, the send-on-delta idea from networked control: a
sensor only transmits when its reading leaves a deadband around the last value it sent, so a steady
signal costs nothing and a step gets through straight away. Here the transmission is Jarvis saying
it, and every series and every story keeps what it was when you last heard it.

For a market series, a day's change $`x`$ is measured against that series' own normal day $`\sigma`$,
the median absolute deviation of its last 60 daily changes scaled by 1.4826 so it matches a standard
deviation. The median keeps one crash in the window from making every later day look quiet. Three
numbers come out of it:

```math
z_1 = \frac{x_{\mathrm{today}}}{\sigma}, \qquad z_5 = \frac{\sum x}{\sigma\sqrt{n_5}}, \qquad z_t = \frac{\Delta}{\sigma\sqrt{n}}
```

The first is today against a normal day. The second is the drift over the last five sessions that no
single day shows, counting only the $`n_5`$ sessions since you last heard about it, so a drop that
was already said doesn't keep coming back inside the sum. The third is $`\Delta`$, how far it has
gone since you last heard about it, over the $`n`$ sessions since. Daily moves add up like a random
walk, which is where the square roots come from. The salience is

```math
s = w \cdot \max\left(|z_1|,\ 0.8\,|z_5|,\ 0.9\,|z_t|\right)
```

with $`w`$ the series' weight in `hub/digest.toml`, 1.0 for the S&P 500 and the 10-year yield in
the example, down to 0.3 for Bitcoin. Under 1.5 it isn't said. From 2.5 it leads, with the why from
the FT's and CNBC's market headlines and the day's letters, or a plain "the reason isn't clear yet"
when none of them explains it. With the S&P's normal day around 0.7%, it takes about a 1% day to get
a mention and a 1.7% day to lead, and three 0.8% drops in a row come back as one drift even though
none of them crossed on its own. Once it's been said, that day and that level are the new reference,
so the morning after a big evening doesn't repeat it unless it kept going.

Stories work the same way with other measures. A fork you heard about at 500 stars comes back when
it has at least doubled and gained 150, two days on at the earliest, and its stars then become the
reference. A story comes back as a follow-up when at least two more sources pick it up after you
heard it, the "it became a bigger deal overnight" case. Coverage that already existed when it was
said went with it, so only what arrived after counts.

Sleep gets the same deadband at the house's end. With an Oura ring, last night is always in the
morning briefing, good or bad, compared with your 30-day average only when it's 5 points or half an
hour off, and the week with the month only when they've drifted 4 points apart. An ordinary night
is just its numbers.

Where it stops holding: the markets get one value a day, so a crash that recovers by the close
never shows up, and the follow-ups only see what the sources in the digest see. A story one source
runs and nobody else picks up never comes back, however big it is.

Everything else in the digest gets a care score, the log-odds that you'd want to hear it: the
weights, what it has learned from "more like that" and "less like that", how close it comes to your
own machines and car, how fast it's spreading, how severe it is, how old, and how much of the same
you've heard lately. A new safety recall on your car skips all of it and comes first, once. The
theory and the math behind all of this are in [caring.md](caring.md).

### The doors inside

Bedroom and bathroom door sensors are mostly for knowing what can't be true. The vacuum can't
clean a room behind a shut door, so everything that starts it by itself cleans only the rooms it can
reach (`packages/vacuum.yaml`) and the leaving note says which one it skipped. The bathroom with its
door shut and the light on has someone in it (`binary_sensor.bathroom_occupied`): the fell-asleep
check never switches it off, and the wake-up's "still up?" watch counts it as up. Nothing turns the
bathroom light off because the door opened; a fan on the same switch wants to keep going. The
bedroom door is a hint, not proof: shut late, falling asleep gets a little likelier in the filter;
opened in the morning, it's someone walking out, which the alarm takes as up, with the 45-minute
watch behind it in case they went straight back. Every door moving counts as someone inside.

### The vacuum

All of November the robot's own "last clean" said 31 October. Mine hands over its last twenty
runs oldest first and the library under Home Assistant 2026.11 reads the first one as the newest, so
the leaving routine, which skips a clean when there's been one in the last 20 hours, sent it out
every time I left, and the welcome home line about it cleaning never came. The house keeps its own
record now, `sensor.vacuum_last_run`, built from what the robot reports while it runs: when it
stopped, the rooms it went through, the minutes, the square metres and how many times it went back
to wash the mop. Leaving and the briefing go by whichever of that and the robot's own is later, so
the upstream fix landing won't change anything.

The tanks were the other thing nobody was watching. When the clean water runs out the robot doesn't
stop, it carries on vacuum-only, and twelve runs between 31 October and 17 November didn't mop with
nothing louder than a line on the screen to say so. A mop wash is what drains the clean tank and
fills the dirty one, so the house counts washes, and when the dock says empty or full the count so
far is the tank's size, averaged with what it learned the time before. Here that's 10 washes for the
clean tank, five whole mopping runs, and about 12 for the dirty one. Refilling or emptying starts the
count again, the attention line warns a run before the clean water's out, and anything that starts a
clean says when it can't mop. Topping a tank up early is invisible to the dock, so that's a tap on
the page. The mop pads are counted in washes and days against Roborock's 1 to 3 months, the dust bag
in empties, and the robot's own part counters get their reset buttons next to them.

Starting one by hand is three choices and a button, what, where and how
(`input_select.vacuum_plan_what`, `input_text.vacuum_plan_rooms`, `input_select.vacuum_plan_how`,
then `script.vacuum_go`), and the button says in words what's about to happen. Mine are on a
Roborock page of my own, and the engine's dashboard only has the vacuum card for now. Every clean
the house starts sets the suction, the water and the mop route for that run, so a quick vacuum-only
pass on Tuesday doesn't leave Wednesday's leaving clean dry. Where it stops holding is the progress.
"About 20 minutes left" is the robot's cleaning minutes against the middle of the last few whole
runs, which is fair for a whole clean and means nothing for two rooms, so a few rooms only get
minutes and area.

### The car

A public charger bills by the minute once the car stops charging and is still plugged in, and the
stop tends to come at three in the morning when nobody's watching for it. `packages/car.yaml` is for
that one job. A charge ending with the plug still in sends the phone a time-sensitive message with
"Unplugged" and "15 more minutes" on it, and the Hub says it too if I'm home and up, again every 10
minutes until it's unplugged or three hours have gone. Being plugged in with no session started
costs nothing, so the plug on its own never starts any of it. The car's own estimate of when it'll
be done starts the same reminders, because Audi's data comes every 15 minutes at best and the stop
could already be 14 minutes old by the time it shows. The bedtime nudge mentions a charge that won't
finish until after bed, and Morning mentions one that finished overnight and is still plugged in.

The charger at home works differently. A session gets 4 hours from the moment it starts charging,
and the charger ends it there itself, done or not. Sitting there plugged in before a charge starts
is free, and sitting there after it's ended isn't: 20 minutes of grace and then $20 an hour, which is
predatory, but it's their charger and their rules. The goal is that it never happens by accident,
not even once. So `input_number.car_home_charger_hours` holds the limit, and a charge starting while
I'm home turns into a deadline, `sensor.car_unplug_by`, the hours from the start or the end of the
charge, whichever comes first (the car's own estimate of the end while it's charging). The start is
the awkward part. Audi's data only shows a charge going since the last report, so the house counts
from the earliest it could have started, the report before, and when that's more than 10 minutes
before the report that showed it charging, the phone asks "Just now?", and a tap moves the count. At
the plug the house only says the hours start with the charge. At the start it says when it has to
come off, and whether that's after bedtime. The bedtime nudge says it again and so does
going to Night, straight to the Hub that time since Night is when the house goes quiet, and it's
also the moment I'm most likely to walk past it, and both say what time I'll be woken if it's still
in. 15 minutes before the session ends it's the ordinary unplug reminders, unless it's Night. 5
minutes before the grace runs out and the fees start, it's an alarm, built the way
the wake-up is, because the wake-up is the one thing in the house I know gets me out of bed. Jarvis
at full volume on the Hub and out of the computer whatever the mode, and critical alerts on the
phone, every 3 minutes, until the car says the plug is out. If the house
thinks I'm asleep, Night or not, it's the whole wake-up from the first round, the bedroom lights
full and every 3 minutes. And as soon as there's a sign I'm on it, it shuts up. The phone coming off
its charger buys 6 minutes, out the door or off the Wi-Fi or into the car buys 15, and "On my way"
buys 10. Getting in the car asks the car for fresh data, so does the end of the quiet, and the alarm
only comes back if the car still says plugged in after that. From then on only "On my way" quiets
it, so walking out and back in with the cable only unlocked doesn't count. The lights go up at the alarm's
priority with no hold, so I can still switch them off and the next round puts them back, which is
annoying on purpose. A restart picks the alarm back up, and a backstop with none of the alarm's code
goes off 3 minutes before the fees and again as they start if the car's still in, the same idea as
the wake-up's. It used to go 30 minutes before the deadline, 50 before the fees, and after a night
of being woken at 1 and again at 3 for a charge that had plenty of grace left, I moved it right up
against the fees. 5 minutes is enough to get to the garage if I go straight there, and being woken
early every time costs more sleep than the odd sprint does. The "Unplugged" button doesn't end them anymore, here or at a
public charger, because unlocking the cable at the charger leaves it in the car with the meter still
running. A tap asks the car for fresh data, and only the car saying the plug is out stops it.

It sat there with nothing to read for six weeks. Audi Connect signed in on my US account and then
answered 3003 to everything about the car, until 3 December, when the myAudi account got set up
properly and the data started coming. I think being the car's key user is what did it, but I
didn't test which step mattered. The first real night at the charger showed two things the tests
hadn't. I'd fallen asleep with the lamp on and the house never went to Night, so the alarm ran its
awake version, no lights and a polite first notification, and it took four rounds and 17 minutes to
get me up. Then it rang the whole walk down and at me sitting in the car with the cable already out,
because Audi's data runs up to 15 minutes behind and the car only said unplugged 6 minutes after it
was. No fees, I was out 4 minutes before the deadline, but that's closer than it needed to be and
genuinely annoying on the way. Both are fixed above. The second one found a third. Plugged in at 9:37
one night, out just after midnight, and back on at 3 the next afternoon, which is inside the 24
hours the deadline trusted an old plug-in time for. The car's report of the new plug-in arrived
right along with the plug, but the plug-in automation waits a minute for the phone to get home
before it writes the time down, and for that minute the deadline was the old one, 1:37 that
morning. The backstop saw a deadline in the past with the car on the charger
and did exactly what it's built for, critical alert and the Hub at full volume, the second I got
home. Unplugging clears the plug-in time now, so a new plug-in starts from nothing.

And the night after that showed I'd had the charger's rule wrong from the start. I'd built it as 4
hours from the plug, and it's 4 hours from the charge starting. Plugged in at 9:20, charging from
about 11:30, and the alarm going off at 12:51 for a 1:20 deadline that didn't exist, lights and all,
while I switched the bedroom lights off twice and it kept putting them back. The house was doing
exactly what I'd told it to, which is the annoying kind of bug. A charge that drops out and comes
back keeps its start, and so does one that pauses and goes on, since only the car saying unplugged
clears it. Everything else the car feeds, the drives,
the charges, a car left unlocked at bedtime and whether tomorrow's covered, is in
[car.md](car.md).

## Mornings and bedtime

Both go off what actually happened, not a clock, because the clock is the part that's wrong
half the time.

The briefing waits for someone to be up, and up is the house's own call: the first time the Hub sees
someone once the house has left Night (the wake-up does that at the wake time, and on a day off the
Hub seeing someone does it from 45 minutes before the plan's wake), or after four hours of nobody in
front of it, between 4 and 1, once a day. Going by the first movement after 4 AM, a few minutes up
at 4:00 got the whole briefing in an empty room and nothing when it was time to get up. It's the welcome
home's morning twin. The day ahead (the weather, the first meeting, and with an Oura ring last
night's sleep good or bad, once the ring's night has ended this morning), then
what came through overnight, then something nobody's said yet from the digest, from the same pool
as the welcome, so the morning never repeats the evening before. Overnight is
`packages/house_log.yaml`, which keeps every notification the house sends your phone, a repeat
within the hour as one line with a count, plus the doorbell, the front door while you're asleep, a
print finishing or stopping and the vacuum, and the briefing takes everything after the house last
went to Night. The house's own machinery only gets a line when it's broken, a restart that left
something offline ten minutes on or a backup that failed, since a restart everything came back from
is nothing to know ([caring.md](caring.md#owning-it-isnt-caring-about-it)). Without the digest or a writer, the material
is the cloud agent looking up `news.on_arrival` as before.

Words written ahead go stale in three ways, and any one of them gets them written again while the
briefing waits up to 25 seconds: they're more than 90 minutes old, something landed in the log after
them, or Oura has synced a sleep they don't have. A laptop waking itself at 5 AM is enough to make
the asleep filter let go for an hour, and without the check that means hearing words written two
and a half hours before you got up. The AI task writes them in about three seconds, so writing them
again costs almost nothing. "Good morning", "brief me" or "what's my morning brief" by voice gets
the same words, written on the spot if they're stale, and asking again after it's been said repeats
the whole thing rather than the house's short version. The log only knows what the house did and
sent, so a notification from any other app on the phone never makes it in.

Bedtime is worked backwards from the one thing that doesn't move. On workdays that's being
settled at work: the alarm wanders from week to week, the start time doesn't. With $`t_a`$ the time
you want to be at work, $`e`$ how early you like to arrive, $`c`$ the commute, $`p`$ the morning
before leaving, $`g`$ the sleep goal and $`f`$ how long falling asleep takes,

```math
t_{\text{wake}} = \min(t_a,\ t_{\text{first meeting}}) - e - c - p
\qquad
t_{\text{bed}} = t_{\text{wake}} - g - f
```

The starting values are a 9:00 start, 10 minutes early, a 30-minute commute, 45 minutes of morning
and 8 hours of sleep, with $`f`$ from the Oura ring or 15 minutes without one, so a workday comes out
at 7:35 up and 11:20 to bed until you set yours on the Routines page. "I'm off tomorrow" makes it a
weekend. Weekends use the usual wake time, learned from the ring when there is one (the Oura history
import has durations but not times, so it learns from scratch, starting from 9:00, and takes over
after three real weekend mornings). Half an hour before bedtime Jarvis says it, on the Hub if
you're around it and on the phone if not, and again at bedtime. "Keep me awake" ends that for the
night, "remind me in an hour" pushes it back.

## Falling asleep with the lights on

A sleep tracker would be the obvious judge of "asleep", but none of them are live: a ring syncs
when its app wakes up, and its newest heart rate is usually hours old. It confirms a night
afterwards. So the house goes by what it can see: past tonight's planned bedtime (or after 11),
lights or the TV on, the asleep estimate saying so for ten minutes, and twenty minutes of nothing
at all. No movement at the Hub, no light switched by a person (automations switching lights don't
count, they carry their own context), the computer untouched, the phone still on the charger.
Reading in bed looks exactly like that, so it's two steps: first the lights dim and the TV goes to
ambient, and anything at all in the next ten minutes stops it. Still nothing, and it's goodnight,
quietly, reading lamp included. Then it makes sure the alarm's on for a workday morning (turning it
on for just that morning if the setting was Off) and leaves a quiet note on the phone saying when
the lights went off and when the alarm is.

## Waking up

This was built for a deep sleeper, so it was never going to be a light that gently coaxes anyone
awake. The phone alarm stays. What `wake.yaml` does is everything around it, and it's built on what
the sleep research actually backs up rather than what alarm apps advertise:

- Dawn simulation helps, a bit. Light rising over the last half hour makes waking less groggy and
  the first stretch of the morning sharper (Gimenez et al. 2010, Thompson et al. 2014). It rarely
  wakes a heavy sleeper by itself, so it's the warm-up, not the alarm
- Sleep inertia is the real enemy. The fog lasts 15 to 30 minutes, longer after short sleep or
  waking out of deep sleep (Hilditch and McHill's 2019 review is the readable one). That's exactly
  when people go back to bed, so that's the window it watches
- Bright light and moving are what clear it. Not lying there scrolling
- Sound matters. Melodic alarms beat harsh beeps for grogginess (McFarlane et al. 2020), and a voice
  saying your name gets through better than a tone

So 30 minutes out the sunrise lights start to rise, one step a minute, on a squared curve from the
bulbs' first glow to full:

```math
\ell_k = 28 + 72 \left(\frac{k}{30}\right)^{2}, \qquad k = 0 \ldots 30
```

28% because plenty of dimmable bulbs don't glow at all below about that, and a sunrise from 2% spends
half its time in the dark. Squared because brightness isn't perceived linearly. Perceived lightness
goes roughly as the cube root of the light (CIE $`L^* = 116\,Y^{1/3} - 16`$), so a straight ramp in
level looks like it jumps at the start and crawls at the end, and squaring it evens that out:

![Level and perceived lightness over the last 30 minutes before the wake time. A straight ramp from 28% looks like it jumps early. The squared ramp starts slow and looks much more even](figures/routines-sunrise.svg)

*Dashed is what the bulb is told, solid is roughly what it looks like.*

A colour lamp with the dawn job changes the first part. For the first 40% (12 minutes of 30) it's
that lamp on its own, deep red at 2% and warming to amber as it comes up, which is about as close to
an actual dawn as a bulb gets. Then the sunrise lights start their climb under it, squeezed into
the last 18 minutes, because they're the ones with the lumens, and the lamp drifts to a warm white
and full by the wake time. A colour lamp also goes far dimmer than a white bulb on a dimmer, so the
2% red really is barely there, which is the point. The lamp's colour goes by the clock, not by step,
so a restart halfway through picks it up where it should be instead of starting the red over.

Starting the red over is exactly what it did on the mornings I slept through every step of the alarm,
though. The backstop starts the alarm again with a one minute sunrise, and a minute into nothing is
the first colour of the dawn, so the lamp dropped from full white to a deep red at 2%. Then the alarm
turned the brightness up without saying what colour, and its hold kept the lamp at full red for more
than an hour. Now a sunrise under five minutes skips the colours, the alarm's full always says white,
and calling the wake-up off in the middle of the dawn takes the lamp off its red too.

At the wake time the house goes to Morning, the sunrise lights and the bedside lamp go full, and
Jarvis says good morning. Then it wants proof. The Hub seeing someone counts, so does "I'm up" or
"good morning", typing at the computer, or the bedroom door opening. Not the Hub seeing itself,
though. Three alarm mornings in two weeks its motion sensor went off a few seconds after it had
spoken, one lone blip in the dark with nobody in front of it, then nothing for 12 minutes or more. I
don't know what it's reacting to (its own screen waking up is my guess), but it ended the alarm at
the 10-minute round and played the whole briefing to an empty cafe. So movement that starts while the
Hub's talking or in the 30 seconds after doesn't count as anyone, for the alarm, the briefing, Morning
or someone being home. If it really is me, I set it off again a minute later. Until there's proof it
escalates. With $`w`$ the wake time:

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

The watch after you're up runs until the morning's over, an hour after the wake time. "Quiet" means
no motion, no lights switched, the phone still on the charger and the bathroom not occupied (a
shower is allowed). It used to be the Hub alone at its everyday volume, for 45 minutes, and on 30
November that's exactly how I ended up back asleep. The computer counted as touched 19 seconds
after the alarm spoke out of it, which ended the alarm, I was on the phone for a few minutes around
twenty to six, and the four nudges after that came from the cafe at conversation volume plus the
phone, which doesn't wake me. The computer is the one speaker in the bedroom, so the nudges say it
there too now. I still don't know if that first touch was my hand or Windows reacting to the house's
own commands, so the house's own voice on the computer, and the 75 seconds after it, no longer
counts as anyone up either. Workdays get all of
it, days off get nothing unless you change the setting on the Alarms page. "Don't wake me
tomorrow" skips one morning. Switching the sunrise light off mid-sunrise stops the fade but not the
wake time, because a half-asleep person will absolutely try that.

The wake time being a sum is great right up until it isn't. The gym on a Wednesday, a flight, a
dentist at 8 all want a time you just pick, so `alarms.yaml` puts two things on top of the plan.
Each day of the week is Planned (the sum), Set time (the same time every week) or No alarm, and any
one morning can have a time of its own, just this once, which beats the week. The plan does the
choosing, so the wake-up, the backstop and the "you dozed off" check all get the same answer instead
of three slightly different ones. A time you set on purpose is the full alarm even on a day that's
normally off, since setting 7:00 on a Saturday and then sleeping through it because Saturdays are
Off would be a pretty stupid way for this to fail. The Alarms page is the next wake-up big, 15
minutes either way and skip under it, the week as one strip, and everything else a tap away,
including a preview that runs the whole sunrise in five minutes and then puts the bedroom back,
holds and all. Jarvis can set one too ("wake me at 6:30").

The plan used to be worked out inside the template sensor itself, and those run one at a time.
Change two things close together (or anything in the minute after a restart, while it waited for
the calendar) and the second got turned away, and the sensor went unavailable. Now an automation
works it out, queued, and hands it to the sensor.

Then the backstop, because one chain of logic is one chain that can break, and an alarm that errors
every minute from its first tick looks, from bed, exactly like no alarm. It shares nothing with the
wake-up but the plan: three minutes past the wake time, if the wake-up isn't running and nothing
independent says you're up (the Hub, the computer, an "I'm up"), it goes straight to a critical
alert, Jarvis at full volume and the bedroom lights. And any error from a wake-up automation between
3 and 10 in the morning is a critical alert by itself, because if the alarm's broken, the message
about it has to be the alarm.

## Switching things off

Everything the house does by itself has its own switch, on the Routines page under "Runs by itself"
(`packages/controls.yaml`). The one that started it was a kitchen full of moving boxes and a robot
vacuum that would cheerfully drive into all of them the minute I left. "Vacuum on its own" off means
no vacuuming when you leave, and if it starts anyway (its own app's schedule, someone poking the
button) it gets sent back to the dock and the phone offers "let it clean". Starting it from the
dashboard or by voice still works, that's you asking, and so does starting it in the vacuum's own
app within three minutes of walking out of the front door. "Jarvis, don't vacuum until I say so"
does the same as the switch.

The others are the clock moving the modes, the welcome lights, bedtime nudges, the fell-asleep
check, the briefing, the doorbell, someone's-in alerts, laundry, printers, the desk and Jarvis
asking how it went. Each switch
is one condition at the top of its automations, nothing cleverer. Anything that's off shows in the
attention line on the Home screen for as long as it's off, because the failure I actually expect
from this is turning something off in March and wondering in May why it stopped.

The wake-up deliberately isn't one of them. It already has its settings, and a second way to
quietly turn off the alarm is the last thing it needs. Instead `sensor.next_wake_up` says in words
what tomorrow will do ("7:35 tomorrow, sunrise and alarm"), and "Problem: ..." if something it
depends on is missing or switched off, which also lands in the attention line. Errors from any
automation or script come to the phone, once per thing per six hours.

## Keeping going when something doesn't answer

A lamp off its Wi-Fi, a Matter command timing out, the Hub's speaker busy, a push notification that
didn't go out: any one of those would stop a whole routine at that line. Here every action that
talks to a device carries on past a failure, so the wake-up with a dead sunrise light still turns on
the bedside lamp, still talks, still escalates. The morning doesn't hang on the bedtime plan
either: if that's broken or never rolled over, a workday still has a wake time, the arrival time
worked back the same way the plan does it. A missing value in a template gets a fallback instead of
an error.

The idea is plain redundancy, the boring kind from work: alerts about failures are nice, but a deep
sleeper doesn't wake up for a notification, so the thing has to keep working with a part missing.
For the alarm that means several independent ways of being loud (the Hub, the bedroom lights, the
phone, and the computer when it's awake), and a backstop that doesn't share code with the main path.
The odds of all of them breaking on the same morning are low.

## Adding things

- A light: a `[[light]]` table in `house.toml`, with its layer and any jobs. The flowchart for which
  layer, and whether it needs to dim, is in [lighting.md](lighting.md#adding-a-light)
- A look: an entry in `looks` in `lights.yaml`. If it's a mode, add the mode to the select too
- A routine: a script that calls `script.house_mode_set` and then does its own thing, plus a
  sentence in `custom_sentences/en/routines.yaml`. One intent per routine and no slots, because the
  cloud agent can call intents as tools but can't fill a slot
- Anything that runs by itself: if it's a new kind of thing, an `auto_` switch in `controls.yaml`
  (plus its starting value in `tools/setup_ha.py`), and the switch as the first condition

## What I'd like to build next

- A speaker in the bedroom, when the Hub isn't in there: the phone is often the only thing in the
  room that can make noise, which is the biggest hole in the wake-up
- Blinds opening at the wake time, since real daylight beats any bulb ([blinds.md](blinds.md))
- A thermostat warming the place up before the alarm instead of after ([climate.md](climate.md))
- The bedroom radar node ([esp32.md](esp32.md)), so "still in bed" is a fact instead of a guess from
  wherever the Hub is
- Music in the morning, once there's something to play it on
- A commute check before the morning's last call to leave. The journal's Work zone could tell the
  morning something too, once arriving at work means more than a question in the evening
