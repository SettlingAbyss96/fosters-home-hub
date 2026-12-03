# How did it go?

*Level 2 to 3. Jarvis asking about the day once you're home: how the house works out where you were
from the phone, what kind of place it was, what's worth a question, and what happens to the answer.
The code is `hub/hub_journal.py`, the questions are in `hub/journal.example.toml` (copy it to
`hub/journal.toml` to make them yours), and the Home Assistant side is `packages/journal.yaml`.*

The idea is a small journal that mostly writes itself, one question at a time. Back from work,
Jarvis asks how work went. Back from a cafe you hadn't been to before, it asks what the place was
like, and after a restaurant, how the food was. Whatever you say goes in the journal with the date
and the place, the last few show on the Routines page, and "what's in my journal today" reads them
back. It's quiet most of the time on purpose. For someone who works on site, a normal fortnight is a
question most weekdays, nearly all of them about work, with the odd new restaurant or shop in
between.

## Where you stayed

A phone's GPS is good to about 5 m outdoors, and on the move the companion app reports a new
position every few minutes, so `person.resident` is good enough to find the stays in. iOS only
reports when the phone has moved a few hundred metres or crossed a zone, though, which means a stay
is often a single position and then nothing until the next place. The journal takes that position as
the start of a stay and works out the end from the next one. If the next position is $`d`$ metres
away, the phone left about as long before it as the drive took:

```math
t_{\mathrm{end}} = \max\left(t_{\mathrm{last}},\ t_{\mathrm{next}} - \frac{d}{v}\right), \qquad v = 10\ \mathrm{m/s}
```

Positions within 120 m of each other are one place, anything under 8 minutes is a stop and not a
stay, and anything within 350 m of home is home, because the GPS wanders around a building. A zone
in Home Assistant is a place of its own, and work is one: make a zone called Work (Settings, then
Areas, labels and zones) big enough for the whole site, since a campus or a big office can spread
over most of a kilometre and no single point on a map covers it. 600 m is a reasonable start for one
that size.

## What kind of place it was

The first thing to know about a stay is what kind of place it was, and the phone doesn't say.
Reverse geocoding gives an address, a ZIP code or a highway most of the time and an area of interest
now and then, a park or a market or a campus, but never "cafe". OpenStreetMap does, so once a month
the journal downloads every named cafe, restaurant, shop, gym, park, museum, petrol station, clinic
and the rest in a box around home. Around a city a 20 km box is somewhere over ten thousand places
and under a megabyte. The places that never get a question stay on the map too, so a stay at the
pharmacy isn't put down to the cafe next door.

Picking the place is a guess, so it's made as one. Every place within 110 m gets a likelihood from a
round Gaussian whose spread is the position's accuracy $`a`$ and the place's size $`s`$ together, 10
m for a shop's node and 35 m for the centre of a building:

```math
L_i = \frac{1}{2\pi\sigma_i^2}\exp\left(-\frac{d_i^2}{2\sigma_i^2}\right), \qquad \sigma_i^2 = a^2 + s_i^2
```

Somewhere that isn't on the map gets a share of its own, $`L_0 = 1/(\pi R^2)`$ with $`R = 110`$ m,
as if it could be anywhere in reach. The best place has to come out more likely than not, $`L_i /
\sum_j L_j \ge 0.5`$, or the stay goes down as its area of interest or as nowhere in particular. A
cafe 8 m from a good fix, with nothing else close, comes out above 0.9. A dozen shops within 60 m of
a fix that's 40 m off indoors leave none of them anywhere near a half, so that stay gets no name and
no question, and that's the right way for it to fail, since a wrong guess means asking about the
wrong shop, or a clinic. Naming a place like that by voice ("that's my gym") would be the next thing
to build, so it gets its questions after all.

## What gets asked

Asking about everything would go wrong fast. A question after every trip to the supermarket is the
house nagging, the same habituation problem the digest has
([caring.md](caring.md#hearing-it-again)), so what gets asked comes down to novelty. Work gets a
question once a day, however ordinary the day. Anywhere new that's a cafe, a restaurant, a bar, a
shop, a gym, a park or a museum gets one. Somewhere familiar only gets asked about again after its
kind's `again_days` in the questions file, 14 for a cafe or a restaurant, 30 for a shop, 7 for the
gym, and a film or a concert every time since every one is different. A supermarket gets asked about
the first time and never again. A doctor's, a pharmacy, a place of worship, a petrol station, a bank
and anywhere with no name on the map never get a question, and that last one is mostly other
people's houses.

Two places at most go in one question, work first, then anywhere new, then the longest stay, so it
comes out as "How was work? And {name}, how was the ambiance?". Once you've answered, the rest of
the trip is dropped, so last night's shop doesn't turn up tomorrow. The questions are templates,
never one of the last three used for that kind, and none of them says how long you were anywhere.

The asking happens after the welcome home. Jarvis says the question, the TV goes quiet if it's on,
and the Hub listens on its own (below), so the answer goes into the journal and nowhere near the
cloud agent. Then "Anything else?" once, for whatever comes to mind a few seconds later. "Not now"
is an answer, silence is too, and either way that trip doesn't come round again. Not with guests in,
not at night and not with Jarvis muted. "Note" and anything at all adds a line whenever, and "ask me
about my day" asks now, even with "Jarvis asks how it went" switched off.

## Listening while you think

1.25 seconds of silence is the longest Home Assistant's voice pipeline will wait before it decides a
turn is over, and 15 seconds is the most it'll listen to at all, which is right for "lights off" and
wrong for a question like "how was work?", where you pause, think, go back to something and ramble
on. Asked through the pipeline, a journal answer gets cut off before it's finished. So after the
question the Hub listens itself, from the same echo-cancelled mic the satellite uses, and writes the
answer down with Parakeet, also on the Hub.

A 30 ms frame counts as speech when its level is over both a fixed floor of 40 (out of 32,767, about
-58 dBFS) and six times the room's own level, about 16 dB, which the quiet frames keep up to date as
a running average, $`f \leftarrow 0.95 f + 0.05 r`$. With nobody talking the echo-cancelled mic sits
around 1 to 3. The answer starts when 5 of the last 7 frames are speech, since a tenth of a second
of something, a key press most likely, once got taken for an answer and came back from Parakeet as
"Mm.". It's over after 3.5 seconds of quiet, after 10 seconds of nothing at all, or at 3 minutes,
and anything under 0.3 seconds of speech counts as nothing said. Parakeet gets it in pieces of at
most 25 seconds, each cut at the quietest 30 ms in its last five, so a word isn't split down the
middle. A test answer in Kokoro's voice with a three-second pause in it came back word for word, in
under 8 seconds with Kokoro speaking it included.

Where it stops holding is the room. A fixed 3.5 seconds is a guess at how long people think for, and
the speech test is just loudness, so music playing on something other than the TV, or someone else
talking, keeps it listening until the three minutes are up. The satellite's own wake word is still
running while it listens too, so saying "Jarvis" in the middle of an answer starts a whole other
conversation.

## Places, trips and the patterns in them

The same positions also go into a timeline, the way Google's Timeline and Apple's Significant
Locations are described: visits and the routes between them. Neither says how it's done, but the
research all does it the same way, and so does this (`hub/hub_places.py`, served as `GET /patterns`).
Positions worse than 150 m go, and so does any jump faster than a car. A stay is a run of positions
in one zone, within 120 m of where the run started, or on the same Wi-Fi access point, which beats
GPS indoors, where it wanders through the walls. Stays join up into the places the journal already
keeps, so the same spot keeps the same name, and a place with no name on the map borrows the street
the phone's own reverse geocode gave it, which reads better than "somewhere with no name".

Whatever's between two stays is a trip, with its length along the positions, its time, how it was
made, and the grid squares it crossed, about 280 m a side, so two drives to work can be told apart
by their route. How it was made comes from the phone's motion chip and the Wi-Fi. A network that's
mostly on while the phone says it's driving is the car's, and being on it away from home is never a
stay, so a traffic jam doesn't become a visit. Parked in the drive the car's Wi-Fi still reaches the
phone, which took a while to see: it broke a month of evenings at home into four-hour drives until
the car's network stopped counting inside a zone. Over 150 km in a trip at over 150 km/h is a
flight, and hours with no position at all is a gap, not a drive.

The patterns are the last 7 days against a usual week, which is the median of three ordinary weeks
before it. A week with more than a day spent over 150 km from home was a trip away, and says nothing
about your habits, so it's skipped, looking back up to eight weeks for three that weren't, and the
places on a trip can never turn up as somewhere you've stopped going. What comes out, each as a
line for the Trends page (`packages/lately.yaml`): how many places you went and which were new, a
regular you haven't been to for well past its usual gap, the radius of gyration (how spread out the
places you spent time at were), driving and walking time, the commute each way and whether it took
the usual route, when you got home from work, evenings out, and time at unnamed places, which is
mostly other people's homes. Driving time is the distance at town speed when a drive took far
longer than that, because the phone doesn't always report a five-minute stop.

How good it can be is set by the phone. iOS sends a position when the phone has moved a few hundred
metres, on entering or leaving a zone, and when the app wakes, about 30 a day here, accurate to 5 m
at the median and 22 m at the 90th percentile. Arrival and departure times are the softest part,
because a position can arrive minutes after the fact. Zones are what make them sharp: the phone
itself watches a zone's edge and says the moment it's crossed. So a place you go to often is worth
a zone.

The map only knows what's on it, and the places that matter most usually aren't: a friend's house is
"somewhere with no name", and a new cafe can be missing for months. So journal.toml takes
`[[places]]` you name yourself, each with a kind, which beat anything the map or the phone would call
them. A place can be given by its coordinates, by a zone of the same name, or by its address alone,
and the address is matched on the first visit against the house number the phone's own reverse
geocode gives for where you stopped, within a few doors, so a friend's address never has to be sent
to a geocoder to be found. Friends' places are never asked about. They go into their own line,
counted in visits rather than hours, because dropping round for twenty minutes matters as much as a
whole evening, and a regular one you've stopped visiting turns up by name.

## Why a night went the way it did

A trend says bedtime moved. What you actually want to know is why, and that's mostly in what the
house already saw that evening. Home Assistant sends the nights to the Hub (`POST /nights`, the
sleep log and the mornings), and `hub/hub_why.py` puts each one next to its day: out after 9, home
after 11, a bar, dinner out, a friend's, a coffee shop after 2, a gym or a park, work past 6:30, the
TV on or the computer in use past the planned bedtime, away from home, and whether it was a Friday
or Saturday night.

The computer is the one to be careful with, because it's the easiest thing to count wrong. Its
screen being on and the session unlocked isn't you on it: Windows wakes itself for updates, a video
or a game keeps the display up with nobody there, and the first version of this counted the screen
and blamed the computer for late nights it had nothing to do with, mostly from nights it sat
unlocked with nobody at it. What counts now is `binary_sensor.computer_in_use`: unlocked, with real
keyboard or mouse input in the last 5 minutes (HASS.Agent reads the time of the last input every 15
seconds, and that's the one thing only a person does), and not input the house caused itself in the
75 seconds after Jarvis speaks through it. Counted that way the computer drops out of the effects
altogether, which is the honest answer from the nights there are so far.

From that it learns what each one tends to do to falling asleep, sleep length, HRV, resting heart
rate and how long it takes to drop off. The nights with it against the nights without, weekend
nights against weekend nights and weeknights against weeknights, because a Saturday is late for its
own reasons. Things come together, though. A bar night is also out late, and might happen to be a
TV night, so a straight comparison would hand the TV some of the bar's effect. So it goes one driver
at a time, the strongest first, takes that driver's difference out of its nights, and asks what
still explains what's left, until nothing does. Nothing is kept with fewer than three nights each
way, or a difference under one and a half standard errors, or one too small to matter. Forty nights
is a small sample and this is association, not proof, so the page says "tends to" and gives the
counts.

Then it explains. Each of the last seven nights is put against its usual (weekend against weekend
again), and one that moved half an hour or more gets what was there that evening in plain words,
"The Local, a bar, until 11:30 PM; on the computer 40 min past the plan". When nothing the house saw
explains a late night, it says so rather than guessing, because a phone in bed doesn't show up
anywhere. And when this week's bedtime moved, the line on Home says which drivers happened more
often than usual, times what each tends to do.

## What stays in the house

Asking how the cafe was means the house knowing you were at a cafe, which is exactly the kind of
thing worth keeping in. Positions never leave the house. The map comes down as a box around home, so
OpenStreetMap learns roughly which city you live in and nothing about where you've been, the place
matching runs on the Hub, and the questions are templates written there, so no model sees the place
names either. The answers are kept twice, in the Hub's SQLite and as a line in
`/config/journal/journal.md`, which goes with Home Assistant's backups. The car's history sits in
the same database, because its drives only get a from and a to from the phone's trips
([car.md](car.md)).

It stops holding past the edge of the box. A trip out of town has no map, so the only names it gets
there are the phone's areas of interest, a park or a market, and a cafe in a town you're visiting
goes unasked. The box grows by itself to cover where the phone has been, up to 40 km, but a weekend
away is never going to be inside it.
