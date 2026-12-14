#!/usr/bin/env python3
"""What the room does to the bass, worked out from its shape: which spots the sub can go, and which
of them gives every seat the most even bass. Needs numpy (pip install numpy).

  python tools/room_bass.py spots            the best places for the sub, and how today's compares
  python tools/room_bass.py curve            the predicted bass at every seat, sub where it is
  python tools/room_bass.py against NAME     the same next to a measurement (tools/sound_check.py),
                                             for the spots named like the seats

  --room FILE   the room (sound/room.toml in the house folder, made from the 3D model's numbers)
  --cell M      the grid, 0.1 m by default. 0.15 is a lot faster and fine for a first look

The room is a list of spaces, each a floor outline with a floor and a ceiling height, and wherever
two touch the air goes through, so an alcove, a step in the ceiling or an open doorway is just
another space. Solids are boxes the air can't get into, like a kitchen island or a wardrobe. Metres,
and any corner as zero:

  absorb = 0.1                 # how much of the sound the walls take, from 0 to 1. A guess until
                               # `against` says better
  [[space]]
  outline = [[0, 0], [5.2, 0], [5.2, 4.1], [0, 4.1]]
  ceiling = 2.7                # floor = 0 unless you say

  [[solid]]
  from = [4.6, 0, 0]
  to = [5.2, 2, 2.2]

  [sub]
  at = [0.4, 0.5, 0.2]
  [seats]
  couch-left = [2.0, 3.2, 1.1]
  couch-right = [3.0, 3.2, 1.1]

It steps the wave equation through the air on a grid (finite differences). Bass goes the same from
the sub to the seat as from the seat to the sub, so one run with the sound coming out of a seat
gives that seat's bass for every place the sub could stand.
"""
import argparse
import pathlib
import sys
import tomllib

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

C = 343.0
FROM, TO = 25.0, 120.0      # the sub's part, in Hz
FREQS = np.geomspace(FROM, TO, 96)


def inside(outline, x, y):
    """Which points are inside a polygon (even-odd)"""
    hit = np.zeros(np.broadcast(x, y).shape, bool)
    points = np.asarray(outline, float)
    for (x1, y1), (x2, y2) in zip(points, np.roll(points, -1, 0)):
        if y1 != y2:
            hit ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
    return hit


class Room:
    """The air in a room, as a grid of cells"""

    def __init__(self, spec, cell=0.1):
        corners = np.array([p for s in spec["space"] for p in s["outline"]], float)
        self.h = cell
        self.low = np.array([*corners.min(0), min(s.get("floor", 0) for s in spec["space"])])
        high = np.array([*corners.max(0), max(s["ceiling"] for s in spec["space"])])
        self.n = np.maximum(1, np.round((high - self.low) / cell).astype(int))
        x, y, z = (self.low[i] + (np.arange(self.n[i]) + 0.5) * cell for i in range(3))
        x, y, z = x[:, None, None], y[None, :, None], z[None, None, :]
        air = np.zeros(self.n, bool)
        for s in spec["space"]:
            air |= inside(s["outline"], x, y) & (z > s.get("floor", 0)) & (z < s["ceiling"])
        for s in spec.get("solid", []):
            a, b = np.minimum(s["from"], s["to"]), np.maximum(s["from"], s["to"])
            air &= ~((x > a[0]) & (x < b[0]) & (y > a[1]) & (y < b[1]) & (z > a[2]) & (z < b[2]))
        self.air = air
        self.absorb = spec.get("absorb", 0.1)

    def cell(self, at):
        i = tuple(np.clip(((np.asarray(at, float) - self.low) / self.h).astype(int), 0, self.n - 1))
        if not self.air[i]:
            raise SystemExit(f"{list(at)} isn't in the room's air (inside a wall or a solid?)")
        return i

    def run(self, source, seconds=1.2, level=None):
        """Sound out of one cell, and what it does in every cell at one height: the frequency
        response there at FREQS, as (x, y, frequency). In the open air it'd be flat, the way a sub
        is meant to be, so everything that isn't flat is the room"""
        courant = 1 / np.sqrt(3) * 0.999
        dt = courant * self.h / C
        steps = int(seconds / dt)
        air = np.pad(self.air, 1).astype(float)
        around = sum(np.roll(air, s, a) for a in range(3) for s in (1, -1)) * air
        root = np.sqrt(1 - self.absorb)
        loss = courant * (1 - root) / (1 + root) * (6 - around) / 2 * air
        keep, new = 1 - loss, air / (1 + loss)
        now, past = np.zeros_like(air), np.zeros_like(air)
        at = tuple(i + 1 for i in source)
        # a pulse with everything the sub plays in it and next to nothing the grid can't carry
        wide = 1 / (2 * np.pi * TO)
        t = np.arange(steps) * dt
        pulse = np.exp(-0.5 * ((t - 5 * wide) / wide) ** 2)
        pulse = pulse - np.interp(t, t + 4 * wide, pulse, left=0)   # nothing at 0 Hz, or it sits there
        every = max(1, int(1 / (TO * 8) / dt))
        row = level if level is not None else 0
        kept = np.zeros((steps // every + 1, *self.n[:2]), "float32")
        for s in range(steps):
            near = (now[2:, 1:-1, 1:-1] + now[:-2, 1:-1, 1:-1] + now[1:-1, 2:, 1:-1] + now[1:-1, :-2, 1:-1]
                    + now[1:-1, 1:-1, 2:] + now[1:-1, 1:-1, :-2])
            i = (slice(1, -1),) * 3
            past[i] = new[i] * (2 * now[i] + courant ** 2 * (near - around[i] * now[i]) - keep[i] * past[i])
            past[at] += new[at] * pulse[s]
            now, past = past, now
            if s % every == 0:
                kept[s // every] = now[1:-1, 1:-1, row + 1]
        # the tail that hasn't died yet goes out gently, so the end of the run isn't a click
        fade = np.ones(len(kept))
        last = len(kept) // 5
        fade[-last:] = 0.5 + 0.5 * np.cos(np.pi * np.arange(last) / last)
        turn = np.exp(-2j * np.pi * FREQS[:, None] * (np.arange(len(kept)) * every * dt)[None])
        got = np.tensordot(turn * fade, kept, (1, 0)) * every
        sent = np.exp(-2j * np.pi * FREQS[:, None] * t[None]) @ pulse
        return np.moveaxis(np.abs(got / sent[:, None, None]), 0, -1)


def unevenness(db):
    """How far the bass strays from its own average, over every seat and frequency together, so a
    seat that gets less bass than the next one counts as well as a hole at 60 Hz. db is (seat,
    ..., frequency), the answer is in dB, and lower is better"""
    middle = db.mean((0, -1), keepdims=True)
    return np.sqrt(((db - middle) ** 2).mean((0, -1)))


def smooth(power):
    """A sixth of an octave, about what you hear"""
    wide = 1 / 6 / np.log2(FREQS[1] / FREQS[0])
    k = np.arange(-int(wide) - 1, int(wide) + 2)
    k = np.exp(-0.5 * (k / (wide / 2.355)) ** 2)
    weight = np.convolve(np.ones(len(FREQS)), k, "same")
    return np.apply_along_axis(lambda p: np.convolve(p, k, "same") / weight, -1, power)


def seats_to_floor(room, spec):
    """Each seat's bass from a sub anywhere on the floor, in dB: (seat, x, y, frequency)"""
    row = room.cell(spec["sub"]["at"])[2]
    return 10 * np.log10(np.stack([smooth(room.run(room.cell(at), level=row) ** 2)
                                   for at in spec["seats"].values()]) + 1e-20), row


def by_the_wall(room, row, reach=0.5):
    """Where a sub could stand: on the floor, with a wall or something solid behind it"""
    free = room.air[:, :, row]
    reach = max(1, round(reach / room.h))
    padded = np.pad(free, reach)
    open_around = np.ones_like(free)
    for a in (0, 1):
        for s in (-reach, reach):
            open_around &= np.roll(padded, s, a)[reach:-reach, reach:-reach]
    # and not right in the wall, since the box has a size of its own
    fits = free.copy()
    half = max(1, round(0.2 / room.h))
    padded = np.pad(free, half)
    for dx in range(-half, half + 1):
        for dy in range(-half, half + 1):
            fits &= np.roll(padded, (dx, dy), (0, 1))[half:-half, half:-half]
    return fits & ~open_around


def best(room, spec, how_many=5, apart=0.7):
    db, row = seats_to_floor(room, spec)
    score = unevenness(db)
    here = room.cell(spec["sub"]["at"])
    allowed = np.where(by_the_wall(room, row), score, np.inf)
    out = []
    while len(out) < how_many and np.isfinite(allowed).any():
        i, j = np.unravel_index(np.argmin(allowed), allowed.shape)
        out.append((room.low[0] + (i + 0.5) * room.h, room.low[1] + (j + 0.5) * room.h, float(score[i, j])))
        x, y = np.ogrid[:score.shape[0], :score.shape[1]]
        allowed = np.where((x - i) ** 2 + (y - j) ** 2 < (apart / room.h) ** 2, np.inf, allowed)
    return out, float(score[here[0], here[1]]), db[:, here[0], here[1]]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["spots", "curve", "against"])
    p.add_argument("name", nargs="?")
    p.add_argument("--room")
    p.add_argument("--cell", type=float, default=0.1)
    args = p.parse_args()
    if args.what == "against" and not args.name:
        p.error("against needs a measurement's name")
    if args.room:
        path = pathlib.Path(args.room)
    else:
        import house
        path = house.file("sound") / "room.toml"
    if not path.exists():
        raise SystemExit(f"no {path}, the top of this file says what goes in it")
    spec = tomllib.loads(path.read_text(encoding="utf-8"))
    room = Room(spec, args.cell)
    if args.what == "spots":
        places, now, _ = best(room, spec)
        print(f"  where it is now   {now:4.1f} dB from even")
        for x, y, off in places:
            print(f"  x {x:4.1f}  y {y:4.1f} m   {off:4.1f}")
        return
    db, _ = seats_to_floor(room, spec)
    here = room.cell(spec["sub"]["at"])
    told = dict(zip(spec["seats"], db[:, here[0], here[1]]))
    heard = {}
    if args.what == "against":
        import sound_check
        for spot, one in sound_check.load(args.name).items():
            if spot in told:
                ir = np.load(sound_check.folder(args.name) / f"{spot}.npz")["LFE"]
                f, level = sound_check.response(ir)
                heard[spot] = 10 * np.log10(smooth(10 ** (np.interp(FREQS, f, level) / 10)))
        if not heard:
            raise SystemExit("none of its spots is named like a seat in the room file")
    marks = [int(np.argmin(abs(FREQS - f))) for f in (25, 32, 40, 50, 63, 80, 100, 120)]
    print("  Hz              " + "".join(f"{FREQS[i]:6.0f}" for i in marks))
    for seat, line in told.items():
        print(f"  {seat:14s}  " + "".join(f"{v:6.1f}" for v in (line - line.mean())[marks]))
        if seat in heard:
            got = heard[seat] - heard[seat].mean()
            print("    measured      " + "".join(f"{v:6.1f}" for v in got[marks]))
            print(f"    they agree to {np.sqrt(np.mean((line - line.mean() - got) ** 2)):.1f} dB, "
                  f"correlation {np.corrcoef(line, got)[0, 1]:.2f}")


if __name__ == "__main__":
    main()
