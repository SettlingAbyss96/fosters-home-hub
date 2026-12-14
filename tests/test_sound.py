"""The sound check's arithmetic (tools/sound_check.py) on a made-up room with known speakers, and the
bass prediction (tools/room_bass.py) against rooms with an answer on paper. No TV, no microphone."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import room_bass  # noqa: E402
import sound_check as sc  # noqa: E402

GAINS = {"FL": 0, "FR": 0, "C": -4, "LFE": 10, "SL": 3, "SR": -1}      # dB
DELAYS = {"FL": 10, "FR": 10, "C": 9, "LFE": 16, "SL": 14, "SR": 20}   # ms


def recording(gains=GAINS, clock=0.0, noise=1e-4, start=5.37, again=0.0):
    """What a microphone would hear: each speaker's sweep at its own level and delay, one echo, some
    hiss, and a TV whose clock runs `clock` fast"""
    x = sc.sweep()
    rng = np.random.default_rng(1)
    out = rng.normal(0, noise, round((start + 7 * 7 + 4) * sc.RATE))
    for k, name in enumerate(sc.ORDER):
        gain = gains[name] + (again if k == len(sc.ORDER) - 1 else 0)
        for echo, quieter in ((0, 1), (0.0231, 0.25)):
            at = round((start + (k * 7 + DELAYS[name] / 1000 + echo) * (1 + clock)) * sc.RATE)
            out[at:at + len(x)] += x * 0.01 * 10 ** (gain / 20) * quieter
    return out


def test_every_speaker_comes_back_at_its_own_level_and_time():
    got = sc.analyze(recording())
    for name in GAINS:
        if name != "LFE":   # its level is read lower down, so the echo adds differently
            assert got[name]["level"] - got["FL"]["level"] == pytest.approx(GAINS[name], abs=0.2)
        assert got[name]["ms"] == pytest.approx(DELAYS[name] - DELAYS["FL"], abs=0.1)
        assert got[name]["over_noise"] > 20
    assert abs(got["FL"]["repeat"]) < 0.2


def test_the_tvs_clock_running_fast_doesnt_move_the_speakers():
    got = sc.analyze(recording(clock=100e-6))   # 4 ms over the run without the repeat to fix it
    assert got["SR"]["ms"] == pytest.approx(10, abs=0.15)


def test_a_speaker_thats_off_is_under_the_noise_and_the_rest_still_line_up():
    got = sc.analyze(recording({**GAINS, "SL": -90}))
    assert got["SL"]["over_noise"] < sc.ENOUGH
    assert got["C"]["ms"] == pytest.approx(-1, abs=0.1)


def test_a_gain_that_moved_halfway_shows_in_the_repeat():
    assert sc.analyze(recording(again=-3))["FL"]["repeat"] == pytest.approx(-3, abs=0.3)


def test_the_advice_is_the_way_to_turn_it():
    spot = {k: {"level": v, "over_noise": 30} for k, v in GAINS.items()}
    _, lines = sc.advice([spot], calibrated=True)
    said = "\n".join(lines)
    assert "C (center): up about 4 dB" in said
    assert "RS (rear): leave it" in said            # +3 and -1 average to one, and it's on the line
    assert "rear left is 4 dB the louder" in said
    assert "Sub: leave it" in said                  # 10 over the fronts is where it belongs
    assert "not judged" in "\n".join(sc.advice([spot], calibrated=False)[1])


def test_a_speaker_lost_in_the_noise_at_one_spot_gets_no_advice():
    fine = {k: {"level": v, "over_noise": 30} for k, v in GAINS.items()}
    lost = {**fine, "C": {"level": -40, "over_noise": 2}}
    _, lines = sc.advice([fine, lost], calibrated=True)
    assert not any(line.startswith("C (center)") for line in lines)
    assert "the center wasn't heard" in "\n".join(lines)


def test_noise_going_round_the_speakers_splits_where_the_level_changes():
    rng = np.random.default_rng(2)
    sound = np.concatenate([rng.normal(0, a, sc.RATE * 4) for a in (0.0001, 0.02, 0.01, 0.0001)])
    got = [db for a, b, db in sc.stretches(sound)]
    assert len(got) == 4
    assert got[1] - got[2] == pytest.approx(6, abs=0.5)


BOX = {"absorb": 0.02, "space": [{"outline": [[0, 0], [5, 0], [5, 4], [0, 4]], "ceiling": 2.5}],
       "sub": {"at": [0.3, 0.3, 0.3]}, "seats": {"corner": [4.8, 3.8, 2.3]}}


def test_a_plain_box_rings_where_the_formula_says():
    """Corner to corner excites every mode, so the peaks have to be at c/2 sqrt(sum (n/L)^2)"""
    db, _ = room_bass.seats_to_floor(room_bass.Room(BOX, 0.1), BOX)
    line = db[0, 3, 3]
    for mode in ((1, 0, 0), (0, 1, 0)):   # 34.3 and 42.9 Hz, the two that stand on their own
        hz = room_bass.C / 2 * np.sqrt(sum((n / size) ** 2 for n, size in zip(mode, (5, 4, 2.5))))
        near = abs(np.log2(room_bass.FREQS / hz)) < 0.12
        top = room_bass.FREQS[near][np.argmax(line[near])]
        assert top == pytest.approx(hz, rel=0.025)


def test_the_sub_and_the_seat_can_swap():
    """The whole trick of one run per seat rests on it, so check it in a room with a corner out"""
    spec = {**BOX, "solid": [{"from": [3, 0, 0], "to": [5, 1.5, 2.5]}]}
    room = room_bass.Room(spec, 0.2)
    a, b = room.cell([0.5, 0.5, 0.3]), room.cell([4.1, 3.1, 1.1])
    there = room.run(a, seconds=0.6, level=b[2])[b[0], b[1]]
    back = room.run(b, seconds=0.6, level=a[2])[a[0], a[1]]
    assert np.allclose(there, back, rtol=1e-3)


def test_the_best_spot_is_by_a_wall_in_the_room_and_no_worse_than_todays():
    spec = {**BOX, "absorb": 0.1, "solid": [{"from": [4, 0, 0], "to": [5, 1, 1]}],
            "seats": {"left": [2, 3, 1.1], "right": [3, 3, 1.1]}}
    room = room_bass.Room(spec, 0.2)
    places, now, _ = room_bass.best(room, spec)
    assert places[0][2] <= now + 0.5
    for x, y, _ in places:
        assert room.air[room.cell([x, y, 0.3])]
        assert min(x, y, 5 - x, 4 - y) < 0.8 or (x > 3.2 and y < 1.8)
