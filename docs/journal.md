# How did it go?

*Level 2 to 3. Jarvis asking about the day once you're home: how the house works out where you were
from the phone, what's worth a question, and what happens to the answer. The code is
`hub/hub_journal.py`, the questions are in `hub/journal.example.toml` (copy it to `hub/journal.toml`
to make them yours), and the Home Assistant side is `packages/journal.yaml`.*

The idea is a small journal that mostly writes itself, one question at a time. Back from work,
Jarvis asks how work went, and back from a cafe you hadn't been to before, it asks what the place
was like. Whatever you say goes in the journal with the date and the place, and "what's in my
journal today" reads it back.

## Where you stayed

iOS only reports a position when the phone has moved a few hundred metres or crossed a zone, so a
stay is often a single position and then nothing until the next place. The journal takes that
position as the start of a stay and works out the end from the next one. If the next position is
$`d`$ metres away, the phone left about as long before it as the drive took:

```math
t_{\mathrm{end}} = \max\left(t_{\mathrm{last}},\ t_{\mathrm{next}} - \frac{d}{v}\right), \qquad v = 10\ \mathrm{m/s}
```

Positions within 120 m of each other are one place, anything under 8 minutes is a stop and not a
stay, and anything within 350 m of home is home. A zone in Home Assistant is a place of its own, and
the phone itself says the moment a zone's edge is crossed, so a place you go to often is worth one.
Work needs one, called Work (Settings, then Areas, labels and zones), big enough for the whole site.

## What kind of place it was

The phone gives an address and never "cafe". OpenStreetMap does, so once a month the journal
downloads every named place in a box around home, which grows to where the phone has been, up to 40
km. Every place within 110 m gets a likelihood from a round Gaussian whose spread is the position's
accuracy $`a`$ and the place's size $`s`$ together, 10 m for a shop's node and 35 m for the centre
of a building:

```math
L_i = \frac{1}{2\pi\sigma_i^2}\exp\left(-\frac{d_i^2}{2\sigma_i^2}\right), \qquad \sigma_i^2 = a^2 + s_i^2
```

Somewhere that isn't on the map gets a share of its own, $`L_0 = 1/(\pi R^2)`$ with $`R = 110`$ m.
The best place has to come out more likely than not, $`L_i / \sum_j L_j \ge 0.5`$, or the stay gets
no name and no question, since a wrong guess means asking about the wrong shop, or a clinic.

The places that matter most usually aren't on the map, so `journal.toml` takes `[[places]]` you name
yourself, each with a kind, which beat anything the map would call them. One can be given by its
coordinates, by a zone of the same name, or by its address alone. The address is matched against the
house number the phone's own reverse geocode gives for where you stopped, so a friend's address
never has to be sent to a geocoder.

## What gets asked

A question after every trip to the supermarket is the house nagging, so what gets asked comes down
to novelty. Work gets a question once a day. Anywhere new that's a cafe, a restaurant, a bar, a
shop, a gym, a park or a museum gets one, and somewhere familiar only again after its kind's
`again_days` in the questions file. A doctor's, a pharmacy, a place of worship, a bank, a friend's
and anywhere with no name on the map never get a question. Two places at most go in one, and none of
them says how long you were anywhere.

It comes after the welcome home. "Not now" is an answer, silence is too, and either way that trip
doesn't come round again. Not with guests in, not at night and not with Jarvis muted. "Note" and
anything at all adds a line whenever, and "ask me about my day" asks now.

## Listening while you think

1.25 seconds of silence is the longest Home Assistant's voice pipeline will wait before it decides a
turn is over, which is wrong for "how was work?", where you pause, think and ramble on. So after the
question the Hub listens itself, from the same echo-cancelled mic the satellite uses, and writes the
answer down with Parakeet, also on the Hub.

A 30 ms frame counts as speech when its level is over both a fixed floor of 40 and six times the
room's own level. The answer starts when 5 of the last 7 frames are speech, so a key press doesn't
count as one, and it's over after 3.5 seconds of quiet, after 10 seconds of nothing at all, or at 3
minutes. The speech test is just loudness, so music keeps it listening until the three minutes are
up.

## Places, trips and the patterns in them

The same positions also go into a timeline of visits and the routes between them
(`hub/hub_places.py`, served as `GET /patterns`). Whatever's between two stays is a trip, with its
length, its time, the grid squares it crossed and how it was made, which comes from the phone's
motion chip and the Wi-Fi.

The patterns are the last 7 days against a usual week, the median of three ordinary weeks before it.
A week with more than a day spent over 150 km from home was a trip away and gets skipped. What comes
out, each as a line for the Trends page (`packages/lately.yaml`): new places, a regular you haven't
been to for well past its usual gap, how spread out the week was, driving and walking time, the
commute, when you got home from work, evenings out, and friends, counted in visits rather than
hours.

## Why a night went the way it did

A trend says bedtime moved. What you want to know is why, and that's mostly in what the house
already saw that evening. Home Assistant sends the nights to the Hub (`POST /nights`), and
`hub/hub_why.py` puts each one next to its day: out late, a bar, dinner out, a friend's, a late
coffee, the gym, work running long, and the TV or the computer past the planned bedtime. The
computer only counts with real keyboard or mouse input (`binary_sensor.computer_in_use`), because a
screen that's on isn't anyone.

From that it learns what each one tends to do to falling asleep, sleep length, HRV and resting heart
rate, weekend nights against weekend nights and weeknights against weeknights. A bar night might
happen to be a TV night too, and a straight comparison would hand the TV some of the bar's effect,
so it goes one driver at a time, the strongest first, takes that one's difference out, and asks what
still explains what's left. Nothing is kept with fewer than three nights each way, or a difference
under one and a half standard errors. It's association and not proof, so the page says "tends to"
and gives the counts, and when nothing the house saw explains a late night, it says so.

## What stays in the house

Positions never leave the house. The map comes down as a box around home, so OpenStreetMap learns
roughly which city you live in and nothing about where you've been, and the questions are templates
written on the Hub, so no model sees the place names either. The answers are kept twice, in the
Hub's SQLite and as a line in `/config/journal/journal.md`, which goes with Home Assistant's
backups. The rest is in [privacy.md](privacy.md).
