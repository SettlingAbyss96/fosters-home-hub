#!/usr/bin/env python3
"""Measures the soundbar from where you sit: the TV plays a sweep out of one speaker after another
(tv/soundcheck), a microphone on this computer records them, and this works out how loud, how late
and how even each one is. Needs numpy, and sounddevice for the recording (pip install both).

  python tools/sound_check.py mics                  the microphones, with their numbers
  python tools/sound_check.py check                 the whole path with the sound at zero: is the TV
                                                    sending six channels, and does it keep up
  python tools/sound_check.py measure NAME SPOT     sweep every speaker, recorded at one spot
                                                    (measure before couch-left). It asks first,
                                                    because it's loud enough to hear next door
  python tools/sound_check.py levels NAME           what to change on the bar, over every spot
  python tools/sound_check.py compare NAME NAME     what changed between two
  python tools/sound_check.py listen SECONDS        for sounds the app can't send, like the height
                                                    speakers in an Atmos test file: play one, and
                                                    this prints the level of every steady stretch

  --mic N     the microphone's number (it remembers nothing, so give it every time)
  --cal FILE  the microphone's calibration file. Without one the bass isn't judged
  --level DB  how loud, in dB below full scale (-30, and the app never goes over -12)
  --yes       don't ask

Before a run: the bar's surround on SUR OFF and its sound mode off, or it spreads every sweep over
speakers it wasn't meant for, and its volume where you'd watch a film. The measurements go in sound/
in the house folder, as each speaker's impulse response, and the recording itself isn't kept since
it's a recording of your living room.
"""
import argparse
import datetime
import json
import pathlib
import sys
import time
import uuid

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

RATE = 48000
LOW, HIGH = 20.0, 20000.0
ORDER = ["FL", "FR", "C", "LFE", "SL", "SR", "FL"]   # the first one again, for the clock and as a check
SAYS = {"FL": "front left", "FR": "front right", "C": "center", "LFE": "sub", "SL": "rear left",
        "SR": "rear right"}
SECONDS, GAP, LEAD = 5.0, 2.0, 3.0
BEFORE, AFTER = 0.02, 0.8          # how much of each impulse response is kept, in seconds
MID, BASS = (500, 2000), (30, 80)  # where a speaker and the sub get their level from
ENOUGH = 10                        # dB over the room's own noise before a level counts
APP = "home.hub.soundcheck"


def sweep(seconds=SECONDS):
    """The same sweep as tv/soundcheck's Sweep.java, sample for sample"""
    n = round(seconds * RATE)
    i = np.arange(n)
    k = np.log(HIGH / LOW)
    x = np.sin(2 * np.pi * LOW * seconds / k * (np.exp(k * i / n) - 1))
    fade, tail = RATE // 20, RATE // 100
    x[:fade] *= 0.5 - 0.5 * np.cos(np.pi * i[:fade] / fade)
    x[n - tail:] *= (0.5 - 0.5 * np.cos(np.pi * i[:tail] / tail))[::-1]
    return x


def undo(recording, played):
    """The recording with the sweep divided out, so each one becomes the impulse response of its
    speaker and the room, starting where the sweep started"""
    n = 1 << int(np.ceil(np.log2(len(recording) + len(played))))
    x = np.fft.rfft(played, n)
    power = np.abs(x) ** 2
    f = np.fft.rfftfreq(n, 1 / RATE)
    inside = (f > LOW) & (f < HIGH)
    floor = np.where(inside, 1e-4, 1.0) * np.median(power[inside])
    return np.fft.irfft(np.fft.rfft(recording, n) * np.conj(x) / (power + floor), n)[:len(recording)]


def find(ir, count, period):
    """Where the first sweep landed. The TV starts when it feels like it, but after that the spacing
    is exact, so it's the start where all of them together line up best"""
    block = RATE // 200   # 5 ms
    loud = (ir[:len(ir) // block * block].reshape(-1, block) ** 2).sum(1)
    step = round(period * RATE / block)
    starts = len(loud) - step * (count - 1)
    if starts <= 0:
        raise ValueError("the recording is shorter than the sweeps")
    # each one capped at a few times the middle one, or a single loud speaker decides alone
    peaks = np.stack([loud[k * step:k * step + starts] for k in range(count)])
    cap = 4 * np.median(peaks.max(1))
    return int(np.argmax(np.minimum(peaks, cap).sum(0))) * block


def response(ir, cal=None):
    """Frequencies and dB of one impulse response"""
    n = 1 << 16
    f = np.fft.rfftfreq(n, 1 / RATE)
    db = 20 * np.log10(np.abs(np.fft.rfft(ir, n)) + 1e-12)
    if cal is not None:
        db = db - np.interp(f, cal[0], cal[1])
    return f, db


def band(f, db, low, high):
    """The level over a band, every octave counting the same"""
    at = np.geomspace(low, high, 200)
    return float(10 * np.log10(np.mean(10 ** (np.interp(at, f, db) / 10))))


def read_cal(path):
    """A calibration file as the makers send them: a frequency and dB on each line"""
    rows = []
    for line in pathlib.Path(path).read_text(errors="replace").splitlines():
        parts = line.replace(",", " ").replace(";", " ").split()
        try:
            rows.append((float(parts[0]), float(parts[1])))
        except (ValueError, IndexError):
            continue
    if len(rows) < 5:
        raise SystemExit(f"nothing that looks like a calibration in {path}")
    f, db = np.array(sorted(rows)).T
    return f, db


def analyze(recording, order=ORDER, seconds=SECONDS, gap=GAP, cal=None):
    """Every speaker's impulse response, level, arrival and how far over the noise it was"""
    ir = undo(np.asarray(recording, float), sweep(seconds))
    period = seconds + gap
    start = find(ir, len(order), period)
    before, after = round(BEFORE * RATE), round(AFTER * RATE)
    pieces, arrivals = [], []
    for k in range(len(order)):
        middle = start + round(k * period * RATE)
        near = ir[max(0, middle - before):middle + round(0.1 * RATE)]
        peak = int(np.argmax(np.abs(near))) + max(0, middle - before)
        arrivals.append((peak - k * period * RATE) / RATE)
        cut = np.zeros(before + after)
        a = max(0, peak - before)
        got = ir[a:peak + after]
        cut[:len(got)] = got
        pieces.append(cut)
    # the quiet from before the first sweep, well clear of the distortion that lands just ahead of it
    end = start - round(1.5 * RATE)
    if end < before + after:
        raise ValueError("no quiet before the first sweep, start the recording earlier")
    noise = response(ir[end - before - after:end], cal)
    # the TV and the microphone run on their own clocks, and the repeat of the first speaker says by
    # how much, as long as it's the same speaker
    drift = 0.0
    if order[-1] == order[0] and len(order) > 1:
        drift = (arrivals[-1] - arrivals[0]) / (len(order) - 1)
    out = {}
    for k, name in enumerate(order):
        f, db = response(pieces[k], cal)
        where = BASS if name == "LFE" else MID
        level = band(f, db, *where)
        one = {"ir": pieces[k], "level": level, "over_noise": level - band(*noise, *where),
               "ms": 1000 * (arrivals[k] - arrivals[0] - k * drift)}
        if name in out:
            out[name]["repeat"] = level - out[name]["level"]
        else:
            out[name] = one
    return out


def advice(spots, calibrated):
    """What to turn on the bar, from the speakers' levels at every spot (a list of {name: {level,
    over_noise}}). The rears and the center to the fronts, and the sub 10 dB over them, which is
    where Dolby's own setup puts the LFE"""
    level = {}
    for name in SAYS:
        heard = [s[name]["level"] for s in spots if name in s and s[name]["over_noise"] >= ENOUGH]
        if len(heard) == len(spots):
            level[name] = 10 * np.log10(np.mean(10 ** (np.array(heard) / 10)))
    if "FL" not in level or "FR" not in level:
        return level, ["the fronts weren't heard over the room's noise, so there's nothing to compare to"]
    front = (level["FL"] + level["FR"]) / 2
    lines = []

    def say(what, off):
        if abs(off) < 1.5:   # moving the microphone a hand moves it about that much
            lines.append(f"{what}: leave it ({off:+.1f} dB)")
        else:
            lines.append(f"{what}: {'up' if off > 0 else 'down'} about {abs(off):.0f} dB")
    say("L/R balance, right side", level["FL"] - level["FR"])
    if "C" in level:
        say("C (center)", front - level["C"])
    if "SL" in level and "SR" in level:
        say("RS (rear)", front - (level["SL"] + level["SR"]) / 2)
        if abs(level["SL"] - level["SR"]) >= 2:
            near = "left" if level["SL"] > level["SR"] else "right"
            lines.append(f"the rear {near} is {abs(level['SL'] - level['SR']):.0f} dB the louder of the two, and the "
                         "bar moves them together, so that one wants to be further away or turned off axis")
    if "LFE" in level:
        if calibrated:
            say("Sub", front + 10 - level["LFE"])
        else:
            lines.append("Sub: not judged, the microphone has no calibration and can't be trusted down there")
    for name in SAYS:
        if name not in level:
            lines.append(f"the {SAYS[name]} wasn't heard over the room's noise everywhere")
    return level, lines


def stretches(sound, cal=None):
    """The steady parts of a recording, as (from, to, dB): for pink noise going round the speakers"""
    n = RATE // 4
    f = np.fft.rfftfreq(n, 1 / RATE)
    use = (f >= MID[0]) & (f <= MID[1])
    fix = 0 if cal is None else np.interp(f, cal[0], cal[1])
    blocks = np.asarray(sound, float)[:len(sound) // n * n].reshape(-1, n) * np.hanning(n)
    power = np.abs(np.fft.rfft(blocks, axis=1)) ** 2 * 10 ** (-fix / 10)
    db = 10 * np.log10(power[:, use].mean(1) + 1e-12)
    out, a = [], 0
    for i in range(1, len(db) + 1):
        if i == len(db) or abs(db[i] - np.median(db[a:i])) > 2.5:
            if i - a >= 6:   # a second and a half, and the ends don't count
                out.append((a * 0.25, i * 0.25, float(10 * np.log10(np.mean(10 ** (db[a + 1:i - 1] / 10))))))
            a = i
    return out


# ---- the TV and the microphone

def tv(cmd):
    import tv as fire
    return fire.run(cmd)


def ready():
    """Stops when a run would go wrong: the app isn't there, the TV's asleep or something's playing"""
    if APP not in tv(f"pm list packages {APP}"):
        raise SystemExit("the sound check app isn't on the TV: tools/tv-soundcheck.sh, then "
                         "python tools/tv.py install-soundcheck")
    if "Awake" not in tv("dumpsys power | grep mWakefulness="):
        raise SystemExit("the TV's asleep, wake it first")
    if tv("dumpsys audio | grep AudioPlaybackConfiguration | grep state:started | head -3"):
        raise SystemExit("something's playing on the TV, stop it first")


def start(level, silent=False, order=ORDER):
    run_id = uuid.uuid4().hex[:8]
    tv(f"am start-foreground-service -n {APP}/.Play --es id {run_id} --es order {','.join(order)} "
       f"--es seconds {SECONDS} --es gap {GAP} --es lead {LEAD} --es level {level} --es silent {int(silent)} "
       ">/dev/null 2>&1")
    return run_id


def log(run_id):
    return tv(f"logcat -d -s SOUNDCHECK:I | grep {run_id} | tail -3")


def finished(run_id):
    """The app's own word on how it went"""
    for _ in range(10):
        said = log(run_id)
        if "failed" in said:
            raise SystemExit(f"the TV couldn't play it: {said}")
        if "done" in said:
            if "underruns=0" not in said:
                print("  the TV stuttered, so the spacing is off: do this one again")
            return said
        time.sleep(1)
    raise SystemExit("the TV never said it finished: " + (log(run_id) or "nothing in its log"))


def record(seconds, mic):
    import sounddevice as sd
    info = sd.query_devices(mic, "input")
    channels = min(2, info["max_input_channels"])
    sound = sd.rec(round(seconds * RATE), samplerate=RATE, channels=channels, device=mic, dtype="float32")
    return sound, info["name"]


def heard(sound):
    import sounddevice as sd
    sd.wait()
    sound = sound.mean(1)   # a USB microphone puts the same thing on both
    top = float(np.abs(sound).max())
    if top > 0.98:
        raise SystemExit("the microphone clipped: turn its gain down, or use a lower --level")
    if top < 1e-5:
        raise SystemExit("the microphone heard nothing at all: is it muted?")
    return sound


def folder(name):
    import house
    return house.file("sound") / name


def load(name):
    files = sorted(folder(name).glob("*.json"))
    if not files:
        raise SystemExit(f"no measurement called {name}")
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in files}


def mics():
    import sounddevice as sd
    for i, d in enumerate(sd.query_devices()):
        # Windows lists every microphone four times over, and WASAPI is the one that runs at 48 kHz
        wanted = sys.platform != "win32" or "WASAPI" in sd.query_hostapis(d["hostapi"])["name"]
        if d["max_input_channels"] and wanted:
            print(f"  {i:3d}  {d['name']}")


def check():
    ready()
    run_id = start(-30, silent=True, order=["FL", "FR"])
    time.sleep(LEAD + 2)
    threads = tv("dumpsys media.audio_flinger | grep -E 'Output thread|Standby:|HAL channel count|Output devices'")
    print(threads)
    print(finished(run_id))


def measure(args):
    cal = read_cal(args.cal) if args.cal else None
    ready()
    whole = len(ORDER) * (SECONDS + GAP)
    if not args.yes:
        print(f"{len(ORDER)} sweeps over {whole:.0f} seconds, out loud. The bar on SUR OFF, sound mode off, and quiet "
              "in the room?")
        if input("Enter to start, anything else to stop: ").strip():
            return
    sound, mic = record(whole + LEAD + 14, args.mic)
    time.sleep(1.5)
    run_id = start(args.level)
    sound = heard(sound)
    finished(run_id)
    got = analyze(sound, cal=cal)
    where = folder(args.name)
    where.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(where / f"{args.spot}.npz", rate=RATE, **{k: v["ir"].astype("float32") for k, v in got.items()})
    (where / f"{args.spot}.json").write_text(json.dumps({
        "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "mic": mic, "level": args.level,
        "cal": pathlib.Path(args.cal).name if args.cal else None,
        "speakers": {k: {a: round(b, 2) for a, b in v.items() if a != "ir"} for k, v in got.items()}}, indent=1) + "\n",
        encoding="utf-8")
    for k, v in got.items():
        weak = "" if v["over_noise"] >= ENOUGH else "   too close to the room's noise"
        print(f"  {SAYS[k]:12s} {v['level']:6.1f} dB   {v['ms']:+6.1f} ms   {v['over_noise']:4.0f} over the noise{weak}")
    if abs(got[ORDER[0]].get("repeat", 0)) > 1:
        print(f"  the {SAYS[ORDER[0]]} came out {got[ORDER[0]]['repeat']:+.1f} dB the second time, so something changed "
              "halfway (the microphone's automatic gain, usually): don't trust this one")


def levels(args):
    spots = load(args.name)
    calibrated = all(s["cal"] for s in spots.values())
    level, lines = advice([s["speakers"] for s in spots.values()], calibrated)
    print(f"{args.name}, {len(spots)} spot{'s' * (len(spots) != 1)}: {', '.join(spots)}")
    for line in lines:
        print("  " + line)


def compare(args):
    a, b = load(args.name), load(args.other)
    for spot in [s for s in a if s in b]:
        print(spot)
        one, two = a[spot]["speakers"], b[spot]["speakers"]
        for k in [k for k in one if k in two]:
            print(f"  {SAYS[k]:12s} {two[k]['level'] - one[k]['level']:+5.1f} dB")


def listen(args):
    cal = read_cal(args.cal) if args.cal else None
    sound, _ = record(args.seconds, args.mic)
    print("recording, play it now")
    for a, b, db in stretches(heard(sound), cal):
        print(f"  {a:5.1f} to {b:5.1f} s   {db:6.1f} dB")


def main():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--mic", type=int)
    shared.add_argument("--cal")
    shared.add_argument("--level", type=float, default=-30)
    shared.add_argument("--yes", action="store_true")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = p.add_subparsers(dest="what", required=True)
    for name, words in {"mics": [], "check": [], "measure": ["name", "spot"], "levels": ["name"],
                        "compare": ["name", "other"], "listen": ["seconds"]}.items():
        one = what.add_parser(name, parents=[shared])
        for w in words:
            one.add_argument(w, type=float if w == "seconds" else str)
    args = p.parse_args()
    if args.what in ("mics", "check"):
        {"mics": mics, "check": check}[args.what]()
    else:
        {"measure": measure, "levels": levels, "compare": compare, "listen": listen}[args.what](args)


if __name__ == "__main__":
    main()
