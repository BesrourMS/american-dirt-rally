#!/usr/bin/env python3
"""Plays and records the soundtrack (needs numpy and scipy, and ffmpeg to pack it). Nothing here is recorded or borrowed.

    python3 tools/generate_music.py

Two pieces, both in E minor. "Dirt Road Riff" opens the game: a distorted guitar alone, then the band, a slide guitar, and one
last chord that lands with the title. "Tailgate" runs behind the map and the menus: a picked acoustic guitar, bass, brushes and
now and then the slide. It is built on a circle, so it repeats without a seam.
"""
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import scipy.signal as sg

from generate_sounds import RATE, high, level, low, peak_at, shape
from scipy.io import wavfile

OUT = Path(__file__).resolve().parent.parent / "assets" / "audio" / "music"
E2 = 82.407  # The lowest string of a guitar, in Hz. Notes are counted in semitones from here.


def hz(note):
    return E2 * 2 ** (note / 12)


def seconds(n):
    return np.arange(int(n * RATE)) / RATE


class Tape:
    """A stereo recording. On a loop, whatever rings past the end goes on at the beginning."""

    def __init__(self, length, is_loop=False):
        self.y, self.is_loop = np.zeros((int(round(length * RATE)), 2)), is_loop

    def put(self, sound, at, gain=1.0, pan=0.0):
        """`pan` runs from -1, left, to 1, right."""
        sides = np.array((math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4))) * math.sqrt(2)
        first, n = int(round(at * RATE)), len(self.y)
        if self.is_loop:
            where = (first + np.arange(len(sound))) % n
            np.add.at(self.y, where, sound[:, None] * sides * gain)
        elif first < n:
            sound = sound[: n - first]
            self.y[first:first + len(sound)] += sound[:, None] * sides * gain


# ------------------------------------------------------------- instruments
def string(rng, note, length, bright=0.5, ring=1.0, hand=0.0):
    """A plucked string: a burst of noise that runs round and round, losing its edge on the way. `hand` = how much the palm mutes it."""
    period = RATE / hz(note)
    damping = 0.42 - 0.22 * bright + 0.25 * hand
    whole = period - damping
    steps, part = int(whole), whole - int(whole)
    loss = 0.001 ** (1 / (hz(note) * ring * (3.2 * (1 - hand) + 0.22 * hand)))
    loop = np.convolve((1 - damping, damping), (1 - part, part)) * loss
    n = int(length * RATE)
    pick = np.zeros(n)
    burst = rng.uniform(-1, 1, steps + 2)
    pick[: steps + 2] = sg.lfilter((0.25 + 0.75 * bright,), (1, -(0.75 - 0.75 * bright)), burst)
    pick[steps // 6: steps + 2 + steps // 6] -= 0.7 * pick[: steps + 2]  # Where along the string it is picked.
    y = sg.lfilter((1.0,), np.concatenate(((1.0,), np.zeros(steps - 1), -loop)), pick)
    return y * np.minimum((length - seconds(length)) / 0.03, 1)[: n]


def amplifier(y, drive, tone=3600):
    """Tubes that are driven too hard, and the loudspeaker that takes the hiss away."""
    f = np.fft.rfftfreq(len(y), 1 / RATE)
    y = shape(y, high(f, 110, 2) * peak_at(f, 720, 0.8, 1.7))
    y = np.tanh(y * drive + 0.12) - math.tanh(0.12)
    return shape(y, high(f, 85, 2) * low(f, tone, 3) * peak_at(f, 2300, 1.3, 1.5) * peak_at(f, 130, 1.2, 1.35))


def power_chord(rng, note, length, hand=0.0):
    """Root, fifth and octave, struck one after the other and squeezed through the amplifier together."""
    y = np.zeros(int(length * RATE))
    for k, step in enumerate((0, 7, 12)):
        late = int(rng.uniform(0.004, 0.009) * k * RATE)
        one = string(rng, note + step + rng.uniform(-.03, .03), length, 0.72 - 0.3 * hand, 1.5, hand)
        y[late:] += one[: len(y) - late] * (1.0, 0.8, 0.7)[k]
    return amplifier(y, 5.5) * np.minimum((length - seconds(length)) / 0.02, 1)


def slide(rng, line, drive=3.0):
    """A bottleneck on the strings. `line` = (time, note, loudness); the pitch glides from one to the next."""
    end = line[-1][0]
    t = seconds(end)
    times, notes, loud = (np.array(q, float) for q in zip(*line))
    # It stays on a note and moves on quickly just before the next.
    dense_t, dense_n = [times[0]], [notes[0]]
    for a, b, m, n in zip(times, times[1:], notes, notes[1:]):
        dense_t += [max(b - 0.11, a + 0.6 * (b - a)), b]
        dense_n += [m, n]
    pitch = np.interp(t, dense_t, dense_n)
    since = np.min([np.where(t >= a, t - a, 9.0) for a in times], axis=0)
    pitch = pitch + 0.26 * np.sin(2 * np.pi * 5.4 * t) * np.clip((since - 0.18) / 0.35, 0, 1)
    turn = np.cumsum(hz(pitch)) / RATE
    saw = sum(np.sin(2 * np.pi * h * turn) / h for h in range(1, 12))
    touch = np.interp(t, times, loud) * (0.72 + 0.28 * np.exp(-since / 0.35))
    y = saw * touch + rng.normal(0, 0.02, len(t)) * touch
    return amplifier(y * np.minimum(t / 0.03, 1) * np.minimum((end - t) / 0.18, 1), drive, 2900)


def bass(rng, note, length):
    y = string(rng, note - 12, length, 0.32, 1.3)
    f = np.fft.rfftfreq(len(y), 1 / RATE)
    return np.tanh(shape(y, low(f, 900, 2) * peak_at(f, 95, 1.0, 1.6)) * 1.6)


def acoustic(rng, note, length, loud=1.0):
    y = string(rng, note, length, 0.45 + 0.3 * loud, 1.15)
    f = np.fft.rfftfreq(len(y), 1 / RATE)
    return shape(y, high(f, 80, 2) * peak_at(f, 112, 2.2, 1.9) * peak_at(f, 215, 2.0, 1.6) * peak_at(f, 3200, 1.0, 1.4)) * loud


def kick(rng, soft=False):
    t = seconds(0.42)
    y = np.sin(2 * np.pi * (47 * t + 6.8 * (1 - np.exp(-t / 0.022)))) * np.exp(-t / (0.10 if soft else 0.15))
    return y + (0.10 if soft else 0.35) * rng.normal(0, 1, len(t)) * np.exp(-t / 0.004)


def noise(rng, length, lo, hi, decay):
    t = seconds(length)
    return sg.lfilter(*sg.butter(2, (lo, hi), "band", fs=RATE), rng.normal(0, 1, len(t))) * np.exp(-t / decay)


def snare(rng):
    t = seconds(0.32)
    return 0.9 * np.sin(2 * np.pi * (186 * t + 1.1 * (1 - np.exp(-t / 0.01)))) * np.exp(-t / 0.055) + 1.5 * noise(rng, 0.32, 1300, 8800, 0.085)[: len(t)]


def rim(rng):
    t = seconds(0.10)
    return (np.sin(2 * np.pi * 820 * t) + 0.6 * np.sin(2 * np.pi * 1730 * t)) * np.exp(-t / 0.013) + 0.2 * noise(rng, 0.10, 2000, 7000, 0.01)[: len(t)]


def cymbal(rng, length, decay):
    t = seconds(length)
    metal = sum(np.sin(2 * np.pi * q * t + rng.uniform(0, 6)) for q in (3170, 4230, 5130, 6070, 7310, 8890)) * 0.12
    return (metal + rng.normal(0, 1, len(t)) * 0.7) * np.exp(-t / decay) * np.minimum((length - t) / 0.05, 1)


def hat(rng, is_open=False):
    y = cymbal(rng, 0.34 if is_open else 0.07, 0.10 if is_open else 0.018)
    return sg.lfilter(*sg.butter(2, 6200, "high", fs=RATE), y)


def tom(rng, note):
    t = seconds(0.5)
    return np.sin(2 * np.pi * (note * t + 2.2 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / 0.16) + 0.12 * noise(rng, 0.5, 300, 2500, 0.03)[: len(t)]


def room(rng, y, seconds_, wet, is_loop):
    """The walls of the place they play in."""
    t = seconds(seconds_)
    out = np.empty_like(y)
    for side in range(2):
        walls = sg.lfilter(*sg.butter(1, (260, 5200), "band", fs=RATE), rng.normal(0, 1, len(t))) * np.exp(-t / (seconds_ / 5.5)) * (t > 0.012)
        walls /= np.sqrt(np.sum(walls ** 2))
        if is_loop:
            echo = np.fft.irfft(np.fft.rfft(y[:, side]) * np.fft.rfft(walls, len(y)), len(y))
        else:
            echo = sg.fftconvolve(y[:, side], walls)[: len(y)]
        out[:, side] = y[:, side] + wet * echo
    return out


def press(name, y, loudness, is_loop):
    """Evens out the peaks, sets the level and packs the piece. Ogg Vorbis keeps the exact length, so a loop stays a loop."""
    y = y / np.sqrt(np.mean(y ** 2)) * loudness
    y = np.tanh(y * 1.25) / 1.25
    if not is_loop:
        y[-int(0.05 * RATE):] *= np.linspace(1, 0, int(0.05 * RATE))[:, None]
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "take.wav"
        wavfile.write(wav, RATE, (np.clip(y, -1, 1) * 32767).astype(np.int16))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libvorbis", "-q:a", "5", "-map_metadata", "-1", str(OUT / f"{name}.ogg")], check=True)
    print(f"{name}: {len(y) / RATE:.2f} s, peak {np.abs(y).max():.2f}")


# ------------------------------------------------------------------ pieces
def dirt_road_riff():
    """120 beats a minute. Eight bars of two seconds; the title lands on the seventh."""
    rng, beat, tape = np.random.default_rng(301), 0.5, Tape(17.2)
    #      eighths of two bars: (chord, muted?) or None to let it ring
    riff = [(0, 0), None, (0, 1), (0, 1), (3, 0), None, (5, 0), None, (0, 0), None, (0, 1), (0, 1), (10, 0), None, (5, 0), (3, 0)]
    for side in (-0.75, 0.75):  # Two guitars, one in each ear, never quite the same.
        for bar in range(0, 6, 2):
            for i, stroke in enumerate(riff):
                if stroke is None:
                    continue
                rings = 1
                while i + rings < len(riff) and riff[i + rings] is None:
                    rings += 1
                note, hand = stroke
                at = bar * 4 * beat + i * beat / 2 + rng.uniform(-0.004, 0.004)
                tape.put(power_chord(rng, note, rings * beat / 2 + 0.03, float(hand)), max(at, 0), 0.34, side)
        tape.put(power_chord(rng, 0, 4.6), 12.0, 0.46, side)
    for bar in range(2, 6):
        for i, note in enumerate((0, 0, 0, 0, 3, 3, 5, 5) if bar % 2 == 0 else (0, 0, 0, 0, 10, 10, 5, 3)):
            tape.put(bass(rng, note, beat / 2 + 0.02), (bar * 4 + i * 0.5) * beat, 0.52)
    tape.put(bass(rng, 0, 4.2), 12.0, 0.8)
    for bar in range(6):
        at = bar * 4 * beat
        if bar < 2:
            for k in (0, 2) if bar else (0,):
                tape.put(kick(rng), at + k * beat, 0.85)
            if bar == 1:  # a fill that calls the band in
                for k, (note, pan) in enumerate(((150, -.4), (150, -.4), (120, 0), (120, 0), (92, .4), (78, .5))):
                    tape.put(tom(rng, note), at + 2.5 * beat + k * beat / 4, 0.55 + 0.06 * k, pan)
            continue
        for k in (0, 1.5, 2, 3.5) if bar % 2 else (0, 1.5, 2.5):
            tape.put(kick(rng), at + k * beat, 0.95)
        for k in (1, 3):
            tape.put(snare(rng), at + k * beat, 0.55)
        for k in range(8):
            tape.put(hat(rng, k == 7), at + k * beat / 2, 0.20 if k % 2 else 0.28, 0.35)
        if bar in (2, 4):
            tape.put(cymbal(rng, 2.4, 0.7), at, 0.22, -0.4)
    for k in range(8):  # drum roll into the last chord
        tape.put(snare(rng), 11.0 + k * beat / 4, 0.22 + 0.05 * k)
    lead = slide(rng, [(0.0, 24, 0.0), (0.05, 24, 0.9), (0.75, 27, 0.9), (1.0, 29, 1.0), (1.75, 31, 1.0), (2.5, 29, 0.8), (2.75, 27, 0.8), (3.0, 34, 1.0), (3.5, 36, 1.0), (4.0, 36, 1.0), (6.4, 36, 0.35), (7.4, 36, 0.0)])
    tape.put(lead, 8.0, 0.30, 0.1)
    # The title: everything at once, and a blow that is felt more than heard.
    tape.put(cymbal(rng, 4.6, 1.5), 12.0, 0.42, -0.3)
    tape.put(cymbal(rng, 4.6, 1.2), 12.0, 0.34, 0.4)
    for _ in range(2):
        tape.put(kick(rng), 12.0, 1.1)
    t = seconds(2.6)
    tape.put(np.sin(2 * np.pi * (34 * t + 9 * (1 - np.exp(-t / 0.12)))) * np.exp(-t / 0.7) * np.minimum(t / 0.004, 1), 12.0, 1.0)
    press("dirt_road_riff", room(rng, tape.y, 1.1, 0.16, False), 0.20, False)


def tailgate():
    """96 beats a minute, sixteen bars, forty seconds, and round again."""
    rng, beat = np.random.default_rng(302), 0.625
    tape = Tape(16 * 4 * beat, True)
    #          the strings under the thumb, and the four that the fingers pick
    shapes = {"Em": ((0, 7), (12, 15, 19, 24)), "G": ((3, 10), (15, 19, 22, 27)), "D": ((10, 17), (14, 17, 22, 26)), "C": ((8, 15), (12, 15, 20, 24)),
              "A": ((5, 12), (17, 21, 24, 29)), "Bm": ((7, 14), (14, 19, 22, 26))}
    song = ["Em", "Em", "G", "D", "Em", "C", "G", "D", "C", "G", "D", "Em", "C", "G", "A", "D"]
    fingers = (None, 1, 3, 2, None, 1, 3, 0)
    for bar, name in enumerate(song):
        thumb, picked = shapes[name]
        for i, finger in enumerate(fingers):
            at = (bar * 4 + i * 0.5 + (0.035 if i % 2 else 0)) * beat + rng.uniform(-0.006, 0.006)  # It leans back a little.
            if finger is None:
                tape.put(acoustic(rng, thumb[(i // 4) % 2], 2.6, 0.95), at, 0.44, -0.25)
            else:
                tape.put(acoustic(rng, picked[finger], 2.0, rng.uniform(0.55, 0.8)), at, 0.30, 0.30)
        if name in ("Em", "G") and bar % 4 == 3:  # now and then a quick hammer-on
            tape.put(acoustic(rng, picked[2] + 2, 0.8, 0.6), (bar * 4 + 3.75) * beat, 0.24, 0.30)
        for k, note in ((0, thumb[0]), (2, thumb[0]), (3.5, thumb[1] - 12 if thumb[1] > 12 else thumb[0])) if bar >= 2 else ((0, thumb[0]),):
            tape.put(bass(rng, note, 1.1), (bar * 4 + k) * beat, 0.42)
        if bar >= 4:
            for k in (0, 2):
                tape.put(kick(rng, True), (bar * 4 + k) * beat, 0.42)
            for k in (1, 3):
                tape.put(rim(rng), (bar * 4 + k) * beat, 0.20, 0.15)
        if bar >= 2:
            for k in range(8):
                tape.put(noise(rng, 0.16, 5200, 11500, 0.028 if k % 2 else 0.045), (bar * 4 + k * 0.5 + (0.035 if k % 2 else 0)) * beat, 0.16 if k % 2 else 0.10, -0.35)
    phrases = ((2, [(0.0, 26, 0.0), (0.06, 27, 0.7), (1.0, 31, 0.8), (2.2, 29, 0.6), (2.8, 27, 0.6), (3.4, 26, 0.7), (4.6, 24, 0.3), (5.2, 24, 0.0)]),
               (6, [(0.0, 29, 0.0), (0.06, 31, 0.7), (0.9, 34, 0.8), (1.5, 31, 0.7), (2.4, 29, 0.6), (3.2, 26, 0.7), (4.6, 26, 0.3), (5.2, 26, 0.0)]),
               (10, [(0.0, 33, 0.0), (0.06, 34, 0.8), (1.2, 33, 0.7), (1.8, 31, 0.7), (2.5, 24, 0.7), (3.4, 27, 0.7), (4.7, 24, 0.3), (5.3, 24, 0.0)]),
               (14, [(0.0, 32, 0.0), (0.06, 33, 0.8), (1.0, 36, 0.8), (2.1, 33, 0.6), (2.6, 34, 0.8), (3.7, 33, 0.6), (4.7, 34, 0.3), (5.4, 34, 0.0)]))
    for bar, line in phrases:
        tape.put(slide(rng, line, 1.5), bar * 4 * beat, 0.13, 0.05)
    press("tailgate", room(rng, tape.y, 1.8, 0.20, True), 0.13, True)


if __name__ == "__main__":
    dirt_road_riff()
    tailgate()
