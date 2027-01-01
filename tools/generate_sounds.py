#!/usr/bin/env python3
"""Makes every sound in assets/audio from scratch (needs numpy and scipy). Nothing here is recorded or borrowed.

    python3 tools/generate_sounds.py

The first engine is a 90-degree V6: six exhaust pulses per two turns of the crank, 108 and 132 degrees apart, sent through
two pipes of slightly different length. That uneven beat is what makes it sound like a truck and not like a racing car.
The others differ in the same way as real ones do: in when the cylinders fire, in which pipe each one blows into, and in how
long and how open those pipes are. See ENGINES.
Loops are built on a circle (filters wrap around), so they repeat without a click.
"""
import math
import struct
from pathlib import Path

import numpy as np
import scipy.signal as sg

OUT = Path(__file__).resolve().parent.parent / "assets" / "audio"
RATE = 44100
RPMS = (700, 1000, 1400, 1900, 2500, 3200, 4000, 4900)  # keep in step with assets/audio/v6_truck.tres
BAY_RPMS = (800, 1600, 2800, 4400)
FIRING = np.concatenate([[0], np.cumsum([108, 132] * 3)[:-1]])  # crank degrees


class Engine:
    def __init__(self, rpms, firing, banks, pipes, open_=1.0, slow=1.0, body=(72, 165, 410), hiss=1.0):
        """`banks` = the pipe that each pulse goes into, `pipes` = their lengths in metres, `open_` = how much of the high tones gets
        out, `slow` = how long a pulse lasts (big cylinders empty slowly), `body` = where the exhaust system rings, in Hz."""
        self.rpms, self.firing, self.banks, self.pipes = rpms, np.asarray(firing, float), banks, pipes
        self.open, self.slow, self.body, self.hiss = open_, slow, body, hiss


V6 = Engine(RPMS, FIRING, [0, 1] * 3, (2.15, 2.45))
ENGINES = {  # Keep in step with assets/audio/*_truck.tres.
    # A straight six fires evenly into one pipe: a soft hum.
    "six": Engine((600, 900, 1400, 2100, 3000, 4300), np.arange(6) * 120, [0] * 6, (2.7, 2.7), .78, 1.10, (64, 138, 350), .7),
    # The big V8 of a truck that pulls: slow, deep pulses in two tall stacks. The order of its cylinders gives the beat.
    "big": Engine((580, 850, 1250, 1850, 2700, 3900), np.arange(8) * 90, [0, 1, 0, 0, 1, 0, 1, 1], (2.9, 3.35), .80, 1.45, (52, 118, 300), .9),
    # A small V8 that likes to turn, with hardly a silencer on it.
    "desert": Engine((820, 1300, 2000, 3000, 4300, 5900), np.arange(8) * 90, [0, 1, 0, 0, 1, 0, 1, 1], (1.45, 1.70), 1.55, .72, (88, 205, 520), 1.5),
}


# ------------------------------------------------------------------ helpers
def save(name, y, level=None, peak=None, loop=False, rate=RATE):
    """Scales to an average level (loops) or a peak (single hits), and writes a 16-bit WAV. Stereo = (n, 2)."""
    y = y - y.mean(axis=0) if loop else y
    channels = 1 if y.ndim == 1 else y.shape[1]
    y = y * (level / np.sqrt(np.mean(y ** 2)) if level else peak / np.abs(y).max())
    y = np.where(np.abs(y) > 0.8, np.sign(y) * (0.8 + 0.18 * np.tanh((np.abs(y) - 0.8) / 0.18)), y)
    data = (y * 32767).astype("<i2").tobytes()
    chunks = b"fmt " + struct.pack("<IHHIIHH", 16, 1, channels, rate, rate * 2 * channels, 2 * channels, 16) + b"data" + struct.pack("<I", len(data)) + data
    if loop:  # Godot reads the loop points from this chunk
        chunks += b"smpl" + struct.pack("<I9I6I", 60, 0, 0, int(1e9 / rate), 60, 0, 0, 0, 1, 0, 0, 0, 0, len(y) - 1, 0, 0)
    path = OUT / f"{name}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks)


def shape(x, response):
    return np.fft.irfft(np.fft.rfft(x) * response, len(x))


def low(f, cut, order=2):
    return 1 / np.sqrt(1 + (f / cut) ** (2 * order))


def high(f, cut, order=1):
    return (f / (f + cut)) ** order


def peak_at(f, centre, q, gain):
    return 1 + (gain - 1) / (1 + (q * (f / centre - centre / np.maximum(f, 1e-3))) ** 2)


def level(y):
    return y / np.sqrt(np.mean(y ** 2))


def strike(rng, modes, length, click=0.3, click_decay=0.004):
    """A struck object: damped tones (Hz, strength, decay in s) and a short click."""
    t = np.arange(int(length * RATE)) / RATE
    y = sum(a * np.sin(2 * np.pi * f * t + rng.random() * 2) * np.exp(-t / d) for f, a, d in modes)
    y = y + click * rng.normal(0, 1, len(t)) * np.exp(-t / click_decay)
    return y * np.minimum(t / 0.0006, 1) * np.minimum((length - t) / 0.01, 1)


def band(rng, length, lo, hi):
    return sg.lfilter(*sg.butter(2, [lo, hi], "band", fs=RATE), rng.normal(0, 1, int(length * RATE)))


def put(into, y, at, gain=1.0):
    i = int(at * RATE)
    y = y[:max(len(into) - i, 0)]
    into[i:i + len(y)] += y * gain


# ------------------------------------------------------------------- engine
def engine_cycles(rpm, seconds):
    cycle = 120 / rpm
    count = max(int(round(seconds / cycle)), 8)
    n = int(round(count * cycle * RATE))
    return cycle, count, n, np.fft.rfftfreq(n, 1 / RATE), rpm / 5000


def exhaust(rng, rpm, pulling, engine=V6):
    many = len(engine.firing)
    cycle, count, n, f, r = engine_cycles(rpm, 2.6)
    banks, flow, pops = np.zeros((2, n)), np.zeros(n), np.zeros(n)
    strength = 1 + rng.normal(0, 0.07, many)  # no two cylinders are quite alike
    rise = (0.00045 if pulling else 0.0006) * (1 - 0.35 * r)
    fall = (0.0042 if pulling else 0.0030) * (1 - 0.45 * r) * engine.slow
    span = int(0.030 * RATE)
    t = np.arange(span) / RATE
    for c in range(count):
        for k in range(many):
            at = (c + engine.firing[k] / 720) * cycle * RATE + rng.normal(0, 0.001 * RATE * (0.35 if pulling else 1) * math.sqrt(750 / rpm))
            first = int(at)
            late = np.maximum(t - (at - first) / RATE, 0)
            a = strength[k] * (1 + rng.normal(0, 0.04 if pulling else 0.13))
            where = (first + np.arange(span)) % n
            banks[engine.banks[k]][where] += a * (1 - np.exp(-late / rise)) * np.exp(-late / fall) - 0.45 * a * np.exp(-((late - 0.0075) / 0.0028) ** 2) * (1 - 0.4 * r)
            flow[where] += a * np.exp(-late / (fall * 1.6)) * (1 - np.exp(-late / rise))
            if not pulling and rpm > 1700 and rng.random() < 0.10:  # burbles on a closed throttle
                pops[(where + int(0.004 * RATE)) % n] += rng.normal(0, 1, span) * np.exp(-t / 0.004) * rng.uniform(0.5, 1.5)
    y = 0
    for bank, pipe in zip(banks, engine.pipes):
        echo = np.exp(-2j * np.pi * f * 2 * pipe / 480)  # hot gas: sound runs at 480 m/s
        y = y + shape(bank, np.exp(-2j * np.pi * f * pipe / 480) / (1 + 0.62 * low(f, 900, 1) * echo))
    y += shape(rng.normal(0, 1, n) * flow, low(f, 2600) * high(f, 250)) * (0.28 if pulling else 0.16) * (0.6 + 0.8 * r) * engine.hiss
    y = np.tanh(level(y - y.mean()) * (1.15 if pulling else 1.0) * (1 + 0.4 * r))
    deep, middle, bright = engine.body
    if pulling:
        y = shape(y, low(f, (950 + 2300 * r) * engine.open, 1.5) * peak_at(f, deep, 1.6, 1.7) * peak_at(f, middle, 1.8, 1.9) * peak_at(f, bright, 2.2, 1.5) * high(f, 28, 2))
    else:
        y = shape(y, low(f, (820 + 700 * r) * engine.open, 1.5) * peak_at(f, middle, 1.8, 1.9) * peak_at(f, bright, 2.2, 2.4) * high(f, 60, 2))
        y = level(y) + shape(pops, low(f, 1700) * high(f, 120)) * 1.1
    return y


def engine_bay(rng, rpm):
    """What comes from under the hood: air rushing in, valve gear, fan."""
    cycle, count, n, f, r = engine_cycles(rpm, 2.6)
    span = int(0.030 * RATE)
    t = np.arange(span) / RATE
    intake, flow, ticks = np.zeros(n), np.zeros(n), np.zeros(n)
    for c in range(count):
        for k in range(6):
            where = (int((c + FIRING[k] / 720 + 0.24) * cycle * RATE) + np.arange(span)) % n
            intake[where] += np.sin(2 * np.pi * (150 + 190 * r) * t) * np.exp(-t / 0.007) * (1 + rng.normal(0, 0.05))
            flow[where] += np.exp(-t / 0.006)
        for k in range(12):
            where = (int((c + (k + rng.normal(0, 0.03)) / 12) * cycle * RATE) + np.arange(400)) % n
            ticks[where] += np.exp(-np.arange(400) / 45) * rng.normal(0, 1, 400) * rng.uniform(0.5, 1)
    noise = rng.normal(0, 1, n)
    y = level(shape(intake + 0.10 * noise * flow, high(f, 110) * low(f, 1500) * peak_at(f, 290 + 240 * r, 3, 2.2)))
    y = y + level(shape(ticks, high(f, 1500) * low(f, 5200))) * (0.30 - 0.12 * r)
    return y + level(shape(noise, high(f, 700) * low(f, 3800))) * (0.10 + 0.22 * r)


def starter(rng):
    n = int(1.05 * RATE)
    t = np.arange(n) / RATE
    push = np.abs(np.sin(2 * np.pi * 4.6 * t))  # the motor labours on each compression
    turn = np.cumsum(410 * (1 - 0.16 * push)) / RATE * 2 * np.pi
    y = 0.5 * np.sin(turn) + 0.3 * np.sin(2 * turn) + 0.22 * np.sin(3 * turn) + 0.12 * np.sin(5 * turn)
    y = y * (0.55 + 0.45 * push) + band(rng, 1.05, 500, 2600)[:n] * 0.35
    y += np.sin(2 * np.pi * 62 * t) * push ** 3 * 0.9
    y *= np.minimum(t / 0.03, 1) * np.minimum((t[-1] - t) / 0.08, 1)
    put(y, strike(rng, [(180, 1, 0.03), (95, 1.2, 0.05), (1250, 0.3, 0.01)], 0.2), 0.0, 1.0)
    return y


def engine_stop(rng):
    y = np.zeros(int(0.8 * RATE))
    for at, gain, f in ((0.02, 0.6, 58), (0.17, 0.9, 50), (0.36, 1.0, 43), (0.52, 0.35, 47)):  # it rocks to a halt
        put(y, strike(rng, [(f, 1, 0.055), (f * 2.7, 0.35, 0.03), (430, 0.08, 0.02)], 0.25, 0.05, 0.02), at, gain)
    return y


# ---------------------------------------------------------------- the rest
def wander(rng, n, speed, depth):
    """A slow random swell that joins up with itself."""
    t = np.arange(n) / n
    y = sum(np.sin(2 * np.pi * (k * t + rng.random())) / k ** 0.5 for k in range(1, int(speed * n / RATE) + 1))
    return 1 + depth * y / np.abs(y).max()


def gravel(rng, n, per_second, crunches, size=1.0):
    """Stones knocking together under a tyre: single clicks, plus `crunches` a second where a handful give way at once.
    Bigger `size` means bigger, deeper stones."""
    y = np.zeros(n)
    span = int(0.016 * RATE)
    t = np.arange(span) / RATE
    singles = rng.integers(0, n, int(per_second * n / RATE))
    gives = [rng.integers(0, n) + (rng.exponential(0.006, rng.integers(8, 26)) * RATE).astype(int) for _ in range(int(crunches * n / RATE))]
    for group, loud in [(singles, 1.0)] + [(g, 1.0 + 1.3 * rng.random()) for g in gives]:
        for at in group:
            f = math.exp(rng.normal(math.log(2600 / size), 0.50))
            ring = 0.0007 + 0.0016 * rng.random() * size
            click = np.sin(2 * np.pi * f * t + rng.random() * 6.3) * np.exp(-t / ring) + 0.5 * np.sin(2 * np.pi * f * 1.73 * t) * np.exp(-t / (ring * 0.6))
            y[(at + np.arange(span)) % n] += click * loud * (0.25 + rng.pareto(2.8))
    return level(y)


def ground_loops(rng):
    n = int(3.6 * RATE)
    f = np.fft.rfftfreq(n, 1 / RATE)

    def noise(response):
        return level(shape(rng.normal(0, 1, n), response))
    rumble = noise(high(f, 45, 2) * low(f, 170))
    grind = noise(high(f, 260, 2) * low(f, 1500, 1.2) * peak_at(f, 700, 1.1, 1.6))  # stones pressed into the earth
    # the gravel road: single crunches at walking pace, a dense rattle at speed
    save("tyres/crunch_gravel", gravel(rng, n, 260, 26, 1.25) + grind * 0.16 * wander(rng, n, 9, .6) + rumble * 0.12, level=0.13, loop=True)
    save("tyres/roll_gravel", gravel(rng, n, 2600, 60, 1.0) + grind * 0.42 * wander(rng, n, 10, .35) + rumble * 0.50 * wander(rng, n, 7, .35), level=0.16, loop=True)
    save("tyres/slide_gravel", gravel(rng, n, 4200, 150, 1.5) + grind * 0.62 * wander(rng, n, 16, .35) + noise(high(f, 1500, 2) * low(f, 6500)) * 0.20 + rumble * 0.40,
         level=0.18, loop=True)
    # grass
    save("tyres/roll_grass", rumble * 0.8 * wander(rng, n, 6, .4) + noise(high(f, 110, 2) * low(f, 520, 1)) * 0.7 * wander(rng, n, 9, .35)
         + noise(high(f, 1400, 2) * low(f, 4200)) * 0.16 * wander(rng, n, 13, .6), level=0.16, loop=True)
    save("tyres/slide_grass", noise(high(f, 160, 2) * low(f, 1300, 1.2)) * wander(rng, n, 18, .45) + noise(high(f, 1500, 2) * low(f, 5200)) * 0.28 * wander(rng, n, 22, .7)
         + rumble * 0.5, level=0.18, loop=True)
    # wheelspin: tread blocks tearing at the ground and flinging it out
    beats = 126  # tread blocks per loop: 35 a second
    turn = np.arange(n) / n
    chop = 0.40 + 0.60 * np.clip(np.sin(2 * np.pi * beats * turn + 0.5 * np.sin(2 * np.pi * 9 * turn)), 0, 1) ** 1.5
    save("tyres/spin", (gravel(rng, n, 3000, 170, 1.7) + noise(high(f, 130, 2) * low(f, 1500, 1.2) * peak_at(f, 330, 1.4, 1.9)) * 0.75) * chop + rumble * 0.4,
         level=0.18, loop=True)


def drops(rng, n, per_second, lowest, highest, glide, ring):
    """Bubbles and drops: short tones that glide upwards as each bubble closes. Joins up with itself."""
    y = np.zeros(n)
    span = int(ring * 5 * RATE)
    t = np.arange(span) / RATE
    for at in rng.integers(0, n, int(per_second * n / RATE)):
        f = math.exp(rng.uniform(math.log(lowest), math.log(highest)))
        tone = np.sin(2 * np.pi * f * (t + glide * t * t / ring) + rng.random() * 6.3) * np.exp(-t / (ring * rng.uniform(.5, 1.3))) * np.minimum(t / 0.0015, 1)
        y[(at + np.arange(span)) % n] += tone * (0.2 + rng.pareto(2.6))
    return level(y)


def knocks(rng, n, per_second, lowest, highest):
    """Heavy stones taking the weight of a wheel."""
    y = np.zeros(n)
    for at in rng.integers(0, n, int(per_second * n / RATE)):
        f = math.exp(rng.uniform(math.log(lowest), math.log(highest)))
        hit = strike(rng, [(f, 1.0, .022), (f * 2.7, .55, .012), (f * 5.9, .30, .006)], .14, .35, .0025)
        y[(at + np.arange(len(hit))) % n] += hit * (0.3 + rng.pareto(3.0))
    return level(y)


def trail_loops(rng):
    """Packed earth, mud, sand, rock, asphalt and water."""
    n = int(3.6 * RATE)
    f = np.fft.rfftfreq(n, 1 / RATE)
    turn = np.arange(n) / n

    def noise(response):
        return level(shape(rng.normal(0, 1, n), response))
    rumble = noise(high(f, 45, 2) * low(f, 170))
    grit = noise(high(f, 220, 2) * low(f, 1300, 1.2) * peak_at(f, 520, 1.0, 1.5))
    beats = 126  # tread blocks per loop, as for the gravel
    chop = 0.35 + 0.65 * np.clip(np.sin(2 * np.pi * beats * turn + 0.5 * np.sin(2 * np.pi * 9 * turn)), 0, 1) ** 1.5
    # packed earth: duller than gravel, with a few crumbs
    save("tyres/roll_dirt", grit * 0.55 * wander(rng, n, 9, .35) + rumble * 0.75 * wander(rng, n, 7, .4) + gravel(rng, n, 420, 9, 1.5) * 0.35, level=0.15, loop=True)
    save("tyres/crunch_dirt", gravel(rng, n, 90, 9, 1.7) * 0.8 + grit * 0.25 * wander(rng, n, 9, .6) + rumble * 0.2, level=0.09, loop=True)
    save("tyres/slide_dirt", grit * wander(rng, n, 16, .4) + gravel(rng, n, 1500, 60, 1.7) * 0.55 + noise(high(f, 1200, 2) * low(f, 5200)) * 0.22 + rumble * 0.5, level=0.18, loop=True)
    # mud: thick slaps and suction, bubbles closing behind the tyre
    slurry = noise(high(f, 90, 2) * low(f, 620, 1.3) * peak_at(f, 240, 1.2, 1.8))
    spatter = noise(high(f, 900, 2) * low(f, 4200))
    suck = np.clip(wander(rng, n, 13, 1.0) - 0.7, 0, None)
    save("tyres/roll_mud", slurry * 0.9 * wander(rng, n, 12, .7) + drops(rng, n, 26, 110, 420, 1.1, .030) * 0.75 + spatter * suck * 0.32 + rumble * 0.45, level=0.17, loop=True)
    save("tyres/slide_mud", slurry * wander(rng, n, 17, .6) + drops(rng, n, 60, 130, 600, 1.2, .022) * 0.6 + spatter * 0.38 * wander(rng, n, 20, .7) + rumble * 0.4, level=0.18, loop=True)
    save("tyres/spin_mud", (slurry * 1.1 + spatter * 0.55 * wander(rng, n, 22, .6)) * chop + drops(rng, n, 85, 150, 800, 1.4, .016) * 0.45 + rumble * 0.35, level=0.19, loop=True)
    # sand: a soft, dense hiss
    hiss = noise(high(f, 700, 2) * low(f, 3600, 1.4) * peak_at(f, 1700, .8, 1.4))
    save("tyres/roll_sand", hiss * 0.55 * wander(rng, n, 7, .4) + noise(high(f, 60, 2) * low(f, 420)) * 0.75 * wander(rng, n, 6, .35), level=0.13, loop=True)
    save("tyres/slide_sand", hiss * 0.95 * wander(rng, n, 14, .35) + noise(high(f, 120, 2) * low(f, 700)) * 0.55, level=0.16, loop=True)
    save("tyres/spin_sand", (hiss + noise(high(f, 120, 2) * low(f, 900)) * 0.7) * chop + rumble * 0.4, level=0.17, loop=True)
    # rock: heavy knocks, and rubber scrubbing over stone
    scrub = noise(high(f, 420, 2) * low(f, 2400, 1.4) * peak_at(f, 980, 1.6, 1.8))
    save("tyres/roll_rock", knocks(rng, n, 30, 130, 520) * 0.9 + gravel(rng, n, 700, 24, 1.8) * 0.5 + rumble * 0.5 * wander(rng, n, 9, .5), level=0.16, loop=True)
    save("tyres/crunch_rock", knocks(rng, n, 9, 110, 420) + gravel(rng, n, 160, 14, 1.9) * 0.45 + scrub * 0.10 * wander(rng, n, 9, .8), level=0.12, loop=True)
    save("tyres/slide_rock", scrub * 0.8 * wander(rng, n, 19, .55) + knocks(rng, n, 22, 160, 700) * 0.6 + gravel(rng, n, 1400, 50, 1.6) * 0.45, level=0.18, loop=True)
    # asphalt: an even hum, and rubber that sticks and slips a thousand times a second
    save("tyres/roll_asphalt", noise(high(f, 180, 2) * low(f, 1500, 1.5) * peak_at(f, 820, 1.4, 2.0)) * 0.65 * wander(rng, n, 5, .15) + rumble * 0.55 * wander(rng, n, 6, .3), level=0.12, loop=True)

    def squeal(cycles, sway, seed):
        r = np.random.default_rng(seed)
        phase = cycles * turn + sum(sway * cycles / 90 * math.sin(k) * np.sin(2 * np.pi * (k * turn + r.random())) / k for k in range(2, 22))
        return sum(np.sin(2 * np.pi * h * phase) * a for h, a in ((1, 1.0), (2, .55), (3, .34), (4, .16), (5, .09)))
    rough = 0.72 + 0.28 * noise(high(f, 20) * low(f, 150))
    save("tyres/slide_asphalt", squeal(2880, .5, 1) * wander(rng, n, 9, .45) * rough + squeal(3390, .6, 2) * 0.55 * wander(rng, n, 7, .8) * rough + noise(high(f, 700, 2) * low(f, 3800)) * 0.30, level=0.13, loop=True)
    # water: wading, and the splash of a wheel hitting it
    wash = noise(high(f, 380, 2) * low(f, 4800, 1.2))
    save("tyres/wade", wash * 0.75 * wander(rng, n, 9, .55) + drops(rng, n, 120, 380, 1900, .8, .012) * 0.6 + noise(high(f, 90, 2) * low(f, 420)) * 0.45 * wander(rng, n, 6, .5), level=0.15, loop=True)
    for i in range(3):
        m = int(1.1 * RATE)
        t = np.arange(m) / RATE
        y = band(rng, 1.1, 220, 5200)[:m] * (np.exp(-t / .11) + 0.35 * np.exp(-((t - .16) / .09) ** 2)) * np.minimum(t / .008, 1)
        y += level(band(rng, 1.1, 60, 260)[:m]) * 0.12 * np.exp(-t / .09)
        rain = np.zeros(m)
        for _ in range(46):
            at = .12 + rng.gamma(2.2, .13)
            if at < 1.0:
                k = np.arange(int(.05 * RATE)) / RATE
                put(rain, np.sin(2 * np.pi * rng.uniform(700, 2600) * (k + 5 * k * k)) * np.exp(-k / .007), at, rng.uniform(.1, .5))
        save(f"tyres/splash_{i + 1}", (y / np.abs(y).max() + rain * .22) * np.minimum((1.1 - t) / .1, 1), peak=0.85)


# ------------------------------------------------------------------ nature
WILD = 22050  # enough for wind and leaves, at half the size


def breeze(rng):
    """24 seconds of light wind, left and right apart: air moving, and leaves answering the gusts a little later."""
    n = 24 * WILD
    f = np.fft.rfftfreq(n, 1 / WILD)
    t = np.arange(n) / n
    gusts = 0.42 + 0.30 * np.sin(2 * np.pi * (2 * t + .1)) + 0.20 * np.sin(2 * np.pi * (5 * t + .55)) + 0.10 * np.sin(2 * np.pi * (11 * t + .3)) + 0.05 * np.sin(2 * np.pi * (23 * t + .8))
    gusts = np.clip(gusts, 0.10, None)
    sides = []
    for side in range(2):
        air = level(shape(rng.normal(0, 1, n), high(f, 90, 2) * low(f, 420, 1) * peak_at(f, 240, 1.0, 1.5)))
        whistle = level(shape(rng.normal(0, 1, n), high(f, 420, 2) * low(f, 1100, 2)))
        leaves = level(shape(rng.normal(0, 1, n), high(f, 1800, 3) * low(f, 6200, 2)))
        flutter = np.repeat(rng.gamma(1.6, 0.6, n // 150 + 1), 150)[:n]
        flutter = shape(flutter, low(f, 60, 1))
        late = np.roll(gusts, int((0.35 + 0.25 * side) * WILD))
        early = np.roll(gusts, int(0.12 * side * WILD))
        sides.append(air * early + whistle * 0.30 * early ** 2 + leaves * 0.34 * late ** 1.7 * np.clip(flutter, 0, None))
    save("nature/breeze", np.stack(sides, 1), level=0.10, loop=True, rate=WILD)


def insects(rng):
    """Grasshoppers in the verge: soft trills, some near, some far."""
    n = 14 * WILD
    y = np.zeros((n, 2))
    for k in range(9):
        pitch, rasp, pan, loud = rng.uniform(4300, 7200), rng.uniform(38, 62), rng.random(), rng.uniform(0.25, 1.0)
        at = int(rng.integers(0, n))
        while at < n + rng.integers(0, n):
            span = int(rng.uniform(0.35, 1.5) * WILD)
            t = np.arange(span) / WILD
            trill = np.sin(2 * np.pi * pitch * t) * np.clip(np.sin(2 * np.pi * rasp * t), 0, 1) ** 2 * np.minimum(t / .08, 1) * np.minimum((t[-1] - t) / .12, 1) * loud
            where = (at + np.arange(span)) % n
            y[where, 0] += trill * math.cos(pan * math.pi / 2)
            y[where, 1] += trill * math.sin(pan * math.pi / 2)
            at += span + int(rng.uniform(0.5, 3.5) * WILD)
    save("nature/insects", y, level=0.05, loop=True, rate=WILD)


def outdoors(rng, y, seconds=0.9):
    """A bird some way off: softer on top, with a faint echo from the trees."""
    n = int((len(y) / RATE + seconds) * RATE)
    y = np.pad(y, (0, n - len(y)))
    t = np.arange(int(seconds * RATE)) / RATE
    tail = rng.normal(0, 1, len(t)) * np.exp(-t / 0.20) * (t > 0.028)
    wet = sg.fftconvolve(y, tail)[:n]
    return sg.lfilter(*sg.butter(1, 5200, "low", fs=RATE), y + wet * 0.30 * np.abs(y).max() / np.abs(wet).max())


def note(start, end, length, bend=0.0, wobble=0.0, rate=28.0, overtone=0.06):
    """One whistled note gliding between two pitches (Hz)."""
    t = np.arange(int(length * RATE)) / RATE
    x = t / length
    pitch = start + (end - start) * x + bend * np.sin(np.pi * x) + wobble * np.sin(2 * np.pi * rate * t)
    turn = np.cumsum(pitch) / RATE * 2 * np.pi
    return (np.sin(turn) + overtone * np.sin(2 * turn)) * np.sin(np.pi * np.clip(x, 0, 1)) ** 0.6


def birds(rng):
    def song(length, notes):
        y = np.zeros(int(length * RATE))
        for at, sound, gain in notes:
            put(y, sound, at, gain)
        return y
    # chickadee: a clear high whistle, then two lower ones
    save("nature/bird_1", outdoors(rng, song(1.5, [(0, note(4050, 3980, .36), 1), (.44, note(3420, 3370, .26), .9), (.74, note(3420, 3350, .30), .85)])), peak=0.7)
    # robin: rolling phrases that rise and fall
    phrases, at = [], 0.0
    for k in range(6):
        up = k % 2 == 0
        phrases.append((at, note(2150 if up else 3050, 3000 if up else 2150, .17, 260, 130, 24), .9))
        phrases.append((at + .18, note(2700, 2250 if up else 2850, .15, -220, 100, 30), .7))
        at += .40 + .05 * rng.random()
    save("nature/bird_2", outdoors(rng, song(2.7, phrases)), peak=0.7)
    # song sparrow: three clear notes and a buzz
    save("nature/bird_3", outdoors(rng, song(1.9, [(.23 * k, note(3650, 3600, .13), 1) for k in range(3)] + [(.72, note(4300, 4250, .42, 0, 520, 62), .55), (1.18, note(3100, 2700, .10), .8), (1.32, note(3500, 3900, .09), .7), (1.45, note(2900, 2600, .16), .8)])), peak=0.7)
    # meadowlark: slow slurred flute, sliding down
    save("nature/bird_4", outdoors(rng, song(1.9, [(0, note(2950, 3350, .30, 120), .9), (.36, note(3500, 2850, .26, 160), 1), (.66, note(2600, 3050, .14, 0), .7), (.84, note(3150, 2300, .20, 220), .9), (1.08, note(2500, 1950, .38, 180), .9)])), peak=0.7)
    # woodpecker drumming on a dry trunk
    y, at = np.zeros(int(1.25 * RATE)), 0.0
    for k in range(17):
        put(y, strike(rng, [(880, 1, .010), (1640, .6, .006), (410, .5, .014)], .07, .5, .0015), at, .45 + .55 * math.sin(math.pi * min(k / 13, 1) ** .7))
        at += .060 - .0009 * k
    save("nature/bird_5", outdoors(rng, y), peak=0.6)
    # raven: two hoarse croaks
    y = np.zeros(int(1.2 * RATE))
    for at, f0, length in ((0, 310, .34), (.50, 290, .38)):
        t = np.arange(int(length * RATE)) / RATE
        turn = np.cumsum(f0 * (1 + .10 * np.sin(np.pi * t / length)) * (1 + .03 * np.sin(2 * np.pi * 31 * t))) / RATE * 2 * np.pi
        croak = sum(np.sin(k * turn + k) * math.exp(-((k * f0 - 1150) / 700) ** 2) for k in range(1, 12))
        croak = croak * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 62 * t))) + band(rng, length, 800, 2200)[:len(t)] * .7
        put(y, croak * np.sin(np.pi * t / length) ** .5, at)
    save("nature/bird_6", outdoors(rng, y, 1.1), peak=0.6)


def mountains(rng):
    """Rocky Mountains: a creek running over stones, and the alarm whistles of marmots."""
    n = 12 * RATE
    f = np.fft.rfftfreq(n, 1 / RATE)
    rush = level(shape(rng.normal(0, 1, n), high(f, 260, 2) * low(f, 1700, 1) * peak_at(f, 620, 0.9, 1.7)))
    hiss = level(shape(rng.normal(0, 1, n), high(f, 1900, 2) * low(f, 5200, 2)))
    y = rush * wander(rng, n, 1.6, 0.22) + hiss * 0.24 * wander(rng, n, 3.0, 0.4) + drops(rng, n, 210, 380, 1500, 1.1, .016) * 0.60 + drops(rng, n, 60, 170, 420, .8, .035) * 0.42
    y = shape(y, low(f, 8000, 4))
    save("nature/creek", y[::2], level=0.13, loop=True, rate=WILD)
    for name, calls in (("marmot_1", ((0, 3050, .11),)), ("marmot_2", ((0, 2900, .09), (.42, 2920, .09), (.80, 2890, .10)))):
        y = np.zeros(int(1.2 * RATE))
        for at, pitch, length in calls:
            put(y, note(pitch * .90, pitch * .97, length, pitch * .10, overtone=.16), at)
        save(f"nature/{name}", outdoors(rng, y, 1.3), peak=0.55)


def plains(rng):
    """Sagebrush plains: a second song of the meadowlark, and a sage thrasher, which strings short notes together without a pause."""
    y = np.zeros(int(2.2 * RATE))
    for at, start, end, length, loud in ((0, 2350, 2700, .26, .9), (.30, 3150, 2950, .16, 1), (.50, 2750, 3300, .13, .8), (.68, 3400, 2450, .24, 1), (.98, 2550, 2900, .10, .7), (1.12, 2850, 2050, .34, .9)):
        put(y, note(start, end, length, 140), at, loud)
    save("nature/meadowlark_2", outdoors(rng, y), peak=0.7)
    y, at = np.zeros(int(4.2 * RATE)), 0.0
    while at < 3.7:
        pitch, times = rng.uniform(2100, 4300), int(rng.integers(1, 4))
        for _ in range(times):
            length = rng.uniform(.05, .12)
            put(y, note(pitch, pitch * rng.uniform(.80, 1.22), length, rng.uniform(-250, 250), rng.uniform(0, 160), rng.uniform(24, 48)), at, rng.uniform(.55, 1))
            at += length + rng.uniform(.015, .05)
        at += rng.uniform(.01, .07)
    save("nature/thrasher", outdoors(rng, y, 1.1), peak=0.6)


def single_hits(rng):
    for i in range(3):
        k = 1 + 0.06 * (i - 1)
        y = np.zeros(int(0.30 * RATE))
        put(y, strike(rng, [(620 * k, .4, .012), (1450 * k, .2, .008)], 0.08, .5), 0.0, 0.45)  # dog teeth, then the driveline takes up
        put(y, strike(rng, [(112 * k, 1.1, .035), (240 * k, .7, .03), (610 * k, .35, .018)], 0.24), 0.045)
        save(f"gearbox/shift_{i + 1}", y, peak=0.8)
    y = np.zeros(int(0.42 * RATE))  # the front axle is coupled: lever, then a heavy dog clutch
    put(y, strike(rng, [(1300, .4, .010), (2300, .3, .006)], .08, .5), 0.0, 0.5)
    put(y, strike(rng, [(96, 1.2, .045), (205, .8, .035), (540, .4, .022), (1180, .15, .012)], .30, .35), 0.10)
    save("gearbox/four_wheel", y, peak=0.8)
    y = np.zeros(int(0.40 * RATE))  # the diff lock: an air valve and a sharp steel click
    t = np.arange(int(0.13 * RATE)) / RATE
    put(y, band(rng, 0.13, 1800, 6000)[:len(t)] * np.exp(-t / .045), 0.0, 0.35)
    put(y, strike(rng, [(310, 1, .030), (760, .8, .026), (1650, .5, .018), (3100, .2, .008), (120, .7, .035)], .28, .6), 0.09)
    save("gearbox/diff_lock", y, peak=0.8)
    y = np.zeros(int(0.62 * RATE))
    for i in range(7):  # the ratchet, closing up as the lever gets heavier
        put(y, strike(rng, [(1450 + 60 * i, .5, .008), (2600, .4, .006), (420, .5, .012)], .06, .6), .045 * i + .0016 * i * i, 0.7 + 0.05 * i)
    put(y, band(rng, 0.42, 300, 1300) * np.hanning(int(0.42 * RATE)), 0.02, 0.8)  # cable and lever creak
    put(y, strike(rng, [(150, 1, .03), (330, .5, .02)], .2, .1), 0.40, 0.8)
    save("handbrake/on", y, peak=0.8)
    y = np.zeros(int(0.42 * RATE))
    put(y, strike(rng, [(1900, .5, .006), (3100, .3, .004)], .05, .6), 0.0, 0.6)  # button
    put(y, band(rng, 0.16, 350, 1500) * np.hanning(int(0.16 * RATE)), 0.03, 0.5)
    put(y, strike(rng, [(210, 1., .03), (640, .6, .02), (1500, .3, .012), (95, .8, .04)], .25, .5), 0.15)
    save("handbrake/off", y, peak=0.8)
    for i in range(3):
        f = (74, 66, 82)[i]
        save(f"chassis/suspension_{i + 1}", strike(rng, [(f, 1.3, .050), (f * 2.4, .6, .032), (310 + 50 * i, .22, .02), (820, .07, .015)], 0.32, .18, .012), peak=0.85)
    for i in range(2):
        y = strike(rng, [(58 + 6 * i, 1.4, .07), (175, .8, .05), (415 + 40 * i, .5, .045), (930, .28, .03), (1710, .12, .02)], 0.5, .5, .010)
        put(y, strike(rng, [(520, .5, .03), (1220, .3, .02)], .2, .2), 0.07, 0.35)
        save(f"chassis/bottom_{i + 1}", y, peak=0.9)
    for i in range(6):  # small stones on the floor pan and inside the arches
        f = math.exp(rng.uniform(math.log(420), math.log(1500)))
        save(f"chassis/stone_{i + 1}", strike(rng, [(f, 1, .010 + .010 * rng.random()), (f * 2.3, .6, .008), (f * 4.1, .35, .005), (170, .35, .016)], 0.14, .7, .0016), peak=0.8)
    for i in range(2):
        n = int(0.75 * RATE)
        t = np.arange(n) / RATE
        y = strike(rng, [(52 + 5 * i, 1.6, .09), (118, 1.0, .07), (263, .7, .05), (590, .4, .04)], 0.75, .4, .02)
        y += band(rng, 0.75, 350, 3800)[:n] * np.exp(-t / .085) * 1.7 * (0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 27 * t)))  # crumpling sheet
        for k in range(9):
            put(y, strike(rng, [(rng.uniform(900, 3600), .3, .02)], .12, .1), 0.05 + rng.random() * 0.4, 0.5)
        save(f"chassis/crash_{i + 1}", y, peak=0.92)


def interface(rng):
    """The starting lamps, checkpoints and results."""
    def tone(f, length, attack=0.004, decay=None, partials=((1, 1.0), (2, .28), (3, .10))):
        t = np.arange(int(length * RATE)) / RATE
        y = sum(a * np.sin(2 * np.pi * f * k * t) for k, a in partials)
        return y * np.minimum(t / attack, 1) * (np.exp(-t / decay) if decay else 1) * np.minimum((length - t) / 0.02, 1)
    horn = ((1, 1.0), (2, .62), (3, .40), (4, .22), (5, .12))
    save("interface/count", tone(440, .22, partials=horn), peak=0.55)
    save("interface/go", tone(880, .75, partials=horn) * np.linspace(1, .55, int(.75 * RATE)), peak=0.62)
    y = np.zeros(int(.62 * RATE))
    put(y, tone(784, .40, decay=.12), 0.0)
    put(y, tone(1175, .50, decay=.16), 0.10)
    save("interface/checkpoint", y, peak=0.55)
    y = np.zeros(int(.70 * RATE))
    put(y, tone(233, .24, partials=horn), 0.0)
    put(y, tone(175, .40, partials=horn), 0.26)
    save("interface/penalty", y, peak=0.55)
    y = np.zeros(int(2.0 * RATE))
    for at, f, length in ((0, 523, .16), (.17, 659, .16), (.34, 784, .16), (.51, 1047, 1.4)):
        put(y, tone(f, length, decay=None if length < 1 else .55, partials=horn), at)
        put(y, tone(f * 1.5 if length > 1 else f / 2, length, decay=None if length < 1 else .55), at, .4)
    save("interface/finish", y, peak=0.6)
    save("interface/click", strike(rng, [(1900, .6, .006), (820, .7, .010), (310, .4, .014)], .07, .3), peak=0.4)
def canyons(rng):
    """Red canyons of the Texas Panhandle: a bobwhite calling its own name, a canyon wren whose whistles tumble down the wall,
    a mockingbird that says everything three or four times, and a slow river on sand."""
    y = np.zeros(int(1.5 * RATE))
    for at, start, end, length, bend, loud in ((0, 1560, 1600, .10, 0, .35), (.32, 1580, 1660, .15, 0, .60), (.58, 1720, 2950, .36, -150, 1)):
        put(y, note(start, end, length, bend, overtone=.12), at, loud)
    save("nature/bobwhite", outdoors(rng, y, 1.3), peak=0.7)
    y, at = np.zeros(int(3.6 * RATE)), 0.0
    for k in range(14):
        f = k / 13
        pitch = 5200 * (1900 / 5200) ** f
        put(y, note(pitch * 1.10, pitch * .86, .10 + .10 * f, 0, 0), at, .65 + .35 * math.sin(math.pi * min(f * 1.2, 1)))
        at += .145 + .13 * f ** 1.5
    save("nature/canyon_wren", outdoors(rng, y, 1.6), peak=0.65)
    y, at = np.zeros(int(5.2 * RATE)), 0.0
    while at < 4.4:
        phrase = [(rng.uniform(1900, 4200), rng.uniform(.72, 1.35), rng.uniform(.05, .15), rng.uniform(-300, 300), rng.choice((0, 0, 180))) for _ in range(int(rng.integers(1, 4)))]
        for _ in range(int(rng.integers(3, 5))):
            for pitch, slide, length, bend, wobble in phrase:
                put(y, note(pitch, pitch * slide, length, bend, wobble, 36), at, rng.uniform(.75, 1))
                at += length + .02
            at += .06
        at += rng.uniform(.10, .22)
    save("nature/mockingbird", outdoors(rng, y[:int(5.0 * RATE)], 1.0), peak=0.6)
    n = 12 * RATE
    f = np.fft.rfftfreq(n, 1 / RATE)
    glide = level(shape(rng.normal(0, 1, n), high(f, 150, 2) * low(f, 780, 1.5) * peak_at(f, 380, 0.9, 1.6)))
    y = glide * wander(rng, n, 1.1, 0.30) + drops(rng, n, 70, 260, 900, .35, .022) * 0.40 + drops(rng, n, 16, 140, 330, .30, .045) * 0.34
    save("nature/river", shape(y, low(f, 5000, 4))[::2], level=0.11, loop=True, rate=WILD)


def desert(rng):
    """The Anza-Borrego Desert at sunrise: a cactus wren that sounds like a car that will not start, a Gambel's quail, a mourning
    dove, and coyotes far away."""
    y, at = np.zeros(int(2.9 * RATE)), 0.0
    for k in range(17):
        length = .085
        t = np.arange(int(length * RATE)) / RATE
        pitch = (720 + 190 * np.sin(np.pi * t / length)) * (1 + .012 * k * math.sin(k))
        turn = 2 * np.pi * np.cumsum(pitch) / RATE
        rasp = sum(np.sin(h * turn + h * h) * math.exp(-((h * 780 - 2300) / 1100) ** 2) for h in range(1, 7))
        rasp = rasp * (.65 + .35 * np.sign(np.sin(2 * np.pi * 88 * t))) + band(rng, length, 1500, 3600)[:len(t)] * .5
        put(y, rasp * np.sin(np.pi * t / length) ** .5, at, .55 + .45 * min(k / 5, 1))
        at += .150
    save("nature/cactus_wren", outdoors(rng, y, 0.9), peak=0.5)
    y = np.zeros(int(1.7 * RATE))
    for at, start, end, length, bend, loud in ((0, 950, 1150, .13, 60, .6), (.20, 1250, 1950, .30, 350, 1), (.60, 1500, 1050, .26, 0, .75), (1.00, 1150, 950, .16, 0, .45)):
        n_ = note(start, end, length, bend, 30, 70, .35)
        put(y, n_ * (.8 + .2 * np.sin(2 * np.pi * 115 * np.arange(len(n_)) / RATE)), at, loud)
    save("nature/quail", outdoors(rng, y, 1.0), peak=0.6)
    y = np.zeros(int(3.6 * RATE))
    for at, start, end, length, bend, loud in ((0, 470, 520, .42, 0, .55), (.40, 520, 640, .30, 120, 1), (.70, 600, 500, .40, 0, .9), (1.45, 505, 490, .50, 0, .85), (2.20, 505, 490, .50, 0, .8), (2.95, 500, 480, .48, 0, .65)):
        put(y, note(start, end, length, bend, 3, 6, .04), at, loud)
    save("nature/mourning_dove", outdoors(rng, y, 1.0), peak=0.55)
    y = np.zeros(int(6.5 * RATE))
    for voice in range(4):
        at, base, loud = .35 * voice, rng.uniform(620, 900), rng.uniform(.6, 1)
        for _ in range(int(rng.integers(3, 7))):  # yips
            length = rng.uniform(.07, .14)
            put(y, note(base * 1.0, base * rng.uniform(1.25, 1.6), length, base * .25, 0, 0, .45), at, loud * .7)
            at += length + rng.uniform(.05, .13)
        for _ in range(2):  # howls that break upwards and waver down
            length = rng.uniform(.8, 1.5)
            if at + length > 6.3:
                break
            put(y, note(base * 1.15, base * 1.05, length, base * rng.uniform(.35, .6), base * .035, rng.uniform(6, 9), .30), at, loud)
            at += length + rng.uniform(.10, .35)
    y = sg.lfilter(*sg.butter(2, 2300, "low", fs=RATE), outdoors(rng, y, 2.2))  # From the far side of the valley.
    save("nature/coyotes", y, peak=0.32)


def challenge(rng):
    """Special challenges: the beat of the last seconds, victory, defeat, and the padlock of a new region."""
    t = np.arange(int(.16 * RATE)) / RATE
    save("interface/tick", (np.sin(2 * np.pi * 980 * t) + .5 * np.sin(2 * np.pi * 1960 * t)) * np.exp(-t / .030) + strike(rng, [(420, .6, .02)], .16, .25)[:len(t)], peak=0.5)

    def brass(f, length, swell=.02):
        t = np.arange(int(length * RATE)) / RATE
        bright = np.minimum(t / (swell * 4), 1) * (.55 + .45 * np.exp(-t / .5))
        y = sum(np.sin(2 * np.pi * f * k * t * (1 + .0008 * math.sin(k))) / k * bright ** (.5 * (k - 1)) for k in range(1, 9))
        return y * np.minimum(t / swell, 1) * np.minimum((length - t) / .12, 1)
    y = np.zeros(int(3.0 * RATE))
    for at, notes, length in ((0, (392, 494, 587), .15), (.19, (392, 494, 587), .15), (.38, (392, 494, 587), .15), (.57, (440, 554, 659), .32), (.95, (587, 740, 880, 294), 1.9)):
        for f in notes:
            put(y, brass(f, length), at, .5)
    for at in (0, .19, .38, .57, .95):
        put(y, strike(rng, [(74, 1.6, .10), (150, .8, .05)], .4, .3, .01), at, .9)
    n = int(1.9 * RATE)
    put(y, band(rng, 1.9, 4500, 12000)[:n] * np.exp(-np.arange(n) / RATE / .55), .95, .5)
    save("interface/won", y, peak=0.72)
    y = np.zeros(int(2.3 * RATE))
    for at, notes, length in ((0, (294, 349, 440), .34), (.40, (277, 330, 415), .34), (.80, (262, 311, 392, 131), 1.3)):
        for f in notes:
            put(y, brass(f * .5, length, .05), at, .5)
    put(y, strike(rng, [(52, 1.8, .30), (98, .8, .15)], 1.2, .2, .02), .80, 1.0)
    save("interface/lost", y, peak=0.70)
    rev = exhaust(np.random.default_rng(1500), 1900, True)[:int(1.1 * RATE)]  # A sample for the engine's slider: one blip of the throttle.
    t = np.arange(len(rev)) / RATE
    turns = np.interp(t, (0, .22, .45, 1.1), (.55, 1.55, 1.45, .50))
    rev = np.interp(np.cumsum(turns) % (len(rev) - 1), np.arange(len(rev)), rev)
    save("interface/rev", level(rev) * np.interp(t, (0, .04, .3, .9, 1.1), (0, .8, 1, .35, 0)), peak=0.75)
    y = np.zeros(int(1.5 * RATE))
    put(y, strike(rng, [(2350, .7, .012), (3900, .4, .007), (610, .8, .020)], .12, .6), 0, .8)
    put(y, strike(rng, [(1480, .8, .020), (2870, .5, .012), (330, 1.0, .035)], .2, .7), .11, 1)
    for k, f in enumerate((587, 880, 1175)):
        t = np.arange(int(1.0 * RATE)) / RATE
        put(y, (np.sin(2 * np.pi * f * t) + .3 * np.sin(4 * np.pi * f * t)) * np.exp(-t / .22) * np.minimum(t / .004, 1), .30 + .09 * k, .55)
    save("interface/unlock", y, peak=0.6)


def swamp(rng):
    """Big Cypress in the wet season: the wail of a limpkin, pig frogs that grunt, a barred owl, a red-shouldered hawk, a Carolina wren,
    an alligator, a chorus of small frogs and cicadas, thunder far away. And what a plank bridge says under a truck."""
    def rich(start, end, length, bend, wobble=0.0, rate=8.0, partials=(1.0, .7, .45, .28, .16)):
        t = np.arange(int(length * RATE)) / RATE
        f = start + (end - start) * t / length + bend * np.sin(np.pi * t / length) + wobble * np.sin(2 * np.pi * rate * t)
        turn = 2 * np.pi * np.cumsum(f) / RATE
        y = sum(a * np.sin((h + 1) * turn + h * h) for h, a in enumerate(partials))
        return y * np.minimum(t / .03, 1) * np.minimum((length - t) / .07, 1).clip(0) ** .7
    y = np.zeros(int(4.6 * RATE))
    for at, length, top, loud in ((0, .85, 1.0, .75), (1.15, 1.0, 1.08, 1), (2.45, .95, 1.04, .9), (3.65, .30, .85, .5), (4.0, .28, .82, .4)):
        put(y, rich(720 * top, 640 * top, length, 430 * top, 16, 11, (1.0, .85, .55, .22, .10)), at, loud)
    save("nature/limpkin", outdoors(rng, y, 2.0), peak=0.6)
    y, at = np.zeros(int(3.4 * RATE)), 0.0
    for k, (grunts, base) in enumerate(((3, 1.0), (2, .86), (3, 1.12))):
        for _ in range(grunts):  # A row of clicks through a wide throat.
            length = rng.uniform(.16, .22)
            t = np.arange(int(length * RATE)) / RATE
            pulse = np.maximum(np.sin(2 * np.pi * np.cumsum(118 * base * (1 - .25 * t / length)) / RATE), 0) ** 6
            raw = pulse * (1 + .5 * rng.normal(0, 1, len(t)))
            f = np.fft.rfftfreq(len(t), 1 / RATE)
            put(y, level(shape(raw, peak_at(f, 330 * base, 1.6, 5) * peak_at(f, 1150 * base, 2.2, 3.5) * low(f, 2200) * high(f, 160, 2))) * np.hanning(len(t)) ** .5, at, .6 + .2 * (k == 0))
            at += length + .07
        at += rng.uniform(.25, .5)
    save("nature/pig_frogs", outdoors(rng, y, 0.8), peak=0.55)
    y = np.zeros(int(4.4 * RATE))
    for at, start, end, length, loud in ((0, 330, 335, .16, .6), (.24, 345, 340, .16, .7), (.50, 350, 340, .15, .7), (.82, 385, 330, .42, 1), (1.75, 330, 335, .16, .6), (1.99, 345, 340, .16, .7), (2.25, 350, 340, .15, .7), (2.58, 390, 345, .36, 1), (2.96, 350, 235, .62, .8)):
        put(y, rich(start, end, length, 12, 5 if length > .5 else 0, 9, (1.0, .30, .12)), at, loud)
    save("nature/barred_owl", outdoors(rng, y, 1.8), peak=0.55)
    y = np.zeros(int(2.9 * RATE))
    for k in range(5):
        put(y, rich(2250, 1750, .30, 900, 0, 0, (1.0, .45, .2)), .50 * k, .75 + .25 * (k % 2))
    save("nature/red_shouldered_hawk", outdoors(rng, y, 1.4), peak=0.5)
    y, at = np.zeros(int(2.5 * RATE)), 0.0
    for _ in range(4):
        for start, end, length in ((3300, 3900, .10), (2500, 2150, .13), (2900, 2450, .13)):
            put(y, note(start, end, length, 120, 0, 0, .10), at, 1)
            at += length + .035
        at += .02
    save("nature/carolina_wren", outdoors(rng, y, 0.9), peak=0.6)
    n = int(3.0 * RATE)
    t, f = np.arange(n) / RATE, np.fft.rfftfreq(n, 1 / RATE)
    throat = np.sin(np.pi * np.clip(t / 2.8, 0, 1)) ** .7
    turn = 2 * np.pi * np.cumsum(52 + 10 * throat) / RATE
    y = sum(np.sin(h * turn + h * h) * a for h, a in ((1, .8), (2, 1), (3, .9), (4, .7), (5, .5), (6, .4), (7, .3), (9, .2)))
    y = y * (.45 + .55 * np.sin(2 * np.pi * 17 * t) ** 2) + shape(rng.normal(0, 1, n), low(f, 420) * high(f, 70, 2)) * 3.0
    save("nature/alligator", outdoors(rng, y * throat, 1.0), peak=0.6)
    for k in range(2):  # Thunder: no crack, only the long roll that the air passes on.
        n = int((8.5 + k) * RATE)
        t, f = np.arange(n) / RATE, np.fft.rfftfreq(n, 1 / RATE)
        swell = np.zeros(n)
        for _ in range(9):
            at, long = rng.uniform(.2, 4.5), rng.uniform(.25, 1.1)
            swell += rng.uniform(.3, 1) * np.where(t > at, np.exp(-(t - at) / long) * np.minimum((t - at) / .10, 1), 0)
        swell = (swell + .25 * np.exp(-((t - 2.5) / 2.2) ** 2)) * np.clip((t[-1] - t) / 2.5, 0, 1)
        y = level(shape(rng.normal(0, 1, n), low(f, 110, 1.4) * high(f, 24, 2))) + .35 * level(shape(rng.normal(0, 1, n), low(f, 330, 2) * high(f, 90, 2)))
        save(f"nature/thunder_{k + 1}", (y * swell)[::2], peak=0.8, rate=WILD)
    n = 14 * WILD
    y, t = np.zeros((n, 2)), np.arange(n) / WILD
    f = np.fft.rfftfreq(n, 1 / WILD)
    for k in range(3):  # cicadas: a hiss with a pitch, rising and falling
        pitch = rng.uniform(4700, 6400)
        hiss = level(shape(rng.normal(0, 1, n), peak_at(f, pitch, 9, 40) * high(f, 3500, 3) * low(f, 7800, 3)))
        rounds, pan = int(rng.integers(3, 6)), rng.random()
        hiss = hiss * (.25 + .75 * (.5 + .5 * np.sin(2 * np.pi * rounds * t / t[-1] + k * 2)) ** 2) * (.7 + .3 * np.sin(2 * np.pi * round(46 * 14) * t / 14))
        y += .22 * hiss[:, None] * np.array((math.cos(pan * math.pi / 2), math.sin(pan * math.pi / 2)))
    for k in range(15):  # green tree frogs, "quank, quank", and cricket frogs, like two marbles knocked together
        clicks, pan, loud = k % 3 == 0, rng.random(), rng.uniform(.25, 1)
        pitch, at = (rng.uniform(3300, 4000), 0.0) if clicks else (rng.uniform(820, 1050), rng.uniform(0, 1))
        while at < 13.4:
            for _ in range(int(rng.integers(8, 20))):
                span = int((.018 if clicks else .14) * WILD)
                q = np.arange(span) / WILD
                call = np.sin(2 * np.pi * pitch * q) * np.exp(-q / .004) if clicks else (np.sin(2 * np.pi * pitch * q) + .8 * np.sin(2 * np.pi * pitch * 2.9 * q)) * (.5 + .5 * np.sin(2 * np.pi * 105 * q)) * np.hanning(span) ** .5
                where = (int(at * WILD) + np.arange(span)) % n
                y[where] += (call * loud)[:, None] * np.array((math.cos(pan * math.pi / 2), math.sin(pan * math.pi / 2))) * (1.3 if clicks else .8)
                at += rng.uniform(.10, .16) if clicks else rng.uniform(.42, .60)
            at += rng.uniform(.8, 4)
    save("nature/swamp_chorus", y, level=0.05, loop=True, rate=WILD)
    n = 3 * RATE
    f = np.fft.rfftfreq(n, 1 / RATE)
    hollow = level(shape(rng.normal(0, 1, n), high(f, 55, 2) * low(f, 420, 2) * peak_at(f, 105, 2.2, 3) * peak_at(f, 215, 2.5, 2.4)))
    save("tyres/roll_planks", knocks(rng, n, 46, 90, 420) * 0.95 + hollow * 0.75 * wander(rng, n, 11, .45) + knocks(rng, n, 20, 420, 1100) * 0.28, level=0.17, loop=True)
    save("tyres/crunch_planks", knocks(rng, n, 7, 85, 300) + knocks(rng, n, 4, 500, 1300) * 0.35 + hollow * 0.06, level=0.11, loop=True)


def other_engines():
    """Their air intake and valve gear are those of the V6: under a hood they hardly differ."""
    for n, (name, engine) in enumerate(ENGINES.items()):
        for i, rpm in enumerate(engine.rpms):
            loud = 0.20 * (0.62 + 0.55 * (rpm / engine.rpms[-1]) ** 0.7)
            save(f"engine/{name}_pull_{rpm}", exhaust(np.random.default_rng(1100 + 50 * n + i), rpm, True, engine), level=loud, loop=True)
            save(f"engine/{name}_coast_{rpm}", exhaust(np.random.default_rng(2100 + 50 * n + i), rpm, False, engine), level=loud, loop=True)


def main():
    for i, rpm in enumerate(RPMS):
        save(f"engine/pull_{rpm}", exhaust(np.random.default_rng(100 + i), rpm, True), level=0.20 * (0.62 + 0.55 * (rpm / 5000) ** 0.7), loop=True)
        save(f"engine/coast_{rpm}", exhaust(np.random.default_rng(200 + i), rpm, False), level=0.20 * (0.62 + 0.55 * (rpm / 5000) ** 0.7), loop=True)
    for i, rpm in enumerate(BAY_RPMS):
        save(f"engine/bay_{rpm}", engine_bay(np.random.default_rng(300 + i), rpm), level=0.16, loop=True)
    other_engines()
    save("engine/starter", starter(np.random.default_rng(1)), peak=0.8)
    save("engine/stop", engine_stop(np.random.default_rng(2)), peak=0.8)
    ground_loops(np.random.default_rng(3))
    trail_loops(np.random.default_rng(8))
    breeze(np.random.default_rng(5))
    insects(np.random.default_rng(6))
    birds(np.random.default_rng(7))
    single_hits(np.random.default_rng(4))
    interface(np.random.default_rng(9))
    mountains(np.random.default_rng(10))
    plains(np.random.default_rng(11))
    canyons(np.random.default_rng(12))
    desert(np.random.default_rng(13))
    swamp(np.random.default_rng(14))
    challenge(np.random.default_rng(15))
    files = sorted(OUT.rglob("*.wav"))
    print(len(files), "sounds,", round(sum(p.stat().st_size for p in files) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
