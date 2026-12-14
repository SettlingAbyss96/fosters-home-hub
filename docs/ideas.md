# What I'd like to build next

*Level 3. The plans that hang together: a model of the apartment, blinds and a thermostat run as one
controller that heats with the sun, and the sums that fill in where there's no sensor.*

## The order

| Step | What | Needs |
|---|---|---|
| 1 | Scan the apartment, then measure what the scan can't be trusted on | the phone, then a laser meter for a day |
| 2 | Room nodes, `window-light`, the vent probe and the air sensors up and logging ([esp32.md](esp32.md)) | step 1 for where they go |
| 3 | Fit the thermal model | a few weeks of step 2 |
| 4 | The airflow sim | steps 1 and 2 |
| 5 | One blind | step 1 for the sizes |
| 6 | The open or closed rule while I'm out, and the fan on low when the tall rooms layer | steps 2 and 5, and a way to drive the fan |
| 7 | The thermostat, then the planner driving it | step 3 and the landlord |
| 8 | Model predictive control across the blinds and the thermostat together | all of it |

## The apartment in 3D

The scan is the reference, a laser distance meter gives the dimensions, and the model gets drawn clean
from both. A piece of furniture $`W_s`$ wide fits a gap $`W_g`$ when

```math
W_g - W_s > 2\sqrt{\sigma_g^2 + \sigma_s^2}
```

and the laser is good to about ±2 mm where I'd expect a couple of centimetres from a phone scan of a
whole room, so anything in a tight spot goes by laser or tape numbers, never scan numbers.

- Stray Scanner on the phone, since it keeps the raw video, depth and camera positions, then Open3D on
  the PC. Scan in loops, one room in one go, with the fan off and nothing moved halfway
- The laser takes the walls and both diagonals of each room, ceiling heights at every step, windows
  inside the frame with the recess, door gaps and vents
- FreeCAD for the shell, so a wrong measurement is one number to change, and Blender for everything
  visual, with the furniture as separate objects
- IKEA first for furniture. The product page's GLB gets rescaled to the spec table, and anything
  without one is a box at the listed size
- Cycles renders the lamps at their real lumens, and it has to match the lux sensors at a few settings
  before I'd believe it about a new lamp

What the house itself runs on is one file of coordinates, lined up with true north: rooms, windows,
lamps, nodes and furniture outlines, with room ids that match Home Assistant's areas. Like the scans,
it stays out of this repo ([privacy.md](privacy.md)). From it, in the order I think they pay off:

1. Sun on the sofa, the TV and each window, from pvlib and the window corners
2. Light where I'm sitting. With $`d`$ the lamp levels and $`A`$ the measured lux each one puts at
   each seat, it's $`E = A\,d + E_{\text{day}}`$, solved for the evening's 30 lux at the seat that's
   taken. Which end of the sofa that is takes an LD2450
3. Voice scripts like `devices_near` and `light_where_i_sit`, so the geometry stays in code and the
   agent only calls it
4. A dashboard from one render per lamp, last, since people who built one say they hardly
   look at it

## Heating with the sun

Per square metre, a window gains $`g\,S`$ from the sun and leaks $`U`$ for every degree it's colder
outside. Opening the blind beats closing it when

```math
g\,S > \bigl(U_{\text{open}} - U_{\text{closed}}\bigr)(T - T_{\text{out}})
```

with $`S`$ the sun on the glass in W/m² and $`g`$ how much of it gets through as heat. A tight cellular
shade takes about 1.1 W/m²K off double glazing's 2.8, so at 21 °C inside and 0 °C out, with $`g`$ at
0.5, the line is about 46 W/m², or around 5,000 lux on a sensor looking out. Direct winter sun is
several hundred. It's simple enough to run as a template, and in summer the blinds close whenever the
sun's on the glass.

While I'm out the planner owns the blinds and the setpoint, with a floor temperature it never goes
under and the blinds closed after dark. While I'm home the scene sets the blinds and the planner only
has the thermostat. It asks the arbiter ([control.md](control.md)) at priority 5, so it only drives
what nothing else is holding, and the thermostat keeps its own loop.

The model it plans with is one room, fitted from logged data at five-minute steps:

```math
C\,\frac{dT}{dt} = Q_{\text{heat}} + g A_w\, \beta S - \bigl(UA + U(\beta) A_w\bigr)(T - T_{\text{out}})
```

$`C`$ is the heat the place stores per degree, $`UA`$ everything that leaks apart from the windows,
$`A_w`$ the window area and $`\beta`$ how far the blind is open. A second state for the walls and
furniture only goes in if the fit earns it.

- $`Q_{\text{heat}}`$ comes from a DS18B20 in a supply vent and the measured flow, so it works with the
  thermostat I have now
- The thermostat I'd buy, local over Matter or HomeKit, because the equipment is the landlord's. The
  old one goes in a drawer for moving out
- With the heating on and the top of a tall room more than a degree or two warmer than head height,
  the ceiling fan runs on low in its winter direction. In summer it only runs with someone in the room
- An AC fan gets a wall switch rated for ceiling fans, never a light dimmer, and a DC one whatever its
  own controller listens to

Still to find out: what the heating is and whether there's a C wire, AC or DC on the fan, what glass
is in the windows, and what the landlord's fine with.

## The blinds

Cellular shades on a continuous cord loop, mounted inside the frame, with side channels if the gaps
are bad, since a blind only keeps heat in if it traps still air against the glass. The clutch in the
headrail holds the shade, so a motor turning a pulley on the loop is all it takes and nothing gets cut.

The drive is a NEMA 17 on a TMC2209 with a XIAO ESP32-C6, on a 12 V supply per window. The pull on the
cord gets measured with a luggage scale first, and a pulley of radius $`r`$ needs $`\tau = F\,r`$, so
20 N on 15 mm is 0.3 N·m.

- The limits live on the board and Home Assistant only says where to go, 0 to 100. Home is a switch at
  fully open, so every full open takes out the skipped steps
- Without Home Assistant it closes at sunset and opens at the last wake time it was told
- A button on the box goes to the gate as me, at priority 2
- The window's light sensor sits in the same box, looking out
- A tight shade on a cold night leaves the glass colder, so it opens a crack when the glass gets near
  the room's dew point

One window first, and a few weeks of living with it before the rest.

## Where the air goes

OpenFOAM on the FreeCAD shell, steady flow with buoyancy and the RNG k-ε model, at 5 cm cells, with
the fan as an actuator disk. I want to see which corners the vents never reach, what the cold windows
do to the floor, the bedroom with the door shut, and which spots are fit for a sensor.

Room CFD looks just as convincing with made-up inputs, so these are measured: the flow at each vent
with a vane anemometer, the supply temperature and the glass temperature. It has to land within a
degree or so of the room nodes on a steady cold day before anything else gets looked at.

The bedroom's air change rate needs no CFD, only an SCD41. After I leave in the morning the CO2 decays
towards about 420 ppm outdoors, and over $`t`$ hours

```math
n = \frac{1}{t}\,\ln\frac{C_0 - C_{\text{out}}}{C_t - C_{\text{out}}}
```

## Virtual sensors

Numbers at spots with no sensor, worked out from the model, corrected by the real sensors nearby and
carrying an uncertainty like the asleep filter does. In this order:

1. The inside of the glass, $`T_{\text{glass}} = T - R_{si}\,U\,(T - T_{\text{out}})`$ with
   $`R_{si}`$ about 0.13 m²K/W, which is 13.4 °C on a 0 °C night, and whether it's below the dew point
2. A roaming battery node with an SHT40 and a VEML7700, left at one spot for a few days and then moved
   on, because every other one here gets checked against it
3. Lux at each seat, once the lamp table's been measured
4. What a seat feels like, $`T_{op} \approx \tfrac{1}{2}(T_{\text{air}} + T_{mr})`$, where
   $`T_{mr}`$ is the surfaces around it weighted by how much of the view each one fills. With that
   glass a fifth of the view, the sofa feels like 20.2 °C when the thermostat reads 21, and that's the
   number the planner should aim at
