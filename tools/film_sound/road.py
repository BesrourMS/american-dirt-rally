"""What the wheels do to the road and to the water, out of hundreds of small pieces of recorded gravel, stones, tin and splashes.

Nothing repeats: chance picks the piece, its length, its speed, its loudness and the moment. What the truck does decides how
many there are and how hard they hit.
"""
import numpy as np

from space import (CLODS, DROP, GROUND, ON_GROUND, RATE, SCRUB, TREAD, WATER, add, at, chances, cut, even_cut, fade, group, paced,
                   place, recording, rms, smooth, spread, wander)

KINDS = ("gravel", "pebble", "dirt", "sand", "rock", "stones", "falling", "rubble", "tin", "hull", "body", "doors", "splash", "pool",
         "drop", "mud", "spray", "grass")
TAKES = {kind: group(kind) for kind in KINDS}
# What a ground is made of, how loud it is under a tyre, and how many loose stones it has.
GROUNDS = {
    "mountain_road": ({"gravel": 0.55, "pebble": 0.35, "dirt": 0.1}, 1.0, 1.0),
    "dirt": ({"dirt": 0.45, "gravel": 0.4, "sand": 0.15}, 0.9, 0.7),
    "ranch_road": ({"gravel": 0.45, "dirt": 0.3, "pebble": 0.25}, 0.95, 0.8),
    "red_dirt": ({"dirt": 0.45, "sand": 0.3, "gravel": 0.25}, 0.85, 0.55),
    "desert_road": ({"sand": 0.4, "pebble": 0.35, "dirt": 0.25}, 0.9, 0.7),
    "desert": ({"sand": 0.55, "pebble": 0.25, "dirt": 0.2}, 0.9, 0.5),
    "playa": ({"dirt": 0.5, "sand": 0.5}, 0.7, 0.15),
    "tundra": ({"grass": 0.5, "dirt": 0.3, "gravel": 0.2}, 0.9, 0.4),
    "shortgrass": ({"grass": 0.4, "dirt": 0.4, "gravel": 0.2}, 0.85, 0.3),
    "swamp_floor": ({"mud": 1.0}, 0.7, 0.0),
    "leaf_litter": ({"grass": 0.6, "mud": 0.4}, 0.7, 0.0),
}
ANY = ({"dirt": 0.5, "gravel": 0.5}, 0.9, 0.5)


def pick(rng, *kinds):
    takes = TAKES[kinds[rng.integers(len(kinds))]]
    return takes[rng.integers(len(takes))]


def piece(rng, x, seconds, speed, attack=0.15):
    """A bit of a recording from anywhere in it, with a soft beginning and a long end."""
    need = int(seconds * RATE) * speed
    start = rng.integers(0, int(len(x) - need - 4)) if len(x) > need + 8 else 0
    spots = start + np.arange(min(int(seconds * RATE), int((len(x) - start - 4) / speed))) * speed
    if len(spots) < 64:
        return np.zeros(64)
    t = np.arange(len(spots)) / len(spots)
    return at(x, spots) * np.minimum(t / attack, 1) * (1 - t) ** 0.8


def ringing(x, seconds, damping):
    """The first moments of a hit, damped like sheet metal with mud on it."""
    x = x[: int(seconds * RATE)]
    return x * np.exp(-np.arange(len(x)) / (RATE * damping))


def ground_under(seen, wheel):
    names = seen.grounds()
    index = np.round(seen.wheel(GROUND, wheel)).astype(int)
    stones = np.array([GROUNDS.get(name, ANY)[2] for name in names])[index]
    return (lambda i: GROUNDS.get(names[index[i]], ANY)), stones


def rolling(seen, rng):
    """The body of the sound: a truck that really drives on dirt, never the same piece twice in a row."""
    beds = [even_cut(recording("driving/driving_%d" % i), 70, "high") for i in (1, 2, 3)]
    beds = [bed / rms(bed) * 0.1 for bed in beds]
    out = np.zeros(seen.n + RATE * 2)
    speed = sum(np.abs(seen.wheel(TREAD, w)) * (seen.wheel(ON_GROUND, w) > 0.5) for w in range(4)) / 4
    speed = np.maximum(smooth(speed, 0.04), 0)
    joint = int(0.12 * RATE)
    i = 0
    while i < seen.n:
        bed = beds[rng.choice(3, p=[0.6, 0.2, 0.2])]
        n = int(rng.uniform(0.35, 0.8) * RATE)
        pace = np.clip((speed[i] / 13) ** 0.3, 0.72, 1.35) * rng.uniform(0.94, 1.06)
        start = rng.integers(0, max(1, int(len(bed) - n * pace - 8)))
        edge = np.minimum(np.minimum(np.arange(n), n - np.arange(n)) / joint, 1)
        add(out, at(bed, start + np.arange(n) * pace) * np.sin(edge * np.pi / 2), i)
        i += n - joint
    return out[: seen.n] * (speed / 20) ** 1.15


def crunching(seen, rng):
    """Tyres on loose ground: few heavy crunches at walking pace, many small ones at speed, and whole handfuls torn out of the
    road when a wheel spins or slides."""
    out = np.zeros(seen.n + RATE)
    for w in range(4):
        on = seen.wheel(ON_GROUND, w) > 0.5
        speed = np.abs(seen.wheel(TREAD, w)) * on
        slip = np.clip(np.abs(seen.wheel(SCRUB, w)) * on / 9, 0, 1.6)
        dry = 1 - 0.9 * np.clip(seen.wheel(WATER, w) / 0.15, 0, 1)
        kind, _ = ground_under(seen, w)
        uneven = np.exp(wander(rng, seen.n, 0.28, 0.045) + wander(rng, seen.n, 0.18, 0.21))  # No road is the same for long.
        for i in chances(rng, (6 + np.minimum(speed, 30) * 1.9 + slip * 30) * (speed > 0.25) * dry * uneven):
            parts, loud, _ = kind(i)
            v, s = speed[i], slip[i]
            seconds = np.interp(v, [1, 8, 25], [0.26, 0.11, 0.055]) * rng.uniform(0.6, 1.6) * (1 + 0.9 * s)
            pace = np.interp(v, [1, 10, 30], [0.85, 1.0, 1.18]) * rng.uniform(0.78, 1.28) * (1 - 0.14 * s)
            gain = (0.16 + 0.0105 * min(v, 32) ** 1.15 + 0.38 * s) * loud * np.exp(rng.normal(0, 0.72)) * 0.62
            add(out, piece(rng, pick(rng, rng.choice(list(parts), p=list(parts.values()))), seconds, pace), i, gain)
        for i in chances(rng, (np.clip(speed / 22, 0, 1.4) ** 1.5 * 26 + slip * 30) * dry):  # Single stones jump out from under it.
            y = piece(rng, pick(rng, "stones", "falling"), rng.uniform(0.008, 0.035), rng.uniform(0.85, 1.7), 0.04)
            add(out, cut(y, 900, "high"), i, 0.30 * (kind(i)[2] + 0.12) * np.exp(rng.normal(0, 0.8)))
    return out[: seen.n]


def arches(seen, rng):
    """Stones that the tyres throw against the wheel arches and the floor: most are small, a few are not."""
    out = np.zeros(seen.n + RATE)
    fast = np.clip(seen.speed / 25, 0, 1.4)
    for w in range(4):
        on = seen.wheel(ON_GROUND, w) > 0.5
        slip = np.clip(np.abs(seen.wheel(SCRUB, w)) / 9, 0, 1.5) * on
        loose = ground_under(seen, w)[1] * (1 - np.clip(seen.wheel(WATER, w) / 0.1, 0, 1))
        for i in chances(rng, (fast**1.8 * 4.5 * on + slip * 5.5) * loose):
            size = min(rng.pareto(2.3) + 0.35, 4.0)
            stone = piece(rng, pick(rng, *(["stones"] * 3 + ["falling"] * 2)), rng.uniform(0.02, 0.06), rng.uniform(0.8, 1.5))
            metal = paced(pick(rng, "tin", "tin", "tin", "hull")[: int(0.16 * RATE)], rng.uniform(0.75, 1.5) / (1 + 0.12 * size))
            y = np.zeros(max(len(stone), len(metal)))
            y[: len(stone)] += stone * 0.9
            y[: len(metal)] += cut(ringing(metal, 1, 0.011 + 0.008 * size), 2600)
            add(out, cut(y, np.clip(6200 - 900 * size, 1500, 8000)), i, 0.16 * size * (0.5 + 0.5 * min(seen.speed[i] / 20, 1.2)))
        for i in chances(rng, (fast**2 * 0.55 * on + slip * 0.5) * loose):  # Now and then a big one.
            y = np.zeros(int(0.35 * RATE))
            add(y, pick(rng, "rock"), 0, 1.2)
            add(y, pick(rng, "doors"), 0, 0.8)
            add(out, cut(ringing(y, 0.35, 0.06), 1900), i, rng.uniform(0.5, 1.1))
    return out[: seen.n]


def scattering(seen, rng):
    """Gravel that comes down behind the truck a moment later."""
    out = np.zeros(seen.n + RATE * 2)
    for w in range(4):
        thrown = seen.wheel(CLODS, w) + 0.35 * np.clip(np.abs(seen.wheel(SCRUB, w)) / 8, 0, 1.5) + 0.10 * np.clip(seen.speed / 25, 0, 1)
        thrown = np.clip(thrown, 0, 2) * (seen.wheel(ON_GROUND, w) > 0.5) * (seen.wheel(WATER, w) < 0.05)
        for i in chances(rng, thrown * 11 * (ground_under(seen, w)[1] + 0.15)):
            y = piece(rng, pick(rng, "stones", "falling", "rubble", "pebble"), rng.uniform(0.05, 0.28), rng.uniform(0.8, 1.35), 0.05)
            late = int(rng.uniform(0.18, 0.75) * RATE / seen.pace**0.5)
            add(out, y, i + late, 0.22 * np.exp(rng.normal(0, 0.6)) * min(thrown[i] + 0.3, 1.5))
    return out[: seen.n]


def knocks(seen):
    """When an axle is pushed up hard, and when a wheel comes down again: [moment, wheel, how hard in m/s, has it landed]."""
    found = []
    flight, rest = int(0.10 * 120 / seen.pace), 0.12 / seen.pace**0.7
    for w in range(4):
        up = -np.gradient(seen.wheels[:, w, DROP], 1 / 120) / seen.pace
        on = seen.wheels[:, w, ON_GROUND] > 0.5
        mine = []
        for i in range(flight, len(up) - 2):
            if on[i] and not on[i - flight : i].any() and seen.times[i] >= seen.first:
                mine.append((seen.times[i], w, np.clip(up[i : i + int(0.08 * 120 / seen.pace)].max(), 2.2, 5), True))
        for i in range(2, len(up) - 2):
            is_peak = on[i] and up[i] > 0.55 and up[i] >= up[i - 1] and up[i] > up[i + 1]
            if is_peak and seen.times[i] >= seen.first and all(abs(seen.times[i] - m[0]) > rest * (2 if m[3] else 1) for m in mine):
                mine.append((seen.times[i], w, min(up[i], 3), False))
        found += mine
    return sorted(found)


def springs(seen, rng):
    """Axles that hit their stops, tyres that come down again, and the load bed that answers."""
    out = np.zeros(seen.n + RATE * 2)
    for t, w, hard, has_landed in knocks(seen):
        i = int((t - seen.first) * RATE)
        gain = min(0.10 * hard**1.25, 1.5)
        thud = paced(pick(rng, "doors")[: int(0.5 * RATE)], rng.uniform(0.68, 0.95) / (1 + 0.05 * hard))
        add(out, ringing(cut(thud, 420 + 260 * hard), 1, 0.05 + 0.02 * hard), i, gain * 2.1)
        if hard > 1.0:
            body = pick(rng, "body")
            start = rng.integers(0, max(1, len(body) - int(0.4 * RATE)))
            add(out, ringing(body[start:], 0.35, 0.09), i + int(0.02 * RATE), gain * 0.9)
        if has_landed:
            parts = ground_under(seen, w)[0](min(i, seen.n - 1))[0]
            for _ in range(7):
                y = piece(rng, pick(rng, max(parts, key=parts.get)), rng.uniform(0.1, 0.3), rng.uniform(0.7, 1.0), 0.03)
                add(out, y, i + int(rng.exponential(0.03) * RATE), gain * 1.1)
            add(out, cut(ringing(pick(rng, "doors"), 0.5, 0.1), 300), i, gain * 1.6)
    return out[: seen.n]


def on_the_road(seen, rng, near=6.0, mix=(1, 1, 1, 1, 1)):
    """Everything under a truck. `mix` is how much there is of rolling, crunching, stones in the arches, gravel behind, springs."""
    tyres = 0.62 * cut(rolling(seen, rng) * mix[0], 5200) + 0.85 * crunching(seen, rng) * mix[1]
    y = place(tyres, seen, near=near, height=0.25, width=0.9)
    y += place(arches(seen, rng) * mix[2], seen, near=near, height=0.6)
    y += place(scattering(seen, rng) * mix[3], seen, near=near, behind=3.5, height=0.15, width=1.1)
    y += place(springs(seen, rng) * mix[4], seen, near=near)
    return y * 0.9


def in_the_air(seen, gain):
    """The wind that is left when no wheel touches the ground."""
    down = sum((seen.wheel(ON_GROUND, w) > 0.5) * 0.25 for w in range(4))
    wind = recording("air/storm_rush")[: seen.n]
    wind = cut(cut(wind / rms(wind) * 0.1, 4200), 180, "high")
    wind = np.pad(wind, (0, seen.n - len(wind)))
    return place(wind * (1 - smooth(down, 0.16)) * gain, seen, near=7.0, height=0.8, ground=0)


def wading(seen, rng, entry):
    """A truck that goes into deep water at the moment `entry`."""
    room = seen.n + 4 * RATE
    wall, wheels, floor, drops = np.zeros(room), np.zeros(room), np.zeros(room), np.zeros((room, 2))
    push = np.clip(seen.speed / 7, 0, 1.3)
    # The nose pushes in: two big bodies of water, three sharp splashes, and a thump on the bumper.
    pools = sorted(TAKES["pool"], key=len)[::-1]
    for y, late, gain, pace in ((pools[0], -0.04, 1.0, 0.86), (pools[1], 0.03, 0.8, 1.0), (pick(rng, "splash"), 0.0, 0.9, 0.8),
                                (pick(rng, "splash"), 0.06, 0.7, 1.1), (pick(rng, "splash"), 0.13, 0.6, 0.95)):
        y = paced(y, pace)
        peak = int(np.argmax(smooth(np.abs(y), 0.02)))
        add(wall, fade(y, 0.02, 0.4), int((entry + 0.05 + late - seen.first) * RATE) - peak, gain * 1.7)
    add(wall, ringing(cut(pick(rng, "doors"), 260), 1, 0.08), int((entry - seen.first) * RATE), 1.3)
    # The wall of water before the bumper: slow, heavy gulps, each another one.
    for i in chances(rng, push * 5):
        y = piece(rng, pick(rng, "pool", "pool", "splash"), rng.uniform(0.25, 0.7), rng.uniform(0.55, 0.85), 0.35)
        add(wall, cut(y, 2400), i, 0.62 * np.exp(rng.normal(0, 0.6)))
    for w in range(4):
        wet = seen.wheel(WATER, w) > 0.03
        slip = np.clip(np.abs(seen.wheel(SCRUB, w)) / 8, 0, 1.4) * wet
        roll = np.clip(np.abs(seen.wheel(TREAD, w)) / 12, 0, 1.3) * wet
        lugs = np.cumsum(np.abs(seen.wheel(TREAD, w))) / RATE / 0.42 * seen.pace**0.5
        beat = 1 + 0.45 * np.sin(2 * np.pi * lugs + rng.uniform(0, 6))  # The blocks of a big tyre, one after the other.
        for i in chances(rng, (2 + roll * 9 + slip * 8) * wet * beat):  # What the tyres tear up.
            y = piece(rng, pick(rng, "splash", "pool", "splash", "spray"), rng.uniform(0.06, 0.22), rng.uniform(0.75, 1.3), 0.12)
            add(wheels, y, i, (0.20 + 0.30 * slip[i] + 0.15 * roll[i]) * 1.25 * np.exp(rng.normal(0, 0.75)))
        for i in chances(rng, (1 + slip * 6 + roll * 3) * wet):  # Thrown against the floor of the truck, a big soft drum.
            y = np.zeros(int(0.16 * RATE))
            add(y, piece(rng, pick(rng, "splash", "mud"), rng.uniform(0.05, 0.14), rng.uniform(0.6, 1.0), 0.04), 0, 1.1)
            add(y, ringing(pick(rng, "doors"), 0.14, 0.03), 0, 0.5)
            add(floor, cut(cut(y, 1500), 110, "high"), i, 0.6 * np.exp(rng.normal(0, 0.6)))
        for i in chances(rng, (1.2 + slip * 2.5) * wet):
            y = piece(rng, pick(rng, "mud"), rng.uniform(0.1, 0.3), rng.uniform(0.65, 1.0), 0.06)
            add(wheels, y, i, 0.5 * np.exp(rng.normal(0, 0.5)))
    for i in chances(rng, 6 + 14 * push):  # What comes down again, all around.
        y = piece(rng, pick(rng, "drop", "splash"), rng.uniform(0.03, 0.12), rng.uniform(1.0, 1.7), 0.03)
        add(drops, spread(y, rng.uniform(-0.8, 0.8)), i + int(rng.uniform(0.1, 0.5) * RATE), 0.10 * np.exp(rng.normal(0, 0.7)))
    y = place(0.95 * wall, seen, near=5.5, height=0.2, ground=0.2, behind=-1.8, width=1.0)
    y += place(0.95 * wheels, seen, near=5.5, height=0.2, ground=0.2, width=1.1)
    y += place(0.85 * floor, seen, near=5.5, height=0.4, ground=0.2)
    return y + drops[: seen.n] * 0.9
