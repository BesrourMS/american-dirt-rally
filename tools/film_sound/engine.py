"""The sound of a running engine, out of recordings of real ones.

A loop that is played faster sounds like a loop that is played faster. So nothing is looped here. Every recording is laid out
along the turning of its own crankshaft, and then played back along another one, in pieces of a few turns that come from
wherever that engine ran about as fast. They join at the same turn of the crank, no two follow each other twice, and the
pitch is hardly ever bent by more than a few percent.
"""
import numpy as np
import scipy.signal as sg

from space import RATE, at, cut, even_cut, lift, recording, smooth, wander

# Which multiples of the engine cycle (two turns) stand out in a recording: six bangs a cycle, or four.
SIX = {3: 0.8, 6: 1, 9: 0.7, 12: 0.8, 15: 0.7, 18: 0.7}
EVEN_SIX = {6: 1, 12: 1, 18: 0.7, 3: 0.1, 24: 0.4}
FOUR = {4: 1, 8: 1, 12: 0.8, 16: 0.5, 2: 0.2, 6: 0.3}
FLAT = {4: 1, 8: 0.8, 6: 0.7, 12: 0.8, 10: 0.5, 2: 0.5, 16: 0.5}
HOOD = {4: 1, 8: 1.3, 12: 1, 16: 0.8, 6: 0.5, 2: 0.2}


def follow(x, lowest, highest, lines, window, jump, top=900, step=0.006):
    """How many cycles a second the engine makes, over time: the value whose multiples fit the spectrum best, and that can
    be reached from the one before."""
    n, hop, size = int(window * RATE), int(0.01 * RATE), RATE * 2
    guesses = np.exp(np.arange(np.log(lowest), np.log(highest), step))
    orders = np.array(list(lines))
    weights = np.array(list(lines.values()), float)
    on = np.clip(np.round(np.outer(guesses, orders) * size / RATE).astype(int), 0, size // 2)
    off = np.clip(np.round(np.outer(guesses, orders + 0.5 * (orders[1] - orders[0])) * size / RATE).astype(int), 0, size // 2)
    fits = []
    for i in range(0, len(x) - n, hop):
        s = np.abs(np.fft.rfft(x[i : i + n] * np.blackman(n), size))
        s = np.log(s + 1e-6 * s.max() + 1e-12)
        floor = sg.medfilt(s[: int(top * size / RATE) + 2], 301)
        s = np.concatenate([np.maximum(s[: len(floor)] - floor, -1), np.zeros(size // 2 + 2 - len(floor))])
        fits.append((s[on] * weights).sum(1) - 0.5 * (s[off] * weights).sum(1))
    fits = np.array(fits)
    reach = int(np.ceil(jump / step))
    cost = np.abs(np.arange(-reach, reach + 1)) * 0.35 / reach * fits.std()
    best, came = fits[0], np.zeros(fits.shape, int)
    for k in range(1, len(fits)):
        options = np.lib.stride_tricks.sliding_window_view(np.pad(best, reach, constant_values=-1e9), 2 * reach + 1) - cost
        came[k] = options.argmax(1) - reach
        best = fits[k] + options.max(1)
    path = [best.argmax()]
    for k in range(len(fits) - 1, 0, -1):
        path.append(path[-1] + came[k][path[-1]])
    return np.arange(len(fits)) * 0.01 + window / 2, guesses[np.array(path[::-1])]


class Engine:
    """A recording, and for every sample of it the bang it belongs to (`bang`, counted from the start) and how many bangs there
    are in a second (`rate`)."""

    def __init__(self, name, span, lowest, highest, lines, strongest, bangs, good, window=0.16, jump=0.06, clean=(30, 12000), steady=7.0):
        start, end = span
        x = even_cut(even_cut(recording("engines/" + name, start, end), clean[0], "high"), clean[1], "low")
        times, cycles = follow(x, lowest, highest, lines, window, jump * 0.6)
        cycles = np.exp(sg.savgol_filter(np.log(cycles), 7, 2))
        turned = np.cumsum(np.interp(np.arange(len(x)) / RATE, times, cycles)) / RATE
        for _ in range(3):  # The strongest line of the spectrum tells where the crank was to a few degrees.
            z = x * np.exp(-2j * np.pi * strongest * turned)
            sos = sg.butter(2, steady, "low", fs=RATE, output="sos")
            z = sg.sosfiltfilt(sos, z.real) + 1j * sg.sosfiltfilt(sos, z.imag)
            turned += np.unwrap(np.angle(z)) / (2 * np.pi * strongest)
        self.bang = turned * bangs
        self.rate = smooth(np.gradient(turned) * RATE, 0.02) * bangs
        loud = np.sqrt(np.maximum(smooth(x**2, 0.18), 1e-12))
        self.x = x / (loud + 1e-4 * loud.max())  # Every moment as loud as any other: how loud it is, is decided later.
        self.good = np.zeros(len(x), bool)
        for a, b in good:
            self.good[int((a - start) * RATE) : int((b - start) * RATE)] = True
        self.good &= np.gradient(self.bang) > 0

    def turns(self, rate, rng, length=(9, 16), joint=3.0, loose=0.05, unit=1):
        """Plays it with `rate` bangs a second, in pieces of `length` bangs."""
        n = len(rate)
        goal = np.cumsum(rate) / RATE
        out = np.zeros(n)
        spots = np.where(self.good)[0][::240]
        spots = spots[spots < len(self.x) - int(0.35 * RATE)]
        speeds = np.log(self.rate[spots])
        used, now = [], 0.0
        while now < goal[-1]:
            long = rng.uniform(*length)
            i = min(np.searchsorted(goal, now), n - 1)
            j = min(int(i + long / max(rate[i], 1) * RATE), n - 1)
            unlike = np.abs(speeds - 0.5 * np.log(rate[i] * rate[j] + 1e-9)) / loose + rng.exponential(1.0, len(spots))
            for u in used:
                unlike += 4 * np.exp(-np.abs(spots - u) / (0.12 * RATE))
            spot = spots[unlike.argmin()]
            used = (used + [spot])[-5:]
            first = (np.round(self.bang[spot] / unit) + (now / unit) % 1) * unit
            end = min(np.searchsorted(goal, now + long + joint), n)
            gone = goal[i:end] - goal[i]
            piece = at(self.x, np.interp(first + gone, self.bang, np.arange(len(self.x))))
            edge = np.clip((long + joint - gone) / joint, 0, 1) * (np.clip(gone / joint, 0, 1) if now else 1)
            out[i:end] += piece * np.sin(edge * np.pi / 2) ** 2
            now += long
        return out

    def bangs(self, rate, rng, loose=0.16, keep=0.45, banks=2, jump=0.06, far=0.30):
        """Plays it bang by bang, one after the other as they were recorded. However fast they come, every bang keeps most of its
        own colour, like in a pipe that stays as long as it is."""
        n = len(rate)
        goal = np.cumsum(rate) / RATE
        out = np.zeros(n + RATE)
        numbers = np.arange(int(np.ceil(self.bang[0])) + 2, int(self.bang[-1]) - 3)
        spots = np.interp(numbers, self.bang, np.arange(len(self.bang))).astype(int)
        good = self.good[spots]
        numbers, spots = numbers[good], spots[good]
        speeds = np.log(self.rate[spots])
        used, j = [], -1
        for k in range(int(goal[-1])):
            i = min(np.searchsorted(goal, k), n - 1)
            off = np.abs(speeds - np.log(rate[i]))
            go = j + 1
            if j < 0 or go >= len(numbers) or numbers[go] != numbers[j] + 1 or off[go] > off.min() + far or rng.random() < jump:
                unlike = off / loose + rng.exponential(0.7, len(numbers)) + 1e6 * ((numbers - k) % banks != 0)
                for u in used:
                    unlike += 3 * np.exp(-np.abs(np.arange(len(numbers)) - u) / 4)
                go = unlike.argmin()
                used = (used + [go])[-5:]
            j = go
            speed = (rate[i] / self.rate[spots[j]]) ** keep
            half = int(RATE / max(self.rate[spots[j]], 20) / speed)
            around = np.arange(-half, half)
            where = i + around
            inside = (where >= 0) & (where < len(out))
            out[where[inside]] += (at(self.x, spots[j] + around * speed) * np.cos(around / half * np.pi / 2) ** 2)[inside]
        return out[:n]


def engines():
    return {
        # A Dodge pickup, recorded at its tail pipe. Its spectrum has the lines of six bangs in two banks of three.
        "idle": Engine("pickup_v6", (0, 2.05), 5.4, 6.4, {12: 1, 15: 1, 18: 1, 3: 0.5, 9: 0.4}, 15, 6, [(0.05, 1.95)], 0.4, 0.01, steady=2),
        "blip": Engine("pickup_v6", (2.1, 4.1), 8, 24, SIX, 6, 6, [(2.2, 3.9)], 0.12, 0.12, (35, 12000), 10),
        "high_blip": Engine("pickup_v6", (6.55, 8.9), 7.5, 28, SIX, 6, 6, [(6.66, 8.5)], 0.12, 0.12, (35, 12000), 10),
        # Another six, pulling hard on a test bench.
        "six": Engine("six_on_the_rollers", (0, 8.79), 17, 40, EVEN_SIX, 6, 6, [(0.1, 1.3), (2.3, 2.75), (3.15, 4.4), (5.3, 5.65), (6.0, 7.7)], 0.14, 0.04, (70, 9000)),
        # A flat engine without a turbo at full throttle, from low revs to high. Its two sides breathe unevenly, which gives it
        # exactly the lines of a V6 whose banks share one pipe. It is the roar of the film.
        "pull": Engine("flat_engine_on_the_rollers", (0, 23.3), 17, 63, FLAT, 4, 4, [(0.2, 17.8)], 0.2, 0.02, (55, 11000)),
        "coast": Engine("exhaust_sweeps", (0, 28.6), 5, 40, FOUR, 4, 4, [(1.6, 7.0), (10.3, 15.4), (20.8, 26.0)], 0.18, 0.05, (35, 12000)),
        # Valve gear, belts and intake of an old pushrod engine with its hood open.
        "top": Engine("hood_open", (0, 18.2), 5, 34, HOOD, 8, 4, [(0.1, 2.9), (3.8, 10.3), (11.4, 17.8)], 0.14, 0.08, (60, 14000)),
    }


def run(engines_, rpm, effort, rng):
    """The layers of one V6, and how fast it really turned: no engine holds its revs to the last one."""
    n = len(rpm)
    rate = smooth(np.maximum(rpm, 120) / 20 * (1 + wander(rng, n, 0.004, 0.07) + wander(rng, n, 0.006, 0.31)), 0.02)
    rpm = rate * 20
    layers = {}
    idle = engines_["idle"].turns(rate, rng, (5, 9), 2.5, 0.3) if rpm.min() < 1100 else np.zeros(n)
    blips = engines_["blip"].bangs(rate, rng) + engines_["high_blip"].bangs(rate, rng)
    idling = np.interp(rpm, [800, 1000], [1, 0])
    layers["pipe"] = idle * np.sqrt(idling) + 0.72 * blips * np.sqrt(1 - idling)
    layers["pull"] = engines_["pull"].turns(np.maximum(rate, 70), rng, (12, 22), 3, 0.045, 2)
    layers["six"] = engines_["six"].turns(np.clip(rate, 105, 260), rng, (12, 20), 3, 0.06) if rpm.max() > 2000 else np.zeros(n)
    layers["coast"] = engines_["coast"].turns(np.clip(rate, 34, 230), rng, (8, 14), 3, 0.07)
    layers["top"] = engines_["top"].turns(np.clip(rate, 38, 230), rng, (8, 14), 3, 0.08)
    return layers, rpm


def strained(x, drive=1.0):
    """Hard work rounds off the peaks."""
    return np.tanh(x * drive + 0.06) / drive - np.tanh(0.06) / drive


def driving(engines_, rpm, effort, rng):
    """The engine of a truck on the road, (from the front, from the tail pipe)."""
    layers, rpm = run(engines_, rpm, effort, rng)
    revs = np.clip(rpm / 4200, 0, 1.15)
    pull = strained(layers["pull"], 0.8)
    front = 1.05 * pull * effort * (0.55 + 0.45 * revs) + 0.24 * layers["six"] * (0.35 + 0.65 * effort) + 0.10 * layers["top"] * (0.5 + 0.5 * revs)
    back = 0.85 * layers["pipe"] * (0.45 + 0.55 * effort) * (1.05 - 0.25 * revs)
    back += 0.34 * layers["coast"] * (1.1 - effort) * (0.4 + 0.6 * revs) + 0.45 * cut(pull, 900) * effort * revs
    loud = (0.55 + 0.45 * effort) * (0.62 + 0.38 * revs) * 0.1
    return cut(front, 90, "high") * loud, cut(lift(back, 95, 3.0, 0.8), 38, "high") * loud
