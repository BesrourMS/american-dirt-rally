#!/usr/bin/env python3
"""Plays and records the soundtrack (needs numpy and scipy, and ffmpeg to pack it). Nothing here is recorded or borrowed.

    python3 tools/generate_music.py

Two pieces, both in E minor. "First Light" is the music of the film that opens the game: strings and a slide guitar over a
valley, a pulse in the dark, the band, a second of silence, and one last chord that lands with the title. "Tailgate" runs behind
the map and the menus: a picked acoustic guitar, bass, brushes and now and then the slide. It is built on a circle, so it
repeats without a seam.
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
def pad(rng, notes, length, bright=(0.2, 1.0), swell=2.0, leave=1.0):
    """Many bowed strings that hold a chord. `bright` = how open they sound at first and at last."""
    t = seconds(length)
    y = np.zeros((len(t), 2))
    for note in notes:
        for side in (0, 1):
            for _ in range(3):
                f = hz(note) * 2 ** (rng.normal(0, 7) / 1200)
                wobble = 0.004 * np.sin(2 * np.pi * rng.uniform(4.2, 5.6) * t + rng.uniform(0, 6)) * np.minimum(t / 2, 1)
                turn = np.cumsum(f * (1 + wobble)) / RATE + rng.random()
                for h in range(1, 15):
                    if f * h > 9000:
                        break
                    open_ = np.interp(t, (0, length), bright)
                    y[:, side] += np.sin(2 * np.pi * h * turn) / h * np.exp(-h * f / (300 + 2600 * open_)) / math.sqrt(len(notes))
    env = np.minimum(t / swell, 1) ** 1.5 * np.clip((length - t) / leave, 0, 1)
    return y * env[:, None] * 0.2


def deep(length, pitch=32, drop=10, decay=0.9):
    """A blow that is felt more than heard."""
    t = seconds(length)
    return np.sin(2 * np.pi * (pitch * t + drop * (1 - np.exp(-t / 0.11)))) * np.exp(-t / decay) * np.minimum(t / 0.004, 1)


def war_drum(rng, hard=1.0):
    t = seconds(1.3)
    skin = np.sin(2 * np.pi * (58 * t + 2.6 * (1 - np.exp(-t / 0.035)))) * np.exp(-t / 0.30) + 0.35 * np.sin(2 * np.pi * 91 * t) * np.exp(-t / 0.16)
    return skin + 0.30 * hard * noise(rng, 1.3, 120, 1400, 0.05)[: len(t)] + 0.10 * hard * noise(rng, 1.3, 1500, 5200, 0.012)[: len(t)]


def rise(rng, length, top=7000):
    """Air that is drawn in, faster and faster, until it stops."""
    t = seconds(length)
    share = t / length
    x = rng.normal(0, 1, len(t))
    y = np.zeros(len(t))
    edges = np.linspace(0, len(t), 25).astype(int)
    state = np.zeros(4)
    for a, b in zip(edges, edges[1:]):  # A filter that opens in steps too small to hear.
        c = 180 * (top / 180) ** ((a + b) / 2 / len(t))
        part, state = sg.lfilter(*sg.butter(2, (c * 0.6, min(c * 1.5, 16000)), "band", fs=RATE), x[a:b], zi=state)
        y[a:b] = part
    return y * share ** 2.4


def backwards(y):
    return y[::-1]


def first_light():
    """The film of the intro: 120 beats a minute, a beat every half second, like its cuts. Strings and a slide guitar over the
    valley, a pulse in the dark barn, the band when the truck breaks loose, wide chords for the states, one second of silence, and
    the title. When a shot in Intro.tscn gets another length, the seconds below have to follow."""
    rng, beat, tape = np.random.default_rng(401), 0.5, Tape(47.5)
    wide = lambda y, at, gain: tape.y.__setitem__(slice(int(at * RATE), int(at * RATE) + len(y)), tape.y[int(at * RATE):int(at * RATE) + len(y)] + y[: len(tape.y) - int(at * RATE)] * gain)

    def chord(note, at, length, gain=0.34, hand=0.0):
        for side in (-0.78, 0.78):
            tape.put(power_chord(rng, note, length, hand), at + rng.uniform(0, 0.005), gain, side)

    def crash(at, gain=0.30, ring=1.1):
        tape.put(cymbal(rng, 3.2, ring), at, gain, rng.choice((-0.45, 0.45)))

    # 0 to 8: the valley. E, and far above it a fifth, then the sun comes over the ridge in G and A.
    wide(pad(rng, (-12, 0, 7), 8.4, (0.05, 0.9), 2.6, 0.5), 0.0, 0.50)
    wide(pad(rng, (12, 19), 6.2, (0.3, 1.3), 2.4, 0.5), 2.0, 0.48)
    wide(pad(rng, (15, 22, 27), 2.6, (0.5, 1.8), 0.8, 0.35), 4.0, 0.52)
    wide(pad(rng, (17, 24, 29, 36), 2.2, (0.8, 2.6), 0.7, 0.30), 6.0, 0.66)
    tape.put(slide(rng, [(0.0, 24, 0.0), (0.1, 24, 0.7), (0.9, 27, 0.8), (1.5, 31, 1.0), (2.6, 29, 0.8), (3.0, 31, 0.9), (3.5, 34, 1.0), (4.0, 36, 1.0), (5.0, 36, 0.5), (5.9, 36, 0.0)], 1.5), 2.0, 0.24, 0.1)
    for at, note in ((1.0, 12), (1.5, 19), (2.0, 24), (3.0, 12), (3.5, 19), (4.0, 27), (4.75, 15), (5.25, 22), (6.0, 29), (6.5, 24), (7.0, 29), (7.25, 36)):
        tape.put(acoustic(rng, note, 2.6, 0.75), at, 0.42, rng.uniform(-0.4, 0.4))
    for at, hard in ((4.0, .5), (5.0, .5), (6.0, .7), (6.5, .7), (7.0, .9), (7.25, .9), (7.5, 1), (7.75, 1)):
        tape.put(war_drum(rng, hard), at, 0.30 + 0.25 * hard, 0.0)
    tape.put(rise(rng, 2.5, 5200), 5.5, 0.55)
    tape.put(deep(3.0, 30, 12), 8.0, 0.95)
    tape.put(war_drum(rng, 1.3), 8.0, 0.9)

    # 8 to 18: the barn. Only a pulse, which grows once the engine runs (13.0).
    wide(pad(rng, (-12, -5), 10.2, (0.02, 0.6), 1.2, 0.3), 8.0, 0.55)
    for k in range(40):
        at = 8.0 + k * beat / 2
        grown = np.interp(at, (8, 13, 13.1, 18), (0.10, 0.16, 0.26, 0.44))
        if at >= 9.0 and at < 17.5:
            tape.put(bass(rng, 0 if k % 16 < 12 else 3, beat / 2), at, grown * 1.25)
            tape.put(rim(rng), at, grown * (0.35 if k % 2 else 0.18), 0.4 if k % 4 else -0.4)
        if at >= 13.0 and at < 17.5:
            chord((0, 0, 0, 0, 0, 0, 3, 5)[k % 8], at, beat / 2 + 0.03, 0.10 + grown * 0.30, 1.0)
    for at in (10.0, 11.5, 14.0, 15.5):  # Every cut in the dark.
        tape.put(war_drum(rng, 0.8), at, 0.62)
        tape.put(deep(1.6, 36, 6, 0.4), at, 0.42)
    for at, hard in ((13.0, 1.0), (14.75, .6), (15.0, .7), (16.0, .7), (16.25, .7), (16.5, .9), (17.0, 1), (17.25, 1)):
        tape.put(war_drum(rng, hard), at, 0.45 + 0.2 * hard)
    tape.put(slide(rng, [(0.0, 12, 0.0), (1.2, 12, 0.5), (2.0, 15, 0.7), (3.0, 24, 1.0), (3.5, 24, 1.0), (3.55, 24, 0.0)], 5.0), 14.0, 0.15, -0.2)
    tape.put(rise(rng, 3.4, 8200), 14.1, 0.85)
    for k in range(6):
        tape.put(snare(rng), 17.0 + k * beat / 6, 0.14 + 0.05 * k)

    # 18 to 28: the band.
    riff = [(0, 0), None, (0, 1), (0, 1), (3, 0), None, (5, 0), None, (0, 0), None, (0, 1), (0, 1), (10, 0), None, (5, 0), (3, 0)]

    def play(from_, until, gain=0.34):
        for bar in range(int((until - from_) / 2) + 1):
            for i in range(8):
                at = from_ + bar * 2 + i * beat / 2
                stroke = riff[(bar % 2) * 8 + i]
                if stroke is None or at >= until - 0.01:
                    continue
                rings = 1
                while i + rings < 8 and riff[(bar % 2) * 8 + i + rings] is None:
                    rings += 1
                chord(stroke[0], at, min(rings * beat / 2 + 0.03, until - at), gain, float(stroke[1]))

    def drive(from_, until, notes, loud=1.0):
        """Bass and drums, in eighths. `notes` = one for every beat."""
        for k in range(int(round((until - from_) / (beat / 2)))):
            at, step = from_ + k * beat / 2, k % 8
            tape.put(bass(rng, notes[(k // 2) % len(notes)], beat / 2 + 0.02), at, 0.54 * loud)
            if step in (0, 3, 4, 7):
                tape.put(kick(rng), at, 0.95 * loud)
            if step in (2, 6):
                tape.put(snare(rng), at, 0.56 * loud)
            tape.put(hat(rng, step == 7), at, (0.28 if k % 2 == 0 else 0.20) * loud, 0.35)

    def fill(at, hits=6):
        for k, (note, pan) in enumerate(((150, -.4), (150, -.4), (120, 0), (120, 0), (92, .4), (78, .5))[:hits]):
            tape.put(tom(rng, note), at + k * beat / 4, 0.55 + 0.06 * k, pan)

    play(18.0, 28.0)
    drive(18.0, 27.25, (0, 0, 3, 5, 0, 0, 10, 5))
    for at in (18.0, 20.0, 22.0, 23.5, 26.0):  # The cuts.
        crash(at, 0.34 if at in (18.0, 26.0) else 0.20)
    tape.put(deep(2.4, 32, 11), 18.0, 0.8)
    fill(27.25)
    tape.put(slide(rng, [(0.0, 24, 0.0), (0.05, 24, 0.9), (0.75, 27, 0.9), (1.0, 29, 1.0), (1.75, 31, 1.0), (2.5, 29, 0.8), (2.75, 27, 0.8), (3.0, 34, 1.0), (3.9, 36, 1.0), (4.0, 36, 0.0)]), 24.0, 0.26, 0.1)

    # 28 to 38: the states, each on a chord of its own, and the slide above them.
    states = ((28.0, 30.5, 8, (20, 27)), (30.5, 32.5, 3, (15, 22, 27)), (32.5, 35.0, 10, (22, 29)), (35.0, 38.0, 0, (24, 31, 36)))
    for from_, until, note, high_ in states:
        k = from_
        while k < until - 0.01:  # A long chord, pushed again every beat and a half.
            chord(note, k, min(0.78, until - k) + 0.02, 0.30)
            k += 0.75
        wide(pad(rng, high_, until - from_ + 0.3, (0.6, 1.6), 0.25, 0.3), from_, 0.85)
        drive(from_, until, (note if note < 8 else note - 12 if note > 9 else note,), 0.95)
        crash(from_, 0.36)
        tape.put(deep(1.8, 34, 9, 0.5), from_, 0.6)
    for at in (30.0, 32.0, 34.5):
        fill(at, 4)
    tape.put(slide(rng, [(0.0, 31, 0.0), (0.05, 32, 0.9), (1.25, 36, 1.0), (2.0, 34, 0.9), (2.5, 31, 1.0), (3.5, 34, 1.0), (4.5, 34, 0.9), (5.0, 38, 1.0), (5.75, 34, 0.9), (6.5, 33, 0.8),
                         (7.0, 31, 1.0), (7.75, 34, 1.0), (8.5, 36, 1.0), (9.25, 39, 1.0), (10.0, 41, 1.0), (10.02, 41, 0.0)]), 28.0, 0.27, 0.1)

    # 38 to 41: nothing but drums and one chord that wants to go on. Then silence.
    chord(5, 38.0, 1.5, 0.30)
    chord(10, 39.5, 1.5, 0.34)
    wide(pad(rng, (5, 17, 24), 1.6, (0.7, 1.4), 0.05, 0.1), 38.0, 0.9)
    wide(pad(rng, (10, 22, 29, 34), 1.5, (0.9, 2.4), 0.05, 0.02), 39.5, 1.0)
    crash(38.0, 0.34)
    for k in range(24):
        at = 38.0 + k * beat / 4
        tape.put(snare(rng), at, 0.10 + 0.018 * k)
        if k % 2 == 0:
            tape.put(war_drum(rng, 0.6 + 0.02 * k), at, 0.36 + 0.02 * k)
    tape.put(rise(rng, 3.0, 9000), 38.0, 1.0)
    cut = int(41.0 * RATE)  # The hand on the strings.
    tape.y[cut - 200:cut] *= np.linspace(1, 0, 200)[:, None]
    tape.y[cut:] = 0
    tape.put(backwards(cymbal(rng, 0.95, 0.30)), 41.05, 0.34)

    # 42: the title.
    for side in (-0.78, 0.78):
        tape.put(power_chord(rng, 0, 5.2), 42.0, 0.50, side)
        tape.put(power_chord(rng, 12, 5.2), 42.0, 0.22, -side)
    wide(pad(rng, (-12, 0, 7, 12, 19, 24), 5.2, (1.6, 0.3), 0.02, 2.6), 42.0, 1.1)
    tape.put(bass(rng, 0, 4.6), 42.0, 0.9)
    tape.put(cymbal(rng, 5.2, 1.7), 42.0, 0.44, -0.3)
    tape.put(cymbal(rng, 5.2, 1.3), 42.0, 0.36, 0.4)
    for _ in range(2):
        tape.put(kick(rng), 42.0, 1.1)
    tape.put(war_drum(rng, 1.5), 42.0, 1.3)
    tape.put(deep(4.0, 29, 14, 1.3), 42.0, 1.3)
    tape.put(slide(rng, [(0.0, 31, 0.0), (0.05, 36, 0.8), (1.5, 36, 0.8), (2.2, 34, 0.6), (2.8, 31, 0.6), (4.2, 31, 0.0)], 2.0), 42.5, 0.16, 0.1)
    y = room(rng, tape.y, 1.5, 0.17, False)
    y[: int(0.02 * RATE)] *= np.linspace(0, 1, int(0.02 * RATE))[:, None]
    # The quiet parts stay quiet: a film needs somewhere to go.
    press("first_light", y, 0.205, False)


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
    first_light()
    tailgate()
