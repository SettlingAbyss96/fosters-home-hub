# The car

*Level 2 to 3. What the house knows about the car, what it works out from that, and what it does
with it. The Home Assistant side is `packages/car.yaml`, the history and the sums are
`hub/hub_car.py` on the Hub next to the journal ([journal.md](journal.md)), and the reminders about a
finished charge are in [routines.md](routines.md#the-car).*

How far the car will go is the energy left in the battery over what a kilometre costs right now,
the charge $`s`$ as a fraction times what the battery holds $`E`$, divided by the consumption at
today's temperature:

```math
d = \frac{s \, E}{c(T)}
```

Most of this page is about getting those three honest, because the car only gives one of them
straight. The charge comes from the car every 15 minutes at best. What the battery holds is a spec
sheet number for a new battery and the car never says what it holds today. And $`c`$, in kWh per
100 km, moves with the temperature and the speed and the driving, so the car's own range figure,
which is built on the last few drives, runs optimistic the morning after a warm week and pessimistic
after a cold one.

## What the car says

The car talks to Home Assistant through its maker's cloud, for this house Audi Connect on a US
myAudi account, and `tools/setup_ha.py car` renames what the integration makes onto `car_` names so
nothing else in the house cares which make it is ([devices.md](devices.md) has the list). Every 15
minutes at best that's the charge, the car's own range, the odometer, the plug and the charging
state, power, AC or DC and when it'll be done, the locks, doors, windows and trunk, and the car's
short-term trip memory with distance, minutes, average speed and average kWh per 100 km. The
temperature that goes with each snapshot is the house's weather, `weather.forecast_home`, which is
close enough for a car that's mostly within a few km of it.

What it doesn't give says as much. The parked position comes back empty, an HTTP 204 on this
account, so the device tracker stays unavailable and the "is moving" sensor, which follows from it,
reads on while the car sits in the garage, and nothing here reads either of them. Sharing the
position is a privacy setting in the car itself and I haven't found it yet, and the house mostly
doesn't need it anyway (the drives below say why). There's no charge limit on the US API, nothing
from the 12 V battery, and a service interval left over from older models that means nothing on
this one.

The login can also just die. It did one night at 04:25 and stayed dead, every entity unavailable,
until the integration was reloaded by hand, so `car_watchdog` reloads it after 30 minutes
unavailable and checks again every hour after that.

## Why the history lives on the Hub

The cloud only ever knows what the car is right now. Home Assistant's recorder keeps states, but a
drive is a story spread across a dozen of them, and the questions worth asking, like where a drive
went or how long the car sat at a charger after it finished or what the battery really holds, need
the phone's trips, which already live in the journal's database on the Hub. So `car_to_journal`
sends the Hub a snapshot a few seconds after anything about the car changes and once an hour
regardless, and the Hub keeps a row only when something changed or an hour has gone by. The trip
memory gets its own table, one row per trip id, updated as its numbers grow. It's all stored in km,
kWh and °C the way the car reports it and turned into miles, mi/kWh and °F on the way out if the
house uses those.

Home Assistant reads the result back every 5 minutes as `sensor.car_story`, which carries now,
today, the last 12 drives and 8 charges, what a usual day looks like, the battery, and a few lines
for the Lately card. None of it leaves the house, same as the journal ([privacy.md](privacy.md)).

## Drives

The car's trip memory is a strange unit. It keeps adding to the same trip until the car's been
parked for about two hours, so a run to the shop and back is one trip and so is a commute with a
stop for coffee, and the numbers grow as it goes. The phone splits it properly. The journal already
finds stays and trips in the phone's positions and gives each trip a mode, so every car leg the
phone saw goes to the first car trip that ended at or after it, within 15 minutes, and the drive
gets a from, a to and the stops in between, named the way the journal names places: home, a place
from the map or your own list, somewhere on a street, or somewhere with no name.

Where the phone sat somewhere for 15 minutes or more in the middle of a car trip, that's two drives.
The first real one was work, an hour and three quarters at Home Depot, and back to work, which the
car counted as a single 66-minute trip from work to work. Split, the car's distance and minutes are
shared out by the phone's legs, and both halves get the trip's average consumption because that's
all the car gives. A shorter stop, the coffee on the way in, stays a stop in the middle of one drive.

The car's timestamp on a trip is when it reported the trip, which is usually a minute or two after
it's parked and sometimes hours. The first one came in stamped 13:36, three minutes before it
reached Home Assistant, for a commute that had finished at half past nine, because the login had
only just come back to life. So a trip's time comes from the odometer instead. It ends at
its start mileage plus its distance, which puts the end between the last snapshot short of that and
the first one at it, and the phone's legs in that window are the drive. The stamp is only the
fallback for a trip the snapshots don't reach yet.

A car leg in the phone with no trip in the car's memory is somebody else's car, a friend driving or
a ride somewhere, and it's left out of everything here.

Where the car is parked falls out of the same thing, since it's wherever the phone stayed after the
car's last drive, or where the phone was when a charge started. That's what "where's the car"
answers, and for most of what I'd ask it's a better answer than a GPS position would be, because
it's a name and not a pin on a map.

## Charges

A charge is a plug in to a plug out, read out of the snapshots: the charge it started and ended at,
the peak power, AC or DC (the car says, and anything over 22 kW is DC whatever it says), when it
finished, and how long it sat plugged in after that. The last one is the expensive one at a public
charger, which bills idle minutes once the car stops charging, and it's the number the reminders in
[routines.md](routines.md#the-car) exist to keep near zero. The kWh added is the change in charge
times what the battery holds, so it stays empty until that's known. The peak is the highest of
readings 15 minutes apart, which on a short DC stop is probably well under what the charger really
did.

## What a kilometre costs

Efficiency lately is the last 28 days of trips weighted by distance,

```math
\bar c = \frac{\sum_i d_i c_i}{\sum_i d_i}
```

so a 2 km hop with a cold cabin doesn't count the same as a 40 km commute. The cold is where the
house can do better than the car. Heating the cabin and the battery costs roughly a fixed amount
for every degree below comfortable, so each trip's consumption against the outside temperature at
its start is fitted by least squares to

```math
c(T) = a + b \max(0,\ 20 - T)
```

with $`T`$ in °C. It wants 8 trips spread over at least 6 °C before it says anything, because two
weeks of the same weather gives a slope made of noise. With a fit, the range at today's temperature
is $`s E / c(T_{\mathrm{now}})`$, and the house goes by whichever is lower, that or the car's own
figure. I'd expect the car's number to run high on the first cold morning of the year, which is the
one morning it matters. The knee at 20 °C is my guess and nothing more, and a car with a heat pump
would probably bend less and later.

## What the battery really holds

Every trip carries its own energy, $`d_i c_i`$, and between two charges the charge drops by a known
amount $`\Delta s`$, so what the battery holds falls out of a stretch of driving:

```math
E \approx \frac{\sum_i d_i c_i}{\Delta s}
```

A stretch has to be long enough to mean something, at least 15 % of charge and 20 km, and its trips
have to cover at least 90 % of what the odometer did over it, otherwise one missed trip makes the
battery look smaller than it is. The figure is the median of the last 6 stretches once there are 2.
`usable_kwh` under `[car]` in `hub/journal.toml` is what the battery held new, and with it set the
page shows the estimate as a percent of that and the charges get their kWh before there's an
estimate.

I don't trust it much yet, and I'd rather say so. The consumption is what the car measured, and
nobody outside the factory knows quite what it leaves out, preconditioning on the plug probably,
the 12 V side maybe, and the charge percentage is the car's own estimate on top. So it's an estimate
of an estimate, good for a trend over a year and not for an argument with the dealer, and the page
says how many stretches it came from.

## Tomorrow

A usual day is the average of the last 28, from the odometer, or for the days before the car's data
started from the phone's car legs plus a tenth, since the positions cut corners. Tomorrow is the
median of the last 4 of the same weekday, and what it needs is that with a margin and a reserve,

```math
d_{\mathrm{need}} = 1.3\, d_{\mathrm{tomorrow}} + 25\ \mathrm{km}
```

both of which live in `[car]`. At the bedtime nudge, if the lower of the two ranges is short of that
and the car isn't plugged in, Jarvis says so, and the car's page shows how many usual days are left
in it.

## What the house does with it

- `sensor.car_status` is Charging, Plugged in, Parked or No data, with a short line for the tile and
  a spoken one for Jarvis
- `binary_sensor.car_needs_attention` is on for anything left unlocked or open, or not enough for
  tomorrow, and carries the sentence that says which
- At the bedtime nudge or Night mode a car left unlocked or open gets mentioned, at most once in 8
  hours
- On a charger at home with a time limit, a deadline counted from the charge starting, or the end of
  the charge if that comes first, and reminders before it that only stop when the car says the plug
  is out ([routines.md](routines.md#the-car) has how)
- "How's the car", "where's the car", "warm up the car" and "turn off the car's climate" work by
  voice. Warming it up starts the car's climate at `input_number.car_climate_temp` with the window
  heating on, and off the plug that comes out of the battery, so the button on the page asks first
- Lately gets three lines on the car's page: this week's distance against a usual week, this week's
  efficiency against the four weeks before with the temperatures when they're 3 °C or more apart,
  and how long the car's been left plugged in after charging lately. Distance and efficiency drift
  in ways nobody notices from the seat, which is the only reason they're there

The tile on Home is the charge as a ring, with where the car is and today's driving under it, or
whatever needs attention instead, and it takes a colour from how far the car will go, the lower of
the two ranges. Blue normally, yellow at 60 miles or under, red at 30 or under (`low` and `mid` on
the card, in the house's units). Charging it's green and the colour breathes, slowly, and under the
name it says when it'll be done and when it has to come off the charger. Plugged in at home with
the charger's clock running and the charge done it's amber, and in the last half hour of that clock,
the alarm's half hour, it's red and pulses faster. The colour is a wash from behind the ring and a
tint on the border, never a filled card, so it reads from across the room and still sits with the
glass tiles around it, and with reduced motion on it stays still. Tapping it opens the car's page, with the drives and where they went, the charges and how long each
one sat afterwards, a day's driving over 30 days, and while it's plugged in a card for the charge
going on now: a time bar from the charge starting to the fees starting, with the charge so far, the
car's done time, the charger's deadline and the grace after it, and under it how long it's been
charging, when it'll be done, when it has to be out, when it'll reach 80% at the rate it's charged
at so far (after 45 minutes, since the start of a charge ramps), what it'll be at by the deadline
when it won't finish in time, and what's gone in, the charge over the last week, and the range and
battery numbers from above.

## What I'd like to try next

The cloud is slow and it's somebody else's, and there are other ways to get at a car:

- An OBD-II dongle with Wi-Fi, WiCAN being the open one, reading the car's own bus. Real-time charge,
  the 12 V battery, cell voltages and temperatures, and the battery management's own idea of what
  the battery holds, which would retire the estimate above. It needs the right PIDs for this car and
  a way not to drain the 12 V battery while it's parked, and that second part is what I'm least sure
  about
- ABRP's live telemetry, to plan the long drives around the real consumption, though it's one more
  cloud
- Smartcar, a paid API over the same maker clouds, mostly worth it if the integration breaks for good
- EVCC, if there's ever a charger at home to run, for charging when power is cheap
- The phone's CarPlay automations already call `car_started` and `car_parked`, and if they ever fire
  dependably they'd put the start and end of each drive to the second instead of the 15-minute grid
