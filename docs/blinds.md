# The blinds

*Level 2. Status: design. Motorised blinds I build, one window first: what kind of blind, what
drives it, what the board decides for itself and what Home Assistant asks for. Why they move when
they do is in [climate.md](climate.md).*

The blind matters more than the motor. A closed blind only keeps heat in if it traps a layer of
still air against the glass, and the DOE's 40% or more off the heat lost through a window is for
cellular shades fitted tight. A roller blind or a venetian blind with gaps down the sides lets the
cold air behind it pour out of the bottom and does a lot less. So the plan is cellular shades,
mounted inside the frame, sized to it closely, with side channels if the gaps are bad.

## What drives it

Cellular shades come with a few ways to lift them, and the one to buy is a continuous cord loop. The
loop runs a clutch in the headrail, and the clutch holds the shade wherever it stops, so a motor
turning a pulley on that loop is all it takes. That's the same trick people use on roller blinds
with bead chains, the headrail stays as it came, and nothing gets cut.

The motor I'd use is a NEMA 17 stepper on a TMC2209, the same pair that's in most 3D printers. It's
quiet in stealthChop, which matters for something running at seven in the morning a few metres from
the bed, and since the clutch holds the shade the driver can switch the motor off once it's stopped,
so it sits silent and cold all day. The cheap 28BYJ-48 geared steppers turn up in a lot of blind
projects, and they work for light roller blinds, but they're slow and weak.

How strong it needs to be I'd measure before buying anything. A luggage scale on the cord loop gives
the pull force $`F`$ while lifting, and the torque at a pulley of radius $`r`$ is

```math
\tau = F\,r
```

so a pull of 20 N on a 15 mm pulley needs 0.3 N·m. A NEMA 17 handles that, and a 28BYJ-48 wouldn't
get close. Twenty newtons is an example and the scale gets the real one.

## What the board decides

Everything about limits lives on the board, and Home Assistant only says where to go
([control.md](control.md) has the same rule for any motor). The node is a XIAO ESP32-C6, like every
other node ([esp32.md](esp32.md)), with the TMC2209 on step and direction. ESPHome's `a4988` stepper
platform drives it that way, and the TMC2209's own StallGuard needs a UART component from the
community, which I'd test before counting on it.

- Position is counted in steps from a home at the top, and the blind shows up in Home Assistant
  as a cover with a position from 0 to 100
- Home is a switch at fully open, either a microswitch or a hall sensor and a magnet on the cord.
  Every full open re-homes, so a skipped step never builds up
- Without Home Assistant the node closes at sunset by its own clock and opens at the wake time
  it was last told, the way the path light falls back to its own clock
- A button on the box opens or closes it by hand, which goes to the gate as me at priority 2
- The light sensor for that window sits in the same box looking out, so the blind node is the
  `window-light` for its side of the apartment

Power is a 12 V supply per window, with a small step-down for the XIAO.

## Fitting it in an apartment

The headrail stays in the brackets it came with, and the motor box clips to the frame or sits on
the sill, so there are no holes beyond the ones the blind needed anyway. The box is a print, with a
clear window for the light sensor. The sizes come from the scan and the laser measure
([model.md](model.md)), and I'd order one shade, build one drive and live with it for a few weeks
before doing the rest of the windows.

## Where it stops holding

A tight shade on a cold night keeps the room's warm air off the glass, so the glass gets colder
than it would with the blind open. If the room is humid, that's where water condenses, on the glass
and the frame behind the shade where nobody sees it. The room node's SHT40 gives the dew point, and
a probe on the glass would give the other half of the sum, so the planner can open a shade a crack
when the glass gets near the dew point.
