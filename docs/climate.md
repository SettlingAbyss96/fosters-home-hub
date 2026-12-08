# Heating with the sun

*Level 3. Status: spec. The long project: blinds, a thermostat and the sensors under them, run as
one controller that heats the apartment with the sun while I'm out and works around the scene while
I'm in. The pieces have pages of their own: [model.md](model.md) for the 3D model,
[airflow.md](airflow.md) for the CFD and [blinds.md](blinds.md) for building the blinds.*

On a cold clear afternoon a window facing the sun is a heater. A patch of sunlight lands on the
floor, the floor warms up, and each square metre of glass lets in a few hundred watts the heating
didn't have to make. The same glass at night or under a grey sky runs the other way. It sits a lot
colder than the room, the air touching it cools and sinks and rolls across the floor, and the room
loses heat through it faster than through any wall. A blind sits between those two cases, and right
now nothing in the apartment decides which one it's in.

## Open or closed, in one line

Per square metre of window, with the blind open a fraction $`\beta`$ (1 open, 0 shut), the glass
gains $`g S`$ from the sun and loses $`U (T - T_{\text{out}})`$ to the cold:

```math
q(\beta) = \beta\, g\, S - U(\beta)\,(T - T_{\text{out}})
```

$`S`$ is the sun on the glass in W/m², $`g`$ is how much of it gets through as heat (the glass's
solar heat gain coefficient, about 0.7 for clear double glazing and more like 0.3 to 0.5 for low-e)
and $`U(\beta)`$ is how easily heat leaks out, which a closed blind lowers. Opening beats closing
when

```math
g\,S > \bigl(U_{\text{open}} - U_{\text{closed}}\bigr)(T - T_{\text{out}})
```

Double glazing is somewhere around 2.8 W/m²K, and the DOE says a tightly fitted cellular shade cuts
the heat lost through a window by 40% or more, so call the difference about 1.1 W/m²K. At 21 °C
inside and 0 °C outside that's about 23 W/m² of extra loss with the blind open, and with $`g`$ at 0.5
the sun has to put about 46 W/m² on the glass to pay for it. Direct winter sun on a window facing it
is several hundred, night is all loss, and an overcast sky sits close enough to the line that the
real numbers for each window decide it. Daylight runs at something like 110 lumens per watt, so the
line is around 5,000 lux on a sensor looking out of the window, which the `window-light` node
([esp32.md](esp32.md)) can check directly.

Summer flips the sign of the heat I want, and the same sum says close the blinds whenever the sun's
on the glass. The DOE puts a tight cellular shade at up to 60% less unwanted solar heat.

## Away, the planner drives. Home, the scene does

Every light in the house already goes through one gate with priorities ([control.md](control.md)),
lower number wins: the alarm at 1, me by hand at 2, routines at 3, the mode's look at 4 and
background at 5. The blinds and the thermostat join the same gate, and the climate planner asks at
5. It only drives what nothing else is holding. The arbiter is written around lights today, but a
hold is a priority, a time and a source on an entity, so a cover or a thermostat fits the same table.

While I'm out nothing else asks, so the planner owns the blinds and the setpoint, inside a few hard
limits: a floor temperature it never goes under, and the blinds closed after dark regardless,
which the sum above wants anyway.

While I'm home the scene comes first. The look, the routines and my own hand set the blinds for the
view, the privacy and the morning light ([routines.md](routines.md) already wants them opening at the
wake time), and the planner gets told where they are. That changes the structure of the controller,
because the blind position stops being an input the planner chooses and becomes a disturbance it
measures and plans around. It still has the thermostat, inside the comfort band the mode asks for,
and the arrival guess the house already makes lets it warm the place before I'm back.

The thermostat keeps its own loop. The planner is the outer loop handing it a setpoint, which is
plain cascade control, and the fast part stays in a box that's been tested on thousands of houses.

## A model fitted, not guessed

The planner needs to know how the apartment holds heat, and that's the one-room model from the MPC
section in [control.md](control.md) with the sun and the blinds added:

```math
C\,\frac{dT}{dt} = Q_{\text{heat}} + g A_w\, \beta S - \bigl(UA + U(\beta) A_w\bigr)(T - T_{\text{out}})
```

$`C`$ is the heat the place stores per degree, $`UA`$ is everything that leaks heat apart from the
windows, $`A_w`$ is the window area and $`Q_{\text{heat}}`$ is what the heating puts in. In an
apartment the outside isn't the only boundary either. Neighbours above, below and beside are a
heater I don't control, and I'd let the fit find out how big that term is instead of guessing.

None of these numbers come from a spec sheet. They get fitted from logged data, at five-minute
steps with least squares to start, and Bacher and Madsen's way of choosing the model is the one I'd
follow: start with one temperature state, and only add a second for the slow mass of the walls and
furniture if a likelihood ratio test says the fit improved enough to be worth it. The time constant
$`C/UA`$ falls out of it, and I'd guess it's hours, but the data gets the last word on that. The
blind terms can only be fitted once a blind moves, so the first few weeks fit $`C`$, $`UA`$ and the
heating with the blinds left where they are.

This winter is the time to start logging, since a heating season is exactly what the fit needs and
the recorder keeps everything already.

## The tall rooms and the fan

Some of the rooms here have tall ceilings, and warm air goes straight up into them. The heating fills
the top of the room first, a thermostat at chest height doesn't see it, and the room ends up warmer
where nobody is than where I am. How much warmer is the first thing I'd measure, and a few degrees
from floor to ceiling wouldn't surprise me.

The ceiling fan undoes that if it runs slow in its winter direction, with the blades pushing air up
so it spreads across the ceiling and comes back down the walls without blowing on anyone. That makes
it an actuator for the planner: with the heating on and the top of the room more than a degree or
two warmer than head height, run it on low. In the model the tall rooms get two air temperatures
instead of one, upper and lower, and the fan is the exchange between them,

```math
C_u\,\frac{dT_u}{dt} = \ldots - \dot m\,c_p\,(T_u - T_l), \qquad C_l\,\frac{dT_l}{dt} = \ldots + \dot m\,c_p\,(T_u - T_l)
```

where $`\dot m`$ is the mass of air it swaps between the layers each second. It's small with the fan
off, since warm air on top of cool is stable, and the fit finds it for each speed.

Summer runs the other way round. A fan cools people, by moving air over skin, and does nothing for
the room, so in summer it only runs when someone's in the room and never while I'm out.

It isn't in Home Assistant yet and it didn't come with a remote, so how to drive it depends on what
the label on the motor says. If it's an ordinary AC fan with pull chains, a smart fan-speed switch on
the wall does speed, one rated for ceiling fans and never a light dimmer, which makes a motor hum and
run hot. The chain stays on high so the switch has the full range, and the direction stays a slide
switch on the motor housing, a twice-a-year job by hand. A plain on and off smart switch would almost
do on its own, with the chain left on low all winter, since mixing the tall rooms only ever wants
low. If it turns out to be DC, the speed and the direction live in its own controller, a switch on
its circuit can only cut the power, and anything that varies the voltage is out, so it'd be whatever
that controller listens to: a wired wall control, Wi-Fi of its own, or a radio an ESP32 with a CC1101
can learn. Either way the old switch goes in a drawer, to put back on moving out.

## What it needs to see

| Signal | From | For |
|---|---|---|
| Room temperature and humidity | the SHT40 on each room node ([esp32.md](esp32.md)) | the state the model tracks |
| Temperature near the floor, and near the ceiling in the tall rooms | a second SHT40 on a lead under the main room's node, and one up high on a long lead or a shelf | how much the air layers, when the fan should run, and checking the CFD |
| Fan speed and direction | whatever ends up controlling it | $`\dot m`$ |
| Heating on or off, and how hot the supply air is | a DS18B20 probe in a supply vent on a small node | $`Q_{\text{heat}}`$, without touching the thermostat |
| Sun on each side of the apartment | a `window-light` per side, later in each blind's own box | $`S`$, and the open or closed call |
| Outdoor temperature | the weather integration Home Assistant already has | $`T_{\text{out}}`$ |
| CO2 | an SCD41 in the bedroom, maybe the living room too | stale air, and air change rates ([airflow.md](airflow.md)) |
| Particles | a PMS5003 or Sensirion's SPS30 in the living room | cooking, and whether a window open is worth the heat |
| Blind position | the blind's own node | $`\beta`$ |

The vent probe is my favourite line in that table, because a supply vent suddenly running far warmer than the room
says the heating is on without asking the thermostat anything, so the model can be fitted on the
thermostat I have now.

The air sensors feed the planner too. In winter fresh air costs heat, so when the CO2 climbs it
weighs a bathroom fan or an open door before a window.

## The thermostat

This one I'd buy. It drives equipment that belongs to the landlord, and the protections a heating
system needs (minimum off times for a compressor, keeping a heat pump off its backup heat strips)
are things a commercial thermostat has had right for years. ESPHome has a thermostat component and
it's tempting, but not on equipment that isn't mine. It has to talk to Home Assistant locally, over
Matter or HomeKit, and before picking one I need to know what the system is: heat pump or furnace,
one stage or two, and whether there's a C wire to power it. The old one goes in a drawer, to put
back on moving out.

## The order

| Step | What | Needs |
|---|---|---|
| 1 | Scan the apartment, then measure what the scan can't be trusted on ([model.md](model.md)) | the phone, then a laser meter for a day |
| 2 | Room nodes, `window-light`, the vent probe and the air sensors up and logging | step 1 for where they go |
| 3 | Fit the thermal model | a few weeks of step 2 |
| 4 | The airflow sim ([airflow.md](airflow.md)) | steps 1 and 2 |
| 5 | One blind ([blinds.md](blinds.md)) | step 1 for the sizes |
| 6 | The open or closed rule while I'm out, and the fan on low when the tall rooms layer | steps 2 and 5, and a way to drive the fan |
| 7 | The thermostat, then the planner driving it | step 3 and the landlord |
| 8 | Model predictive control across the blinds and the thermostat together | all of it |

Step 6 is where the sun starts paying, and it only needs a blind and a light sensor. The sum above
is simple enough to run as a template long before there's a planner.

## Open questions

- What the heating and cooling are, and who controls them
- Which way each window faces and what glass is in it. The scan answers the first, and the second
  might be printed in a corner of the glass
- How much heat comes from the neighbours
- Whether the landlord's fine with a thermostat swap and blind brackets
- Whether the ceiling fan is AC or DC, from the label on its motor

## References

- [DOE Energy Saver, energy efficient window coverings](https://www.energy.gov/energysaver/energy-efficient-window-attachments): cellular shades, 40% or more off window heat loss and up to 60% off unwanted solar heat, both when tightly fitted
- [Bacher and Madsen, identifying suitable models for the heat dynamics of buildings (Energy and Buildings, 2011)](https://orbit.dtu.dk/en/publications/identifying-suitable-models-for-the-heat-dynamics-of-buildings/): grey-box models, grown one state at a time with likelihood ratio tests
- The MPC section and the arbiter in [control.md](control.md)
