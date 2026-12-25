"""The screenshots at the end of "About this game" (see make_about.py).

A screenshot found online is seldom the size of the console's screen: `native` shrinks it back to
the console's own pixels and says how well that went, and `choose` takes the best few.

GBA cartridges read SYSTEM/SLOT/ABOUT/<system>/<game>.pic: a sector with "SPIC", how many pictures there
are, and their width and height, a byte each; then each picture's pixels, two bytes each (BGR555).
The GB X7 reads them as pages 201 on of the game's manual folder, a single screen each (see
make_x7_manual.py), so its manual viewer can show them.
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
from pathlib import Path

import numpy as np
from PIL import Image

SIZES = {"GB": (160, 144), "GBC": (160, 144), "GBA": (240, 160)}
MOST, FIRST_PAGE = 5, 201
HOST = "https://images.launchbox-app.com/"
TITLES, PLAYS = 2, 4                    # how many of each kind to fetch and choose from
# English is likeliest from these, and then from those nobody gave a region
REGIONS = {name: n for n, name in enumerate(("United Kingdom", "North America", "United States", "World", "Australia", "Oceania", "Canada", "Europe", ""))}


def wanted(pictures: list[list[str]]) -> tuple[list[str], list[str]]:
    """(title screens, gameplay) worth fetching, the likeliest first; pictures: [type, region, file]."""
    near = sorted(pictures, key=lambda p: REGIONS.get(p[1], len(REGIONS)))

    def kind(name, most):                   # other languages only when there is nothing else
        found = [p for p in near if p[0] == name]
        return [p[2] for p in [p for p in found if p[1] in REGIONS] or found][:most]
    return kind("Game Title", TITLES), kind("Gameplay", PLAYS)


def native(picture: Image.Image, size: tuple[int, int]) -> tuple[Image.Image, float] | None:
    """(the picture at the console's size, how blurred it was: 0 not at all), or None when it is another shape."""
    picture, (width, height) = picture.convert("RGB"), size
    if picture.size == size:
        return picture, 0.0
    if picture.size == (256, 224) and size == (160, 144):           # inside a Super Game Boy's border
        return picture.crop((48, 40, 208, 184)), 0.0
    across, down = picture.width / width, picture.height / height
    if across < 1 or down < 1 or not 0.93 < across / down < 1.07:
        return None
    times = round(across)
    even = abs(across - times) < 0.02 and abs(down - times) < 0.02
    if even or min(across, down) >= 3:
        times = max(times, 1)
        cells = np.asarray(picture.resize((width * times, height * times), Image.Resampling.NEAREST))
        cells = cells.reshape(height, times, width, times, 3).swapaxes(1, 2)
        if times >= 3:
            cells = cells[:, :, 1:-1, 1:-1]                         # the edges are where neighbours run together
        cells = cells.reshape(height, width, -1, 3)
        uneven = ((cells.max(2).astype(int) - cells.min(2)).max(2) > 40).mean()
        return Image.fromarray(np.median(cells, 2).astype(np.uint8)), float(uneven) + (0 if even else 0.3)
    return picture.resize(size, Image.Resampling.BOX if min(across, down) >= 2 else Image.Resampling.LANCZOS), 2.0


def greys(picture: Image.Image) -> Image.Image:
    """The four shades of an original Game Boy, whichever four colours they were shown in."""
    light = np.asarray(picture.convert("L")).astype(float)
    levels = np.unique(light)
    if len(levels) > 4:
        levels = np.linspace(light.min(), light.max(), 4)
        for _ in range(20):
            near = np.abs(light[..., None] - levels).argmin(2)
            levels = np.array([light[near == n].mean() if (near == n).any() else levels[n] for n in range(4)])
    near = np.abs(light[..., None] - levels).argmin(2)
    shown = {4: (0, 85, 170, 255), 3: (0, 128, 255), 2: (0, 255)}.get(len(levels), (255,))
    if len(levels) == 3:                                            # which one is missing
        shown = (0, 85 if levels[1] - levels[0] < levels[2] - levels[1] else 170, 255)
    return Image.fromarray(np.array(shown, np.uint8)[near]).convert("RGB")


def opened(path: Path) -> Image.Image | None:
    try:
        with Image.open(path) as picture:
            return picture.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        return None                                                 # not a picture after all


def choose(titles: list[Path], plays: list[Path], system: str, most: int, grey: bool = False) -> list[Image.Image]:
    """The best title screen, then the best of the game itself, none of them twice."""
    out: list[Image.Image] = []

    def take(paths, room):
        found = [native(picture, SIZES[system]) for picture in map(opened, paths) if picture]
        for picture, _ in sorted((f for f in found if f), key=lambda f: round(f[1] * 2)):      # and else as they came
            if room <= 0:
                return
            pixels = np.asarray(picture).astype(int)
            if pixels.std((0, 1)).max() < 6 or any(np.abs(pixels - np.asarray(o)).mean() < 6 for o in out):
                continue                                            # a blank screen, or one we have
            out.append(picture)
            room -= 1
    take(titles, min(1, most))
    take(plays, most - len(out))
    return [greys(p) for p in out] if grey else out


def fitted(picture: Image.Image, system: str) -> Image.Image:
    """A picture of your own: any shape, with black round it if it has to be."""
    size = SIZES[system]
    exact = native(picture, size)
    if exact:
        return exact[0]
    scale = min(size[0] / picture.width, size[1] / picture.height)
    small = picture.convert("RGB").resize((max(1, round(picture.width * scale)), max(1, round(picture.height * scale))), Image.Resampling.LANCZOS)
    out = Image.new("RGB", size)
    out.paste(small, ((size[0] - small.width) // 2, (size[1] - small.height) // 2))
    return out


def slot_file(pictures: list[Image.Image]) -> bytes:
    width, height = pictures[0].size
    out = bytearray((b"SPIC" + bytes((len(pictures), width, height))).ljust(512, b"\0"))
    for picture in pictures:
        five = np.asarray(picture).astype(np.uint16) >> 3
        out += (five[..., 0] | five[..., 1] << 5 | five[..., 2] << 10).astype("<u2").tobytes()
    return bytes(out)


def x7_files(pictures: list[Image.Image]) -> dict[str, bytes]:
    from make_x7_box import encode, encode_grey, encode_plain
    out = {}
    for page, picture in enumerate(pictures, FIRST_PAGE):
        out[f"PAGE{page}C.BIN"] = encode(picture)[0]
        out[f"PAGE{page}S.BIN"] = encode_plain(picture)
        out[f"PAGE{page}G.BIN"] = encode_grey(greys(picture))[0]
    return out


def made(job: tuple) -> dict[str, bytes]:
    """One game's files; at the top level of a module so that other processes can run it."""
    titles, plays, mine, system, most, grey, x7 = job
    pictures = [fitted(p, system) for p in map(opened, mine[:most]) if p] if mine else choose(titles, plays, system, most, grey)
    if not pictures:
        return {}
    if not x7:
        return {".pic": slot_file(pictures)}
    import x7_snes_view
    return x7_files(pictures) | x7_snes_view.shot_files(pictures)       # those are in folders, for SNES mode
