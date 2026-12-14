"""The big wake word model resting in a silent room (hub/lva_quiet.py): nothing it would have heard
may go missing. Whether it still hears "Hey Jarvis" takes the real model, docs/voice.md has that"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hub"))
import lva_quiet  # noqa: E402

BLOCK = 1024  # what the satellite reads at a time, 64 ms


def block(n, dbfs):
    """A block that's n all the way through, give or take, so it can be told apart later"""
    loud = int(32768 * 10 ** (dbfs / 20))
    a = np.full(BLOCK, loud, dtype="<i2")
    a[0] = n
    return a.tobytes()


def numbers(blocks):
    return [int(np.frombuffer(b, dtype="<i2")[0]) for b in blocks]


def test_a_silent_room_is_not_listened_to():
    quiet = lva_quiet.Quiet()
    assert not any(quiet.take(block(0, -80)) for _ in range(2000))


def test_a_sound_gets_everything_before_it_in_order():
    quiet = lva_quiet.Quiet()
    for n in range(200):
        assert quiet.take(block(n % 3, -80)) == []
    for n in range(100, 145):
        quiet.take(block(0, -90) if n < 100 else np.array([n % 4] + [2] * (BLOCK - 1), dtype="<i2").tobytes())
    got = quiet.take(block(9, -40))
    assert numbers(got)[-1] == 9, "the sound itself comes last"
    assert (len(got) - 1) * BLOCK >= 2.1 * 16000, "and the model's whole memory comes before it"
    assert numbers(got)[-5:-1] == [n % 4 for n in range(141, 145)], "in the order it happened"


def test_a_short_silence_loses_nothing_at_all():
    quiet = lva_quiet.Quiet()
    sent, heard = [], []
    for n in range(400):
        # a word, then a pause just long enough for it to rest, then another word
        b = block(n, -30 if n % 80 < 5 else -80)
        sent.append(n)
        heard += numbers(quiet.take(b))
    assert heard == sent[:len(heard)] and len(sent) - len(heard) < 41


def test_it_can_be_switched_off():
    quiet = lva_quiet.Quiet(quiet=-201)
    assert all(quiet.take(bytes(2 * BLOCK)) for _ in range(100)), "digital silence included"
