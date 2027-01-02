"""Tools for recordings, and the scene they are put into: where a truck is, seen from the camera, decides how loud, how
dull, how delayed and on which side it is heard."""
import csv
import json
import subprocess
from pathlib import Path

import numpy as np
import scipy.signal as sg

RATE = 48000
SOUND = 343.0  # Metres a second.
HERE = Path(__file__).resolve().parent
RECORDINGS = HERE / "recordings"
LOG = HERE / "log"
if not (LOG / "barn.csv").exists():
    raise SystemExit("First write down what the trucks do:\n    godot --headless --path . --fixed-fps 60 -s tools/film_log.gd")

# ---------------------------------------------------------------- recordings


def load(path, start=0.0, end=None, channels=1):
    command = ["ffmpeg", "-v", "error", "-ss", str(start)] + (["-t", str(end - start)] if end else [])
    command += ["-i", str(path), "-ac", str(channels), "-ar", str(RATE), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(command, capture_output=True, check=True).stdout, np.float32).astype(float)
    return x if channels == 1 else x.reshape(-1, channels)


def recording(name, start=0.0, end=None, channels=1):
    return load(next(RECORDINGS.glob(name + ".*")), start, end, channels)


def group(name):
    """All recordings of one kind of thing, equally loud, without the silence around them."""
    takes = []
    for path in sorted((RECORDINGS / name).iterdir()):
        x = trim(load(path))
        takes.append(x / (rms(x) + 1e-9) * 0.1)
    return takes


def trim(x, below=-42.0):
    loud = np.where(np.abs(x) > np.abs(x).max() * 10 ** (below / 20))[0]
    return x[max(0, loud[0] - 96) : loud[-1] + 1]


def rms(x):
    return np.sqrt(np.mean(x**2) + 1e-12)


def at(x, positions):
    """The sound between its samples, for playing it faster, slower or along another clock."""
    i = np.clip(positions.astype(int), 1, len(x) - 3)
    t = positions - i
    a, b, c, d = x[i - 1], x[i], x[i + 1], x[i + 2]
    return b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))


def paced(x, speed):
    """Played faster or slower, like a tape."""
    return at(np.pad(x, (0, 8)), np.arange(int(len(x) / speed)) * speed)


# -------------------------------------------------------------------- shaping


def smooth(x, seconds):
    n = max(3, int(seconds * RATE) | 1)
    window = np.hanning(n + 2)[1:-1]
    return sg.fftconvolve(np.pad(x, n // 2, mode="edge"), window / window.sum(), "valid")


def cut(x, hertz, kind="low", order=2):
    """Takes away what is above (`low`) or below (`high`) a frequency."""
    return sg.sosfilt(sg.butter(order, hertz, kind, fs=RATE, output="sos"), x, axis=0)


def even_cut(x, hertz, kind, order=4):
    """The same without moving anything in time."""
    return sg.sosfiltfilt(sg.butter(order, hertz, kind, fs=RATE, output="sos"), x, axis=0)


def lift(x, hertz, db, q=1.0):
    """More or less of the tones around a frequency."""
    a = 10 ** (db / 40)
    w = 2 * np.pi * hertz / RATE
    s = np.sin(w) / 2 / q
    return sg.lfilter(np.array([1 + s * a, -2 * np.cos(w), 1 - s * a]) / (1 + s / a), np.array([1 + s / a, -2 * np.cos(w), 1 - s / a]) / (1 + s / a), x, axis=0)


def fade(x, in_, out):
    n = len(x)
    t = np.arange(n) / RATE
    w = np.sin(np.clip(t / max(in_, 1e-6), 0, 1) * np.clip((n / RATE - t) / max(out, 1e-6), 0, 1) * np.pi / 2) ** 2
    return x * (w[:, None] if x.ndim > 1 else w)


def add(out, x, i, gain=1.0):
    first, last = max(i, 0), min(i + len(x), len(out))
    if last > first:
        out[first:last] += x[first - i : last - i] * gain


def press(x, threshold, ratio, attack=0.006, release=0.14, knee=6.0):
    """A gentle compressor: what sticks out comes closer to the rest."""
    loud = np.abs(x).max(1) if x.ndim > 1 else np.abs(x)
    over = 20 * np.log10(np.maximum(loud, 1e-5)) - threshold
    less = 1 - 1 / ratio
    want = np.where(over < -knee / 2, 0, np.where(over > knee / 2, over * less, (over + knee / 2) ** 2 / (2 * knee) * less))
    step = 64
    want = want[: len(want) // step * step].reshape(-1, step).max(1)
    up, down = np.exp(-step / RATE / attack), np.exp(-step / RATE / release)
    now, turned = 0.0, np.zeros_like(want)
    for i, goal in enumerate(want):
        slow = up if goal > now else down
        now = slow * now + (1 - slow) * goal
        turned[i] = now
    gain = 10 ** (-np.interp(np.arange(len(loud)), np.arange(len(turned)) * step + step / 2, turned) / 20)
    return x * (gain[:, None] if x.ndim > 1 else gain)


def both(x):
    return np.stack([x, x], 1)


def spread(x, side):
    """A sound a little to one side, -1 to 1."""
    return np.stack([x * (1 - side), x * (1 + side)], 1)


def wander(rng, n, amount, every):
    """A value that drifts about by chance, a new goal `every` so many seconds."""
    knots = np.arange(0, n / RATE + every * 2, every)
    return np.interp(np.arange(n) / RATE, knots, rng.normal(0, amount, len(knots)))


def chances(rng, rate):
    """The moments of chance events of which there are `rate` a second. The rate is given for every sample."""
    total = np.cumsum(rate) / RATE
    n = rng.poisson(total[-1]) if total[-1] > 0 else 0
    return np.sort(np.searchsorted(total, rng.uniform(0, total[-1], n)))


# ---------------------------------------------------------------- the picture

# What tools/film_log.gd writes down of every wheel, in this order.
DROP, TREAD, ROLL, SCRUB, SPIN, SINK, WATER, ON_GROUND, DUST, CLODS, SPLASH, GROUND = range(12)
SHOTS = json.loads((LOG / "shots.json").read_text()) if (LOG / "shots.json").exists() else []


def table(name):
    with open(LOG / (name + ".csv")) as file:
        return np.array([[float(v) for v in row] for row in csv.reader(file)])


class Seen:
    """One truck in one shot, from `before` the cut until `after` the next one: everything about it, for every sample."""

    def __init__(self, shot, truck=0, before=0.35, after=0.5):
        self.about = next(s for s in SHOTS if s["shot"] == shot and s["truck"] == truck)
        log = table("%02d_%d" % (shot, truck))
        self.start = self.about["start"]
        self.end = self.start + self.about["seconds"]
        self.pace = self.about["pace"]
        self.first = self.start - before
        self.n = int((self.end + after - self.first) * RATE)
        self.t = self.first + np.arange(self.n) / RATE
        self.times = log[:, 0]
        get = lambda column: np.interp(self.t, self.times, log[:, column])
        self.x, self.y, self.z = (smooth(get(c), 0.05) for c in (1, 2, 3))
        self.speed = np.maximum(smooth(get(4), 0.05), 0)
        self.rpm = smooth(get(5), 0.05)
        self.effort = np.clip(smooth(get(6), 0.06), 0, 1)
        self.brake = get(7)
        self.facing = smooth(get(8), 0.05)  # 1 = its nose points at the camera, -1 = its tail.
        self.wheels = log[:, 9:].reshape(len(log), 4, 12)

    def wheel(self, what, i):
        return np.interp(self.t, self.times, self.wheels[:, i, what])

    def grounds(self):
        return self.about["grounds"]


def place(x, seen, near=6.0, power=0.85, width=0.8, height=0.5, ground=0.45, air=170.0, behind=0.0, most=2.2):
    """What two ears at the camera hear of a sound that moves with a truck. It comes straight and by way of the ground,
    later and lower the further away it is, and the pitch bends by itself as the distance changes. `near` is the distance
    at which it has its own loudness, `height` that of the source, `behind` how far towards the tail it sits."""
    n = seen.n
    x = np.pad(x, (0, max(0, n - len(x))))[:n]
    away = np.maximum(np.sqrt(seen.x**2 + seen.y**2 + seen.z**2) + behind * seen.facing, 1.2)
    camera = np.clip(-seen.y + height + 0.6, 0.3, 3.0)
    by_ground = np.sqrt(away**2 + 4 * height * camera)
    clock = np.arange(n, dtype=float)
    late = lambda metres: at(np.pad(x, (0, 4)), np.clip(clock - metres / SOUND * RATE, 0, n - 1))
    y = late(away) - ground * cut(late(by_ground + 0.15), 2600) * away / by_ground
    clear = (1 - np.clip(away / air, 0, 1)) ** 1.5
    y = (y * clear + cut(cut(y, 1400), 2600) * (1 - clear)) * np.minimum((near / away) ** power, most)
    pan = np.clip(seen.x / np.maximum(away, 1.5) * width, -0.95, 0.95)
    angle = (pan + 1) * np.pi / 4
    shift = pan * 0.00028 * RATE  # One ear hears it first.
    left = at(np.pad(y * np.cos(angle), (0, 4)), np.clip(clock - np.maximum(shift, 0), 0, n - 1))
    right = at(np.pad(y * np.sin(angle), (0, 4)), np.clip(clock + np.minimum(shift, 0), 0, n - 1))
    return np.stack([left, right], 1) * np.sqrt(2)


def answer(rng, x, seconds, level, first=0.02, dull=3000, low=150, echoes=()):
    """What hills, walls or woods send back: late, dull and thin. `echoes` are (seconds, strength, side)."""
    n = int((seconds + first) * RATE)
    t = np.arange(n) / RATE
    shape = (t > first) * np.exp(-6.9 * (t - first) / seconds) * np.minimum((t - first).clip(0) / 0.03, 1)
    e = cut(cut(rng.normal(0, 1, (n, 2)) * shape[:, None], dull), low, "high")
    e /= np.sqrt((e**2).sum(0)) + 1e-9
    for when, strength, side in echoes:
        blur = sg.windows.hann(int(0.012 * RATE))
        add(e, spread(blur / blur.sum(), side), int(when * RATE), strength)
    wide = x.mean(1)[:, None] * 0.5 + x * 0.5
    return in_room(wide, e) * level


def in_room(x, echo):
    return np.stack([sg.fftconvolve(x[:, c], echo[:, c])[: len(x)] for c in (0, 1)], 1)


def barn():
    """The echo of a wooden barn, made of two real rooms cut down to its size."""
    hall = recording("rooms/parking", channels=2)[: int(0.9 * RATE)]
    stairs = recording("rooms/stairs")
    t = np.arange(len(hall)) / RATE
    y = hall * np.exp(-t * 6.9 / 0.55)[:, None]
    n = min(len(stairs), len(y))
    y[:n] += 0.5 * (stairs[:n] * np.exp(-t[:n] * 6.9 / 0.4))[:, None]
    y[: int(0.0035 * RATE)] = 0
    y = cut(cut(y, 5200), 90, "high")
    return y / np.sqrt((y**2).sum(0))
