"""Lets the big wake word model rest while the room is silent.

openWakeWord runs three models every 80 ms, all day, and most of the day it's listening to nothing.
So while the mic is under QUIET dBFS the audio is kept instead of listened to, and the moment
something is louder the model gets what it missed first. It only ever looks at the last 2.1 seconds,
so with HELD of them kept back it hears exactly what it would have heard, and "Hey Jarvis" scores
the same (docs/voice.md has the test).

A quiet flat is around -80 dBFS on this mic and the faintest "Hey Jarvis" the model still gets is
about -65. LVA_QUIET moves the line, and LVA_QUIET=-201 is the same as not having this.

host/70-voice.sh installs it as linux_voice_assistant/quiet.py, and lva-quiet.patch calls it.
"""

import os
from collections import deque

import numpy as np

QUIET = float(os.environ.get("LVA_QUIET", "-70"))
HELD = 2.6  # seconds kept for the model to catch up on
OPEN = 3.0  # seconds it keeps listening after the last sound
RATE = 16000


def level(chunk: bytes) -> float:
    """How loud a block is, in dBFS."""
    samples = np.frombuffer(chunk, dtype="<i2").astype(np.float32) / 32768.0
    return float(20 * np.log10(max(float(np.sqrt(np.mean(samples**2))) if len(samples) else 0.0, 1e-10)))


class Quiet:
    def __init__(self, quiet: float = QUIET) -> None:
        self.quiet = quiet
        self.held: deque = deque()
        self.held_samples = 0
        self.open_for = 0  # samples left to listen to

    def take(self, chunk: bytes) -> list:
        """The blocks to listen to now: none, this one, or everything held back and then this one."""
        samples = len(chunk) // 2
        if level(chunk) > self.quiet:
            self.open_for = int(OPEN * RATE)
        if self.open_for > 0:
            self.open_for -= samples
            blocks = [*self.held, chunk]
            self.held.clear()
            self.held_samples = 0
            return blocks
        self.held.append(chunk)
        self.held_samples += samples
        while self.held_samples - len(self.held[0]) // 2 >= HELD * RATE:
            self.held_samples -= len(self.held.popleft()) // 2
        return []
