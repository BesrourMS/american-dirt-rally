#!/usr/bin/env python3
"""Makes the sound of the intro from recordings of real things (needs Python with numpy and scipy, and ffmpeg).

    godot --headless --path . --fixed-fps 60 -s tools/film_log.gd     (what the trucks do, seen from the camera)
    python3 tools/film_sound/make_film_sound.py                       (all of it)
    python3 tools/film_sound/make_film_sound.py launch florida        (only files whose names begin like this)
    python3 tools/film_sound/make_film_sound.py --mix film.wav        (also the whole film in one file, and how loud everything is)

Every shot gets a file for the engine and one for the ground, a little longer than the picture, so that they overlap at the cuts.
They go to assets/audio/film. It prints when each of them has to start: that is the `At` of its cue in Intro.tscn.
"""
import json
import re
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np
from scipy.io import wavfile

import road
from engine import driving, engines, run, strained
from road import pick, piece, ringing
from space import (HERE, ON_GROUND, RATE, Seen, SPIN, add, answer, barn, both, chances, cut, even_cut, fade, in_room, lift, paced, place,
                   press, recording, rms, smooth, spread, table, trim, wander)

OUT = HERE.parents[1] / "assets" / "audio" / "film"
INTRO = HERE.parents[1] / "scenes" / "intro" / "Intro.tscn"
# The groups of the sound settings, and what the faders of their buses say (default_bus_layout.tres).
BUSES = {"engine": -2.5, "vehicle": 0.0, "nature": 0.0, "effect": -4.0}
# How loud everything is, in dB. The engine is the main character: it is louder than the music and than the road.
LEVELS = {
    "valley_engine": 3, "barn_engine": 2.5, "launch_engine": 4.5, "duel_engine": 5, "springs_engine": 5.5, "hairpin_engine": 5.5,
    "sun_engine": 5.5, "wyoming_engine": 6, "texas_engine": 5, "florida_engine": 3.5, "california_engine": 5, "lake_engine": 11, "title_engine": 7,
    "launch_ground": -2.5, "duel_ground": -3, "springs_ground": -4, "hairpin_ground": -4, "sun_ground": -1.5, "wyoming_ground": -3,
    "texas_ground": -3, "florida_water": -3.5, "california_ground": -3, "lake_ground": 1, "title_ground": 2,
    "valley_air": 0, "barn_air": -1, "forest_air": -6, "prairie_air": -5, "canyon_air": -5, "swamp_air": -3, "desert_air": -2.5,
}
VALLEY, LAUNCH, DUEL, SPRINGS, HAIRPIN, SUN, WYOMING, TEXAS, FLORIDA, CALIFORNIA, LAKE, TITLE = 0, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17

made = {}  # Name -> (moment in the film at which it starts, sound, group).
CARS = {}


def chance(name):
    """Every sound has its own dice, which always fall the same way."""
    return np.random.default_rng(zlib.crc32(name.encode()))


def keep(name, start, sound, group):
    sound = sound * 10 ** (LEVELS.get(name, 0) / 20)
    high = np.abs(sound)  # The few peaks that would not fit into a file are rounded off.
    made[name] = (start, np.where(high > 0.85, np.sign(sound) * (0.85 + 0.12 * np.tanh((high - 0.85) / 0.12)), sound), group)


def keep_shot(name, seen, sound, group, early=0.05, late=0.18, longer=0.0):
    """Cuts a shot out of a longer piece of sound: from a little before the picture until a little after it."""
    first = max(int((seen.start - early / 2 - seen.first) * RATE), 0)
    last = min(int((seen.end + longer + late - seen.first) * RATE), len(sound))
    keep(name, seen.first + first / RATE, fade(sound[first:last], early, late), group)


# -------------------------------------------------------------------- trucks


def truck(seen, rng, least, tone=1.0, revs=None, near=6.0, **space):
    """The engine of a truck that drives through a shot. It never works less than `least`, `revs` are points (moment, rpm) where the
    film wants others than the drive had, and `tone` is that of a smaller (> 1) or larger engine."""
    effort = smooth(np.maximum(seen.effort, least) * (1 - 0.6 * np.clip(seen.brake, 0, 1)), 0.05)
    rpm = np.interp(seen.t, *zip(*revs)) if revs else seen.rpm
    slip = np.clip(sum(np.abs(seen.wheel(SPIN, w)) for w in range(4)) / 32, 0, 1)
    rpm = rpm * (1 + slip * wander(rng, seen.n, 0.018, 0.06) + wander(rng, seen.n, 0.007, 0.16))
    front, back = driving(CARS, rpm * tone * seen.pace**0.45, effort, rng)
    nose = np.clip(0.5 + 0.5 * seen.facing, 0, 1)
    y = place(front * np.sqrt(0.55 + 0.45 * nose), seen, near=near, behind=-1.2, height=0.9, **space)
    return (y + place(back * np.sqrt(0.55 + 0.45 * (1 - nose)), seen, near=near, behind=1.6, height=0.4, **space)) * 1.55


def faster(seen, *points):
    """The revs of the drive, times something that changes: an engine that climbs is more exciting than one that hums."""
    share = np.interp(seen.t, *zip(*points))
    return list(zip(seen.t[::480], (seen.rpm * share)[::480]))


def launch():
    rng = chance("launch")
    seen = Seen(LAUNCH)
    revs = [(17.5, 3000), (18.02, 3250), (18.16, 2500), (18.5, 2250), (19.0, 3150), (19.55, 3900), (20.0, 4450), (20.6, 4700)]
    keep_shot("launch_engine", seen, press(truck(seen, rng, 0.8, revs=revs, near=5.0, width=0.6), -14, 2), "engine", 0.03, 0.16)
    keep_shot("launch_ground", seen, press(road.on_the_road(seen, rng, 5.5, (0.5, 1.5, 1.3, 1.5, 1)), -14, 2.5), "vehicle", 0.04, 0.30, 0.05)


def duel():
    rng = chance("duel")
    a, b = Seen(DUEL), Seen(DUEL, 1)
    engine = truck(a, rng, 0.72, revs=faster(a, (19.5, 0.90), (20, 0.91), (22, 1.0), (22.6, 1.02)), near=6.5)
    engine += 0.75 * truck(b, rng, 0.6, 0.96, faster(b, (19.5, 0.93), (20, 0.95), (22, 0.98), (22.6, 1.0)), 6.5)
    keep_shot("duel_engine", a, press(engine, -14, 2), "engine", 0.05, 0.14)
    keep_shot("duel_ground", a, press(road.on_the_road(a, rng, 6.5) + 0.7 * road.on_the_road(b, rng, 6.5), -14, 2.5), "vehicle", 0.05, 0.16)


def springs():
    rng = chance("springs")
    seen = Seen(SPRINGS)
    engine = 0.62 * truck(seen, rng, 0.6, revs=faster(seen, (21.5, 0.97), (22, 0.98), (23.5, 1.02), (24, 1.03)), near=3.2)
    keep_shot("springs_engine", seen, press(engine, -16, 2), "engine", 0.05, 0.14)
    keep_shot("springs_ground", seen, press(road.on_the_road(seen, rng, 3.4, (1.1, 1.15, 1.25, 0.8, 2.6)), -13, 2.5), "vehicle", 0.05, 0.16)


def hairpin():
    """Off the throttle, sideways, and on it again: the one shot in which the engine tells a story of its own."""
    rng = chance("hairpin")
    seen = Seen(HAIRPIN)
    revs = [(23.1, 3800), (23.5, 3500), (24.0, 2700), (24.12, 2550), (24.4, 3100), (25.0, 3900), (25.6, 4450), (26.0, 4700), (26.5, 4800)]
    engine = truck(seen, rng, 0.30, revs=revs, near=9.5)
    ground = road.on_the_road(seen, rng, 9.5, (1, 1.45, 1, 1.6, 1.6))
    rocks = answer(rng, engine + 0.5 * ground, 1.7, 0.10, 0.11, 2200, echoes=((0.31, 0.20, -0.5), (0.47, 0.14, 0.6)))
    keep_shot("hairpin_engine", seen, press(engine + rocks, -14, 2), "engine", 0.05, 0.25)
    keep_shot("hairpin_ground", seen, press(ground, -13, 2.5), "vehicle", 0.05, 0.30)


def into_the_sun():
    rng = chance("sun")
    a, b = Seen(SUN), Seen(SUN, 1)
    engine = truck(a, rng, 0.7, revs=faster(a, (25.5, 1.04), (26, 1.05), (28, 1.10), (28.6, 1.11)), near=11)
    engine += 0.9 * truck(b, rng, 0.72, 0.97, faster(b, (25, 1.05), (29, 1.05)), 11)
    valley = answer(rng, engine, 1.9, 0.13, 0.14, 1900, echoes=((0.42, 0.22, 0.5), (0.66, 0.13, -0.6)))
    keep_shot("sun_engine", a, press(engine + valley, -14, 2), "engine", 0.06, 0.30)
    ground = 0.8 * road.on_the_road(a, rng, 10) + 0.8 * road.on_the_road(b, rng, 10)
    keep_shot("sun_ground", a, press(ground, -14, 2.5), "vehicle", 0.06, 0.25)


def wyoming():
    """It jumps: the tyres fall silent, the engine screams, and two tonnes come down again."""
    rng = chance("wyoming")
    seen = Seen(WYOMING)
    keep_shot("wyoming_engine", seen, press(truck(seen, rng, 0.62, revs=faster(seen, (27, 1.12), (32, 1.12)), near=8.5), -14, 2), "engine", 0.06, 0.16)
    ground = road.on_the_road(seen, rng, 8.5, (1, 1.2, 1, 1.3, 1.9)) + road.in_the_air(seen, 1.1)
    keep_shot("wyoming_ground", seen, press(ground, -12, 2.5), "vehicle", 0.06, 0.2)


def texas():
    rng = chance("texas")
    seen = Seen(TEXAS)
    engine = truck(seen, rng, 0.66, revs=faster(seen, (30, 1.04), (30.5, 1.06), (32.5, 1.13), (33, 1.13)), near=7.0)
    ground = road.on_the_road(seen, rng, 7.0, (1, 1.15, 1, 1.3, 1.3))
    walls = answer(rng, engine + 0.6 * ground, 1.3, 0.10, 0.09, 2400, echoes=((0.19, 0.30, 0.7), (0.35, 0.20, -0.7), (0.55, 0.10, 0.3)))
    keep_shot("texas_engine", seen, press(engine + walls, -14, 2), "engine", 0.06, 0.20)
    keep_shot("texas_ground", seen, press(ground, -13, 2.5), "vehicle", 0.06, 0.22)


def florida():
    """Into the swamp. The water takes the revs down, the engine fights back, and the drops fall on after the cut."""
    rng = chance("florida")
    seen = Seen(FLORIDA)
    revs = faster(seen, (32, 0.80), (32.5, 0.74), (33.1, 0.70), (33.9, 0.80), (35, 0.90), (35.6, 0.92))
    engine = 0.74 * truck(seen, rng, 0.92, 0.95, revs, 5.5)
    water = road.wading(seen, rng, seen.start)
    woods = answer(rng, water, 0.9, 0.06, 0.03, 3200)
    keep_shot("florida_engine", seen, press(cut(engine, 5200), -15, 2), "engine", 0.06, 0.20)
    keep_shot("florida_water", seen, press(water + woods, -12, 2.2), "vehicle", 0.05, 0.50)


def california():
    """Slow motion: everything is a little deeper and there is more air between the sounds."""
    rng = chance("california")
    seen = Seen(CALIFORNIA)
    keep_shot("california_engine", seen, press(truck(seen, rng, 0.72, 1.04, near=7.0), -14, 2), "engine", 0.06, 0.30)
    ground = road.on_the_road(seen, rng, 7.0, (0.9, 1.2, 1, 1.5, 2.0)) + road.in_the_air(seen, 1.5)
    keep_shot("california_ground", seen, press(ground, -12, 2.5), "vehicle", 0.06, 0.30)


def dry_lake():
    rng = chance("lake")
    seen = Seen(LAKE, after=0.9)
    keep_shot("lake_engine", seen, press(truck(seen, rng, 0.34, near=17), -15, 2), "engine", 0.10, 0.5, 0.2)
    keep_shot("lake_ground", seen, press(road.on_the_road(seen, rng, 16, (1, 1.3, 0.6, 1.2, 1)), -14, 2.5), "vehicle", 0.10, 0.5, 0.2)


def title():
    """The dust settles, and five trucks idle under the name of the game."""
    rng = chance("title")
    seen = Seen(TITLE, before=0.1, after=0.6)
    engine = truck(seen, rng, 0.10, near=9)
    for other, tone in ((1, 1.0), (2, 1.05), (3, 0.9), (4, 0.95)):
        engine += 0.8 * truck(Seen(TITLE, other, 0.1, 0.6), rng, 0.1, tone, near=9)
    keep_shot("title_engine", seen, press(engine, -16, 2), "engine", 0.9, 0.5)
    ground = road.on_the_road(seen, rng, 9, (1, 1.3, 0.6, 1, 1)) * np.clip((seen.speed - 0.5) / 1.5, 0, 1)[:, None]
    keep_shot("title_ground", seen, ground, "vehicle", 0.5, 0.5)


def valley():
    """Two trucks far below, and their echo. One hears that somebody is in a hurry long before one sees them."""
    rng = chance("valley")
    early = 2.0  # It takes a second and a half until the camera hears them.
    revs = ([(-2, 2900), (1.5, 3300), (2.6, 3900), (2.75, 3000), (5.4, 3950), (5.9, 3200), (8.3, 3500)],
            [(-2, 2700), (2.0, 2900), (3.9, 4000), (4.05, 3050), (7.0, 4050), (7.2, 3300), (8.3, 3600)])
    far = sum(truck(Seen(VALLEY, k, early, 0.3), rng, 0.5, 1.0, revs[k], 34, air=260)[int(early * RATE):] for k in (0, 1))
    far = far + answer(rng, far, 2.6, 0.35, 0.2, 1500, 90, ((0.55, 0.3, -0.5), (0.8, 0.2, 0.5)))
    t = np.arange(len(far)) / RATE
    keep("valley_engine", 0.0, fade(far * np.interp(t, [0, 2.5, 6, 8, 8.3], [0, 0.25, 0.8, 1.0, 0])[:, None], 0.5, 0.3), "engine")


# ------------------------------------------------------------------ the barn


def barn_engine():
    """Key, starter, the first bangs, and a V6 that wakes up. One recording session, four microphones: over the open hood, by the
    door, behind the axle, before the grille."""
    rng = chance("barn")
    first, last = 11.4, 18.16
    log = table("barn")
    t = np.arange(int(first * RATE), int(last * RATE)) / RATE
    rpm = np.interp(t, log[:, 0], log[:, 1])
    pedal = np.interp(t, log[:, 0], log[:, 2])
    turning = log[np.argmax(log[:, 1] > 20), 0] - 0.01  # The starter turns it from here ...
    catch = log[np.argmax(log[:, 1] > 400), 0]  # ... and here it runs.
    spot = lambda moment: int((moment - first) * RATE)
    after = np.clip(t - catch, 0, 99)
    runs = smooth((t > catch - 0.02).astype(float), 0.05)

    # It hunts for its idle at first, a little up and a little down, like a cold engine does.
    hunting = np.exp(-np.clip(after - 0.35, 0, 99) / 0.5) * (after > 0)
    rpm = smooth(np.maximum(rpm, 230), 0.15) * (1 + hunting * (0.05 * np.sin(2 * np.pi * 3.1 * after) + 0.03 * np.sin(2 * np.pi * 5.3 * t)))
    rpm = np.where(t < catch, 230, np.maximum(rpm, 420))
    effort = smooth(pedal, 0.07)
    layers, rpm = run(CARS, rpm, effort, rng)
    rising = np.clip(smooth(np.gradient(rpm) * RATE, 0.05) / 6000, 0, 1)
    flare = np.exp(-np.clip(after - 0.12, 0, 99) / 0.38) * (after > 0)
    work = np.clip(0.25 + 0.55 * flare + effort + 0.5 * rising, 0, 1.2)
    revs = np.clip(rpm / 3000, 0, 1.2)
    pipe = cut(lift(layers["pipe"], 90, 2.5, 0.8), 34, "high") * runs * (0.50 + 0.55 * work) * (0.75 + 0.25 * revs)
    pipe += 0.35 * layers["coast"] * runs * np.clip(1 - effort * 2, 0, 1) * np.clip((rpm - 850) / 900, 0, 1)
    roar = strained(layers["pull"]) * runs * np.clip(work - 0.15, 0, 1) * (0.35 + 0.65 * revs)
    top = cut(layers["top"], 160, "high") * runs * (0.45 + 0.4 * revs)
    # Before it runs, single cylinders fire, each a little stronger than the one before.
    for early, gain in ((0.25, 0.25), (0.12, 0.45), (0.045, 0.8), (-0.015, 0.9), (-0.07, 0.75)):
        bang = CARS["blip"].x[int(0.42 * RATE):][: int(0.16 * RATE)]
        add(pipe, ringing(bang, 1, 0.05) * np.minimum(np.arange(len(bang)) / 200, 1), spot(catch - early), gain)

    # Solenoid, starter motor and the compression strokes it has to push through; then it lets go and runs down.
    pace = 1.16
    crank = even_cut(recording("engines/starter"), 45, "high")
    crank = crank / rms(crank[int(0.9 * RATE) : int(2.8 * RATE)]) * 0.1
    starter = np.zeros(len(t))
    seconds = (catch + 0.09 - turning) * pace
    add(starter, fade(paced(crank[int(0.60 * RATE) : int((0.60 + seconds) * RATE)], pace), 0.004, 0.05), spot(turning - 0.06), 0.72)
    spin_down = crank[int(3.13 * RATE) : int(3.75 * RATE)]
    add(starter, fade(spin_down / np.abs(spin_down).max() * 0.25, 0.01, 0.3), spot(catch + 0.02), 0.6)
    for k in range(int((catch - turning) / 0.099) - 1):
        push = CARS["idle"].x[int((0.2 + 0.09 * k) * RATE):][: int(0.09 * RATE)]
        add(starter, cut(push, 240) * np.hanning(len(push)), spot(turning + 0.08 + 0.099 * k), 0.055)

    def at_microphones(hood, door, axle, grille):
        points = [(first, hood), (13.97, hood), (14.03, door), (15.47, door), (15.53, axle), (16.97, axle), (17.03, grille), (last, grille)]
        return smooth(np.interp(t, *zip(*points)), 0.05)

    muffled = at_microphones(1, 0.4, 0, 0.55)
    tail_pipe = (cut(pipe, 420) * muffled + pipe * (1 - muffled)) * at_microphones(0.70, 0.80, 1.35, 0.90) * (1 + 0.45 * flare)
    dry = both(0.1 * (1.15 * tail_pipe + roar * at_microphones(0.80, 0.52, 0.28, 1.22)))
    near = 0.1 * top * at_microphones(1.15, 0.42, 0.07, 0.41)
    dry += np.stack([near, np.roll(near, int(0.0004 * RATE))], 1) + starter[:, None] * np.array([1.05, 0.92])
    keys = trim(recording("hits/keys"))
    add(dry, both(keys / np.abs(keys).max() * 0.10), spot(11.45))
    side = at_microphones(0, -0.06, 0.15, 0)
    dry *= np.stack([1 - side, 1 + side], 1)
    y = dry + in_room(dry, barn()) * at_microphones(0.30, 0.26, 0.34, 0.26)[:, None]
    keep("barn_engine", first, fade(press(y, -15, 2.2), 0.02, 0.14), "engine")


# --------------------------------------------------------------- the places


def air(name, start, *parts, in_=0.25, out=0.45, low=80):
    """The air of a place, from (recording, loudness)."""
    takes = [recording("air/" + take, channels=2) for take, _ in parts]
    n = min(map(len, takes))
    y = sum(take[:n] / rms(take) * 0.1 * loud for take, (_, loud) in zip(takes, parts))
    keep(name, start, fade(cut(y, low, "high"), in_, out), "nature")


def places():
    air("valley_air", 0.0, ("mountain_wind", 0.50), ("spruce_wind", 0.40), ("morning_birds", 0.10), in_=1.4, out=1.3, low=70)
    dawn = recording("air/dawn", channels=2)
    barn_ = recording("air/old_barn", channels=2)
    n = min(len(dawn), len(barn_))
    outside = cut(cut(dawn[:n] / rms(dawn), 2200), 300, "high") * 0.016  # Through the gaps between the boards.
    keep("barn_air", 7.6, fade(barn_[:n] / rms(barn_) * 0.042 + outside, 0.5, 0.9), "nature")
    air("forest_air", 17.95, ("forest_road", 0.45))
    air("prairie_air", 27.9, ("prairie_grass", 0.42))
    air("canyon_air", 30.4, ("canyon", 0.42))
    air("swamp_air", 32.35, ("swamp", 0.28))
    air("desert_air", 34.9, ("desert", 0.62))


# -------------------------------------------------------------- the effects


def whoosh(seconds, peak, *parts, from_=-0.7, to=0.7):
    """Sticks and cloths whirled through the air, slowed down until they are as big as a truck. Parts: (recording, pace, loudness, later)."""
    y = np.zeros(int(seconds * RATE))
    for name, pace, loud, later in parts:
        x = recording("whooshes/" + name)
        x = paced(x / np.abs(x).max(), pace)
        add(y, fade(x, 0.03, 0.05), int((peak + later) * RATE) - int(np.argmax(smooth(np.abs(x), 0.05))), loud)
    angle = (np.linspace(from_, to, len(y)) + 1) * np.pi / 4
    return np.stack([y * np.cos(angle), y * np.sin(angle)], 1) * 1.41


def sand(rng, shape, many, loud):
    """Grains that hit something, `many` a second where `shape` is 1."""
    y = np.zeros((len(shape), 2))
    for i in chances(rng, shape * many):
        x = piece(rng, pick(rng, "sand", "sand", "pebble"), rng.uniform(0.006, 0.03), rng.uniform(1.0, 1.9), 0.05)
        add(y, spread(x, rng.uniform(-0.7, 0.7)), i, loud * np.exp(rng.normal(0, 0.6)))
    return y


def gust(name, peak, width):
    """Wind that comes up, is strongest at `peak`, and goes. Weak wind is also dull."""
    x = cut(recording("air/" + name, channels=2), 70, "high")
    x = x / rms(x) * 0.1
    t = np.arange(len(x)) / RATE
    push = np.exp(-np.abs((t - peak) / np.where(t < peak, width * 1.2, width)) ** 1.6)[:, None]
    return (cut(x, 900) * (1 - push**2 * 0.7) + x * push**2 * 0.7) * push


def bell(t, at_, seconds, *tones):
    """What is left of the old sounds, which were all made like this: a few pure tones that shine through the dust."""
    return sum(np.sin(2 * np.pi * f * t) * a * np.exp(-np.clip(t - at_ - 0.45, 0, 9) / seconds) for f, a in tones) * np.clip((t - at_) / 0.45, 0, 1) ** 2


def clock(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def hill(t, peak, width):
    return np.exp(-(((t - peak) / width) ** 2))


def effect(name, start, sound, peak):
    made[name] = (start, sound / np.abs(sound).max() * peak, "effect")


def effects():
    rng = chance("effects")
    # A switch under the dashboard, a relay behind it, and the lamps.
    t = clock(1.5)
    y = np.zeros((len(t), 2))
    for name, late, loud in (("switch", 0.0, 0.55), ("relay", 0.055, 0.9)):
        x = trim(recording("hits/" + name))
        add(y, both(x / np.abs(x).max() * loud), int(late * RATE))
    knock = pick(rng, "rock")
    add(y, both(cut(knock / np.abs(knock).max(), 900) * 0.5), int(0.057 * RATE))
    hum = recording("air/lamp_hum", channels=2)[: len(t)]
    y[: len(hum)] += hum / rms(hum) * 0.03 * (np.clip((t - 0.06) / 0.05, 0, 1) * np.exp(-np.clip(t - 0.1, 0, 9) / 0.45))[: len(hum), None]
    effect("lamps", 8.5, fade(y + 0.5 * in_room(y, barn()), 0.001, 0.2), 0.8)

    t = clock(1.7)
    glass = bell(t, 0.3, 0.3, (1318, 0.5), (1975, 0.4), (2637, 0.3), (3951, 0.12)) * hill(t, 0.75, 0.33)
    swish = cut(whoosh(1.7, 0.75, ("gentle_swish", 0.40, 0.6, 0), ("swish_4", 0.32, 0.4, 0.1), from_=0.75, to=-0.75), 5000)
    effect("light_strip", 9.9, fade(0.30 * both(glass) / np.abs(glass).max() + 0.6 * swish / np.abs(swish).max(), 0.05, 0.3), 0.5)

    t = clock(3.0)
    y = sand(rng, hill(t, 1.15, 0.55), 800, 0.045) + 1.1 * gust("mountain_gust", 1.2, 0.75)[: len(t)]
    y += 0.11 * both(bell(t, 1.0, 0.8, (659.3, 0.5), (988.8, 0.4), (1318.5, 0.35), (1975.5, 0.2)))
    effect("logo_form", 1.6, fade(y, 0.05, 0.5), 0.6)

    t = clock(1.6)
    y = sand(rng, hill(t, 0.55, 0.30), 1500, 0.05) + 1.6 * gust("storm_gust_1", 0.6, 0.35)[: len(t)]
    y += 0.5 * whoosh(1.6, 0.6, ("twirl_2", 0.38, 0.6, 0), ("gentle_swish", 0.42, 0.7, 0.02), from_=-0.6, to=0.8)
    effect("logo_blow", 5.9, fade(y, 0.03, 0.4), 0.65)

    y = whoosh(0.9, 0.32, ("combo_1", 0.40, 0.8, 0), ("classic_swish_2", 0.42, 0.7, 0.02), ("gentle_swish", 0.33, 0.9, -0.02))
    effect("cut_whoosh", 17.7, fade(y, 0.02, 0.25), 0.6)

    # A cloud that swallows the camera, and the stones in it.
    t = clock(2.6)
    y = sand(rng, hill(t, 0.85, 0.38), 1800, 0.05) + 1.5 * gust("storm_gust_2", 0.8, 0.55)[: len(t)]
    for _ in range(16):
        x = paced(pick(rng, "falling", "rubble", "gravel", "stones"), rng.uniform(0.6, 1.0))
        add(y, spread(x, rng.uniform(-0.7, 0.7)), int(rng.normal(0.85, 0.22) * RATE), 0.5)
    boom = recording("hits/boom_2")
    add(y, both(cut(paced(boom / np.abs(boom).max(), 0.6), 220)), int(0.72 * RATE), 0.9)
    effect("dust_wall", 40.2, fade(press(y, -10, 2), 0.1, 0.7), 0.85)

    # Two tonnes of steel dropped into gravel, in a hall.
    t = clock(4.5)
    deep = np.sin(2 * np.pi * (41 * t + 1.6 * (1 - np.exp(-t / 0.05)))) * np.exp(-t / 0.55)
    y = both(0.55 * deep)
    for x, pace, loud, top, late in (
        (recording("hits/boom_1"), 0.62, 1.0, 700, 0), (recording("hits/boom_3"), 0.8, 0.6, 2200, 0.004), (road.TAKES["doors"][6], 0.62, 0.9, 2600, 0),
        (road.TAKES["doors"][9], 0.7, 0.7, 3000, 0.006), (road.TAKES["falling"][10], 0.7, 0.5, 7000, 0.012), (road.TAKES["hull"][1], 0.5, 0.35, 5000, 0)):
        x = trim(x)
        add(y, both(cut(paced(x / np.abs(x).max(), pace), top)), int(late * RATE), loud)
    for _ in range(26):
        add(y, spread(pick(rng, "stones", "falling", "gravel"), rng.uniform(-0.9, 0.9)), int((0.08 + rng.exponential(0.38)) * RATE), 0.16 * np.exp(rng.normal(0, 0.5)))
    hall = recording("rooms/hall", channels=2)
    y += 0.22 * in_room(cut(y, 2500), hall / np.sqrt((hall**2).sum(0)))
    effect("title_hit", 42.0, fade(press(y, -9, 2.2), 0.001, 1.2), 0.92)


# --------------------------------------------------------------------- files


def write(name, sound):
    """Engines and tyres as WAV, which keeps their attack; the long and soft ones as OGG."""
    OUT.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(sound, -1, 1) * 32767).astype(np.int16)
    if made[name][2] in ("engine", "vehicle"):
        wavfile.write(OUT / (name + ".wav"), RATE, pcm)
        return
    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "take.wav"
        wavfile.write(wav, RATE, pcm)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libvorbis", "-q:a", "6", "-map_metadata", "-1", str(OUT / (name + ".ogg"))], check=True)


def starts():
    """When every shot begins, read from the scene."""
    text = INTRO.read_text()
    order = re.findall(r'SubResource\("([^"]+)"\)', re.search(r"^shots = .*$", text, re.M).group(0))
    moments, now = {}, 0.0
    for shot in order:
        moments[shot] = now
        now += float(re.search(r'id="%s"\]\n(?:.*\n)*?seconds = ([\d.]+)' % shot, text).group(1))
    return moments


def main():
    names = [a for a in sys.argv[1:] if not a.startswith("--") and not a.endswith(".wav")]
    CARS.update(engines())
    jobs = (valley, barn_engine, launch, duel, springs, hairpin, into_the_sun, wyoming, texas, florida, california, dry_lake, title, places, effects)
    for job in jobs:
        job()
    moments = starts()
    for name, (start, sound, group) in sorted(made.items(), key=lambda m: m[1][0]):
        if names and not name.startswith(tuple(names)):
            continue
        write(name, sound)
        shot = max((s for s in moments if moments[s] <= start + 0.2), key=moments.get)
        print("%-18s %-8s %5.2f s, peak %.2f, in %s at %.3f" % (name, group, len(sound) / RATE, np.abs(sound).max(), shot, start - moments[shot]))
    if "--mix" in sys.argv:
        from mix import mix
        mix(made, BUSES, moments, sys.argv[sys.argv.index("--mix") + 1])


if __name__ == "__main__":
    main()
