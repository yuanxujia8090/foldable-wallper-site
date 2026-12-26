"""Original, deterministic landscape wallpapers. Coordinates are in canvas units."""

import numpy as np
from PIL import Image


def rgb(hexcode):
    return np.array(list(bytes.fromhex(hexcode)), dtype=np.float32)


def blend(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[..., None]


def soft(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def profile(rng, x, persistence=0.57):
    result = np.zeros_like(x)
    for octave in range(11):
        n = 4 * 2**octave
        result += persistence**octave * np.interp(
            x, np.linspace(0, 1, n), rng.normal(size=n)
        )
    return result


def ranges(x, y, rng):
    sky = blend(rgb("91b8c3"), rgb("fff3d7"), y * 2.15 + x * 0.18)
    d = np.hypot((x - 0.703) * 1.414, y - 0.196)
    sky = blend(sky, rgb("ffe5b3"), np.exp(-d * 6) * 0.77)
    sky = blend(sky, rgb("fffde9"), soft((0.062 - d) * 900))
    for i in range(10):
        t = i / 9
        ridge = 0.39 + t * 0.56 + (0.065 + 0.04 * t) * np.sin(x * 6.3 + i * 2.4)
        ridge += 0.036 * profile(rng, x) - 0.09 * abs(x - 0.58)
        h = y - ridge
        shade = blend(rgb("a2b7ad"), rgb("072f3b"), np.float32(t**0.72))
        veil = 0.07 * profile(rng, x, 0.32)
        fog = soft(
            (y - (0.37 + t * 0.55 + 0.051 * np.sin(x * 6.3 + i * 2.4)) - veil * 0.25)
            * 6
        ) * (0.9 - 0.61 * t)
        sky = blend(sky, blend(shade, rgb("f9eed6"), fog), soft(h * 900))
    return sky, 2.0


def strata(x, y, rng):
    phase = rng.uniform(-0.4, 0.4)
    field = y - (0.43 + 0.16 * np.cos(5.3 * x + phase))
    field += 0.085 * np.sin(7 * x + 3.2 * y) + 0.033 * np.sin(13 * x - 5 * y)
    colors = [
        "fff2d8",
        "fbe1b8",
        "f8c38e",
        "f48f68",
        "d85949",
        "9e3c45",
        "502941",
        "192344",
        "0d162f",
    ]
    paper = blend(rgb("f7ddbd"), rgb("fff9e8"), x * 0.64 + y * 0.5)
    for i, col in enumerate(colors):
        dist = (
            field
            - (i - 2) * 0.083
            + 0.045 * np.sin(x * 5.8 + i * 0.79)
            + 0.018 * np.cos(12 * x + 2 * y + i * 0.5)
        )
        # Shallow light from upper left, a raised lip and occlusion below each cut.
        paper = blend(paper, rgb("581a24"), 0.20 * np.exp(-np.abs(dist) * 34))
        relief = (
            rgb(col)
            * (1 - 0.36 * np.exp(-abs(dist) * 64) - 0.12 * np.exp(-abs(dist) * 18))[
                ..., None
            ]
        )
        paper = blend(paper, relief, soft(dist * 1300))
        paper = blend(paper, rgb("fffbe1"), 0.70 * np.exp(-abs(dist + 0.0009) * 1200))
    return paper, 3.2


def silk(x, y, rng):
    phase = rng.uniform(-0.35, 0.35)
    c = blend(rgb("050819"), rgb("132442"), y * 0.55 + x * 0.18)
    for i, color in enumerate(["17769a", "239cba", "70e4d2", "8171ed", "eda2e4"]):
        p = phase + i * 0.48
        h = (
            y
            - 0.59
            - 0.21 * np.sin(5 * x + p)
            - 0.12 * np.cos(8 * x + 1.25 * p)
            + (i - 2) * 0.054
        )
        spread = 0.023 + 0.14 * (0.5 + 0.5 * np.sin(8 * x + 1.4 * p)) ** 2
        s = h / spread
        line = (0.5 + 0.5 * np.cos(88 * s + 30 * x + 4 * np.sin(6 * x + p))) ** 6
        glow = np.exp(-abs(s) * 1.8) * (0.36 + 0.38 * line) + 0.55 * np.exp(
            -abs(h) * 350
        )
        c += glow[..., None] * rgb(color) * (0.51 + 0.33 * np.cos(6 * x + p))[..., None]
    return 255 * (1 - np.exp(-c / 206)), 1.25


def solstice(x, y, rng):
    cx = rng.uniform(0.24, 0.37)
    sea = 0.586
    d = np.hypot((x - cx) * 1.325, y - 0.475)
    paper = blend(rgb("ede4cf"), rgb("f7cf9a"), 0.85 * y + 0.1 * x)
    sun = blend(rgb("d63418"), rgb("ff9d3d"), (y - 0.32) * 3)
    c = blend(paper, sun, soft((0.164 - d) * 1500))
    for i, color in enumerate(["b16342", "8f3b31", "512b2e", "222737"]):
        ridge = (
            0.59
            - (x - 0.58) * (0.76 - 0.086 * i)
            + i * 0.025
            + profile(rng, x, 0.48) * 0.016
        )
        c = blend(c, rgb(color), soft((y - ridge) * 1500))
    water = blend(rgb("446779"), rgb("092134"), (y - sea) * 2.7)
    ripple = np.sin(800 * y + np.sin(y * 37) * 9 + 1.8 * np.cos(x * 19 + y * 51))
    noise = rng.normal(size=y.shape).astype("f")
    sparkle = np.exp(
        -(((x - cx + 0.035 * noise) / (0.036 + (y - sea) ** 2 * 0.52)) ** 2)
    )
    water = blend(
        water, rgb("ffe498"), sparkle * soft((ripple + 0.7 * noise - 0.12) * 6)
    )
    c = blend(c, water, soft((y - sea) * 1100))
    rock = 0.76 + 0.29 * np.sin(x * 4.6) + profile(rng, x) * 0.024
    c = blend(c, rgb("0d1b26"), soft((y - rock - 0.25) * 1000))
    return c, 4.8


RECIPES = {
    "ranges": (
        "mist",
        "nature",
        "Cloud Estuary",
        "云泊",
        "A pale sun above overlapping teal ridges.",
        "淡金色的太阳悬在青色山峦上方，山谷间浮着薄雾。",
        "teal mountains sunrise",
        "青绿 远山 日出",
        True,
    ),
    "strata": (
        "paper",
        "abstract",
        "Ember Cuts",
        "余烬纸谷",
        "Ivory paper descends in coral folds into an indigo valley.",
        "象牙白的纸层向下弯曲，穿过珊瑚红，落入靛蓝色的谷底。",
        "coral ivory layers",
        "珊瑚红 层叠 米白",
        True,
    ),
    "silk": (
        None,
        "dark",
        "Tidal Harmonics",
        "潮汐弦",
        "Fine cyan and lilac filaments cross a midnight field.",
        "青蓝和淡紫色的细丝交叠，穿过深蓝的夜幕。",
        "silk waves aurora",
        "极光 丝绸 蓝紫",
        False,
    ),
    "solstice": (
        None,
        "minimal",
        "Quiet Meridian",
        "日落经线",
        "An orange sun meets the horizon and glints across the sea.",
        "橙红色落日沉入海平面，在海面留下细碎的金光。",
        "print sunset orange sea",
        "版画 夕阳 海面 橙色",
        True,
    ),
}
DRAW = {"ranges": ranges, "strata": strata, "silk": silk, "solstice": solstice}


def render(recipe, seed, size):
    w, h = size
    rng = np.random.default_rng(seed)
    x = np.linspace(0, 1, w, dtype="f")[None, :]
    y = np.linspace(0, 1, h, dtype="f")[:, None]
    pixels, grain = DRAW[recipe](x, y, rng)
    pixels += rng.normal(0, grain, (h, w, 1)).astype("f")
    return Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))
