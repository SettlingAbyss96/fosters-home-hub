"""What Parakeet's server makes of an answer that's nothing but house words (hub/parakeet_wyoming.py).
The model isn't on the bench, so this is the deciding, on what it really heard from a silent room."""
import os
import sys
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hub"))
for name in ("sherpa_onnx", "wyoming", "wyoming.asr", "wyoming.audio", "wyoming.event", "wyoming.info"):
    sys.modules.setdefault(name, MagicMock())
sys.modules.setdefault("wyoming.server", MagicMock(AsyncEventHandler=object))
import parakeet_wyoming as pw  # noqa: E402

WORDS = ["Spotify", "Disney Plus", "Netflix", "goodnight", "movie night", "living room lamp"]


def heard(pushed, unpushed, calls=None):
    """One decode, with the model's two answers made up"""
    listener = pw.Listener.__new__(pw.Listener)
    listener.words, listener.hotwords = WORDS, "/".join(WORDS)

    def hear(audio, hotwords=None):
        if calls is not None:
            calls.append(bool(hotwords))
        return pushed if hotwords else unpushed

    listener._hear = hear
    return listener._decode(b"\x10\x00" * pw.RATE)


@pytest.mark.parametrize("pushed", ["Spotify.", "Disney Plus.", "Spotify. Spotify.", "Goodnight."])
def test_a_house_word_out_of_an_empty_room_is_nothing(pushed):
    assert heard(pushed, "") == ""


def test_mumbling_that_came_out_as_spotify_is_what_it_was():
    assert heard("Spotify.", "That's what I think.") == "That's what I think."


@pytest.mark.parametrize("pushed, unpushed", [("Spotify.", "Spotify"), ("Spotify.", "Spot if I"),
                                              ("Disney Plus.", "Disney Plaza"), ("Goodnight.", "Good night.")])
def test_really_saying_one_still_works(pushed, unpushed):
    assert heard(pushed, unpushed) == pushed


def test_a_whole_sentence_is_only_heard_once():
    calls = []
    assert heard("Put Spotify on the TV.", "Put spot if I on the TV.", calls) == "Put Spotify on the TV."
    assert calls == [True]
