"""Puts the sound of the whole film together as the game does, and says how loud everything is in every shot."""
import re

import numpy as np
import scipy.signal as sg
from scipy.io import wavfile

from space import HERE, RATE, load, smooth

PROJECT = HERE.parents[1]
CEILING = 10 ** (-0.5 / 20)  # Of the limiter on the Master bus.
MUSIC_FADE = 0.25  # Seconds, as in scripts/intro/intro.gd.


def loudness(x):
    """In LUFS, near enough: what the ear makes of it."""
    low = sg.sosfilt(sg.butter(2, 60, "high", fs=RATE, output="sos"), x, axis=0)
    high = sg.sosfilt(sg.butter(1, 1500, "high", fs=RATE, output="sos"), low, axis=0)
    return 10 * np.log10(np.mean((low + 0.58 * high) ** 2) * 2 + 1e-12) - 0.7


def limited(x):
    step = 48
    over = np.maximum(np.abs(x).max(1) / CEILING, 1)
    over = over[: len(over) // step * step].reshape(-1, step).max(1)
    over = np.maximum(over, np.roll(over, -1))
    for i in range(1, len(over)):
        over[i] = max(over[i], 1 + (over[i - 1] - 1) * np.exp(-0.001 / 0.08))
    return x / np.interp(np.arange(len(x)), np.arange(len(over)) * step + step / 2, over)[:, None], 20 * np.log10(over)


def block(text, name):
    """The lines of a resource in a scene file."""
    return re.search(r'id="%s"\]\n((?:.+\n)+)' % name, text).group(1)


def number(lines, name):
    found = re.search(r"^%s = (\S+)" % name, lines, re.M)
    return float(found.group(1)) if found else 0.0


def mix(made, buses, moments, path):
    text = (PROJECT / "scenes" / "intro" / "Intro.tscn").read_text()
    names = list(moments)
    length = moments[names[-1]] + 7.0
    tracks = {group: np.zeros((int(length * RATE), 2)) for group in (*buses, "music")}
    files = {number_: name for name, number_ in re.findall(r'path="res://assets/audio/film/([^"]+)\.\w+" id="([^"]+)"', text)}
    played = set()
    for shot in names:
        for cue in dict.fromkeys(re.findall(r'SubResource\("(%s_cue_\d+)"\)' % shot, text)):
            lines = block(text, cue)
            sound = re.search(r'^sound = ExtResource\("([^"]+)"\)', lines, re.M)
            if not sound or files.get(sound.group(1)) not in made:
                continue
            name = files[sound.group(1)]
            played.add(name)
            _, x, group = made[name]
            first = round((moments[shot] + number(lines, "at")) * RATE)
            x = x[max(0, -first) :]
            room = tracks[group][max(first, 0) :]
            room[: len(x)] += x[: len(room)] * 10 ** ((number(lines, "loudness_db") + buses[group]) / 20)
    for name in made.keys() - played:
        print("No cue plays", name)
    music = load(PROJECT / "assets" / "audio" / "music" / "first_light.ogg", channels=2)[: int(length * RATE)]
    softer = np.zeros(len(tracks["music"]))
    for shot in names:
        softer[int(moments[shot] * RATE) :] = number(block(text, shot), "music_db")
    tracks["music"][: len(music)] = music * 10 ** ((smooth(softer, MUSIC_FADE)[: len(music), None] + buses["effect"]) / 20)
    together = sum(tracks.values())
    final, turned = limited(together)
    print("\n%-20s %6s | " % ("", "all") + " ".join("%7s" % t for t in tracks) + " | engine - music, ground - engine, peak")
    ends = [*list(moments.values())[1:], length - 1.5]
    for shot, end in zip(names, ends):
        part = slice(int(moments[shot] * RATE), int(end * RATE))
        loud = {t: loudness(x[part]) for t, x in tracks.items()}
        row = " ".join("%7.1f" % v if v > -90 else "      -" for v in loud.values())
        more = (loud["engine"] - loud["music"], loud["vehicle"] - loud["engine"], np.abs(together[part]).max())
        print("%5.1f %-14s %6.1f | %s | %6.1f %6.1f %6.2f" % (moments[shot], shot, loudness(final[part]), row, *more))
    share = (turned > 0.3).mean() * 100
    print("The whole film: %.1f LUFS. The limiter takes at most %.1f dB, and works %.1f %% of the time." % (loudness(final), turned.max(), share))
    wavfile.write(path, RATE, (final * 32767).astype(np.int16))
