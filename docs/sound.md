# Tuning the soundbar to the room

*Level 3. Status: the tools are written and pass on made-up rooms, and no real room has been through
them yet. Measuring a soundbar from the couch with a microphone, working out what to change on it,
and predicting where the sub should stand from the 3D model ([model.md](model.md)).*

Play a test tone through the rear left speaker of a soundbar in its default surround mode and it
comes out of a few of the others as well, because spreading sound around is what that mode is for.
Measure the rears like that and the number is mostly the fronts. So before anything else the bar goes
on SUR OFF with its sound mode off, or whatever it calls the two settings that process the sound, and
it stays there for the whole session.

Some TVs do this job themselves, with the microphone in their remote. Mine doesn't have the feature
in its software for my bar, and I'd rather see the measurement anyway.

## What gets measured

The TV plays an exponential sweep, 20 Hz to 20 kHz in 5 seconds, out of one speaker after another as
5.1 PCM, and a microphone where my head goes records the lot. Dividing the sweep back out of the
recording (Farina's method) leaves each speaker's impulse response in the room, and three numbers
come straight from it:

| Number | Where it's read | What it's for |
|---|---|---|
| Level | 500 to 2000 Hz, 30 to 80 Hz for the sub | the bar's level menu |
| Arrival, against the front left | the peak of the impulse response | how far each one is, a foot and a bit per millisecond |
| Over the noise | the quiet before the first sweep | whether to believe the other two, 10 dB at least |

The TV and the microphone each run on their own clock, and 100 parts per million between them is 4 ms
by the end of a 49 second run, which is more than a metre of fake distance. The front left plays
twice, first and last, and the repeat gives the drift to take out. It catches a second problem for
free, because a USB microphone with automatic gain changes its mind halfway through, and then the two
front lefts don't match.

The targets are plain. The center and the rears come up to the average of the two fronts, left and
right match, and the sub sits 10 dB over them in its own band, since Dolby's LFE channel is meant to
play 10 dB hotter than the rest. Anything within 1.5 dB gets left alone, because moving the microphone
by a hand's width moves the number about that much. The fix goes in on the bar itself, which applies
it after its own decoding, so I'd expect a level set this way to hold for Atmos too.

```bash
tools/tv-soundcheck.sh                           # build the app on the Hub, once
python tools/tv.py install-soundcheck            # onto the TV
python tools/sound_check.py mics                 # find the microphone's number
python tools/sound_check.py check --mic 27       # the whole path, silent
python tools/sound_check.py measure before couch-left --mic 27
python tools/sound_check.py measure before couch-right --mic 27
python tools/sound_check.py levels before        # what to change
python tools/sound_check.py measure after couch-left --mic 27
python tools/sound_check.py compare before after # did it
```

The bar's level steps aren't documented in dB, so the first change is also how I find out what a step
is worth. The app has no network permission, never plays louder than -12 dB below full scale, and can
only be started over ADB.

## The microphone

Any microphone is fine for matching the rears and the center to the fronts, since it's the same
microphone and the same band every time and most of what it gets wrong cancels out. The sub gets read
in a band of its own, and a podcast microphone often rolls off down there by design, so without a
calibration file (`--cal`) the tool reports the sub and refuses to judge it.

One calibrated microphone moved between seats gives the same averages as an array, only slower,
because the room holds still. Several at once earn their money when something moves between
measurements, like a sub being dragged along a wall.

## The height speakers

Plain PCM from the TV stops at six channels, so the app can't reach the height speakers. An Atmos test
file can, with noise going round one speaker at a time, and
`python tools/sound_check.py listen 120 --mic 27` prints the level of every steady stretch while one
plays. The fronts are in the same file, so the heights get compared with those.

## The sub and the shape of the room

Below 150 Hz or so a room plays along. In a plain box the frequencies it rings at are

```math
f = \frac{c}{2}\sqrt{\left(\frac{n_x}{L_x}\right)^2 + \left(\frac{n_y}{L_y}\right)^2 + \left(\frac{n_z}{L_z}\right)^2}
```

which for 5 by 4 by 2.5 m starts at 34, 43 and 55 Hz. Every one of them has spots where it's loud and
spots where it's gone, and a hole at the couch can't be turned up, because the extra goes into the
same cancellation. Moving the sub is what fixes it.

An apartment isn't a box. There's an open kitchen, a hallway and a ceiling that steps, and the formula
has nothing to say about any of them, which is where the scan comes in. `tools/room_bass.py` takes the
room as floor outlines with ceiling heights, fills it with 10 cm cells of air and steps the wave
equation through them. Bass travels the same from the sub to the seat as from the seat to the sub, so
one run with the sound coming out of a seat gives that seat's bass for every place the sub could
stand, all at once. An L-shaped 81 m² test room with two seats takes 51 seconds on a
laptop, or 8 with 15 cm cells, and both grids picked the same stretch of wall.

```bash
python tools/room_bass.py spots            # the five best places, and how today's compares
python tools/room_bass.py against before   # the prediction next to the measurement
```

The second one is there so the first can be believed. The walls' absorption is one number for the
whole room and it starts as a guess, a couch isn't in the model as anything more than a box, and the
sub is assumed to be flat, which a small one isn't at 30 Hz. If the prediction and the measurement
don't have their peaks and holes in the same places, the spots it suggests are worth nothing and the
tape measure comes out again. Dimensions matter more here than they look, because a room 5 cm off in
5 m moves its modes 1%, which is nothing, and a doorway left out moves them somewhere else entirely.

Higher up it stops working. At 1 kHz a wave is 34 cm and the answer depends on where the cushions are,
so everything above the bass stays with the microphone.

## What I'd like to build next

- The levels set by the house instead of by remote, over the same HDMI line the TV uses to turn the
  bar's volume, with an ESP32 listening first to learn what the bar says when a setting changes
- Where the ceiling bounce from the height speakers lands, which is only geometry once the model has
  the ceiling height and the couch
- The room's absorption fitted from how fast the measured bass dies away, instead of guessed

## References

- [Farina, Simultaneous measurement of impulse response and distortion with a swept-sine technique (AES, 2000)](https://aes2.org/publications/elibrary-page/?id=10211)
- [Hisense AX5140Q manual](https://partners.gorenje.com/fts/GetDigitDoc.aspx?sifra=20016768&jezik=en&tipVsebine=1&docName=hisense+ax5140q+um_en.pdf): the level menu (sub, center, front height, rear, rear height, balance) and the surround modes
