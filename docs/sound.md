# Tuning the soundbar to the room

*Level 3. Status: the tools are written and pass on made-up rooms, and no real room has been through
them yet.*

Before anything else the bar goes on SUR OFF with its sound mode off, or whatever it calls the two
settings that process the sound, and stays there for the whole session. Its default surround mode
spreads sound over several speakers, so measure the rears in that and the number is mostly the fronts.

## What gets measured

The TV plays an exponential sweep, 20 Hz to 20 kHz in 5 seconds, out of one speaker after another as
5.1 PCM, and a microphone where my head goes records the lot. Dividing the sweep back out
([Farina's method](https://aes2.org/publications/elibrary-page/?id=10211)) leaves each speaker's
impulse response in the room:

| Number | Where it's read | What it's for |
|---|---|---|
| Level | 500 to 2000 Hz, 30 to 80 Hz for the sub | the bar's level menu |
| Arrival, against the front left | the peak of the impulse response | how far each one is, a foot and a bit per millisecond |
| Over the noise | the quiet before the first sweep | whether to believe the other two, 10 dB at least |

The front left plays first and last, so the drift between the TV's clock and the microphone's can be
taken out. If the two don't match, the microphone has automatic gain.

The center and the rears come up to the average of the two fronts, and the sub sits 10 dB over them in
its own band, like Dolby's LFE channel. Anything within 1.5 dB gets left alone, because moving the
microphone by a hand's width moves the number about that much. Any microphone does for the rears and
the center, but the tool won't judge the sub without a calibration file (`--cal`).

```bash
tools/tv-soundcheck.sh                           # build the app on the Hub, once
python tools/tv.py install-soundcheck            # onto the TV
python tools/sound_check.py mics                 # find the microphone's number
python tools/sound_check.py check --mic 27       # the whole path, silent
python tools/sound_check.py measure before couch-left --mic 27
python tools/sound_check.py levels before        # what to change
python tools/sound_check.py measure after couch-left --mic 27
python tools/sound_check.py compare before after # did it
```

Plain PCM from the TV stops at six channels, so the height speakers take an Atmos test file with noise
going round one speaker at a time, and `python tools/sound_check.py listen 120 --mic 27` prints the
level of every steady stretch.

## The sub and the shape of the room

Below 150 Hz or so a room plays along. In a plain box the frequencies it rings at are

```math
f = \frac{c}{2}\sqrt{\left(\frac{n_x}{L_x}\right)^2 + \left(\frac{n_y}{L_y}\right)^2 + \left(\frac{n_z}{L_z}\right)^2}
```

which for 5 by 4 by 2.5 m starts at 34, 43 and 55 Hz. A hole at the couch can't be turned up, because
the extra goes into the same cancellation, so the sub has to move. `tools/room_bass.py` takes the real
room as floor outlines with ceiling heights, fills it with 10 cm cells of air and steps the wave
equation through them. Bass travels the same both ways, so one run with the sound coming out of a seat
gives that seat's bass for every place the sub could stand.

```bash
python tools/room_bass.py spots            # the five best places, and how today's compares
python tools/room_bass.py against before   # the prediction next to the measurement
```

The walls' absorption is a guess and the sub is assumed to be flat, so if the prediction and the
measurement don't have their peaks and holes in the same places, the spots it suggests are worth
nothing. A doorway left out does far more damage than a wall that's 5 cm off.
