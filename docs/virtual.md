# Virtual sensors

*Level 3. Status: spec. Numbers at spots with no sensor, worked out from the model of the apartment
([model.md](model.md)) and kept honest by the sensors that do exist. The estimation they're built on
is in [control.md](control.md), and how far the house trusts each signal is in
[sensing.md](sensing.md).*

About 13 °C is where the inside of a double-glazed window sits on a 0 °C night with the room at
21 °C. The thermostat reads 21, the sofa by that window feels colder than 21, and nothing in the
apartment measures what it feels like on the sofa, and nothing has to. The glass temperature follows from
the window's U-value and the two air temperatures, how much of the view from the sofa is glass
follows from the geometry, and the rest is arithmetic. A number worked out like that, at a spot with
no hardware, and checked against the sensors that do exist, is a virtual sensor.

From the controls side it's an observer. A model predicts what a sensor would read, the real sensors
nearby say how wrong the model is right now, and the estimate is the prediction plus a correction,

```math
\hat{x} = x_{\text{model}} + K\,(y - \hat{y})
```

with $`y`$ the real readings, $`\hat{y}`$ what the model expected them to be and $`K`$ how much to
believe them over the model. The asleep filter already works this way. Every virtual sensor carries
an uncertainty alongside its value, and the house trusts it about as far as that says.

## The ones worth having

| Virtual sensor | Worked out from | For |
|---|---|---|
| Lux at each seat | the measured lamp table, daylight from the window sensors and the geometry, corrected by the nearest VEML7700 | the light at the seat that's taken ([model.md](model.md)) |
| Temperature where the node isn't: by the window, near the floor, up under a tall ceiling | the room's own SHT40, the heat model and the layering the CFD and the high and low sensors show | the planner, and a stand-in when a node dies |
| Feels-like temperature at each seat | air temperature, surface temperatures and how much of each surface the seat sees | a comfort target that isn't the thermostat's corner |
| Inside of the glass, and whether it's below the dew point | the U-value, both temperatures, the blind's position and that room's own humidity, since every room has an SHT40 | opening a shade a crack before water collects ([blinds.md](blinds.md)) |
| Heat the heating delivers | supply air temperature from the vent probe times the measured vent flow | $`Q_{\text{heat}}`$ in watts for the heat model ([climate.md](climate.md)) |
| CO2 in a room without an SCD41 | a mass balance with the measured air change rate and who's in there | stale air where there's no sensor |
| Sun on each window and each piece of furniture | the geometry, pvlib and the window light sensors | the blinds, and the heat model's $`S`$ |
| Draught at a seat | the CFD runs for each mode, looked up for the current one ([airflow.md](airflow.md)) | where the reading chair goes |

## Feels like, at the sofa

This is the one I'm most curious about. The inside surface of the glass sits below the room by the
fraction of the window's resistance that's the thin layer of still air on its inside face, about
0.13 m²K/W:

```math
T_{\text{glass}} = T - R_{si}\,U\,(T - T_{\text{out}})
```

With $`U`$ at 2.8 W/m²K, 21 °C inside and 0 °C out, that's $`21 - 0.13 \times 2.8 \times 21 \approx 13.4`$ °C.
What a person feels is the operative temperature, which at low air speed is about the average of the
air temperature and the mean radiant temperature, the surfaces around them weighted by how much of
their view each one fills:

```math
T_{mr} \approx \sum_i F_i\,T_i, \qquad T_{op} \approx \tfrac{1}{2}\left(T_{\text{air}} + T_{mr}\right)
```

If the window fills a fifth of the view from the sofa and everything else is at 21 °C,
$`T_{mr} \approx 0.8 \times 21 + 0.2 \times 13.4 = 19.5`$ °C and the sofa feels like about 20.2 °C,
close to a degree under what the thermostat reads. The view factors $`F_i`$ come straight out of the
geometry file by casting rays from each seat, and a closed cellular shade swaps the 13 °C glass for
a fabric face much nearer the room. So the planner can aim at the feels-like temperature at the seat
the radar says is taken, which is the number I care about.

## Keeping them honest

A virtual sensor nobody checks is a guess with a decimal point, so each one gets checked two ways:

- A roaming node, a battery XIAO with an SHT40 and a VEML7700, left at one spot for a few days and
  then moved on, so every virtual sensor gets its own stretch of real readings to be compared with
- One real sensor at a time held out of the fit, so the model has to predict a reading it never saw

The difference becomes the uncertainty each one reports. They also fill in when a real sensor
drops out: if the bedroom node goes quiet, the heat model's estimate for the bedroom carries on with
a wider error bar instead of the bedroom just going blank.

## What I'd like to build next

- The glass temperature and the condensation check first, because they only need the outdoor
  temperature, a room node and a U-value
- The roaming node, since every other one here needs it
- Lux at each seat, once the lamp table's been measured
- The feels-like temperature, once the geometry file and the heat model exist

## References

- [CBE Thermal Comfort Tool](https://comfort.cbe.berkeley.edu/): operative and mean radiant temperature, worked through for ASHRAE 55
- The asleep filter in [control.md](control.md), the same idea on a different state
