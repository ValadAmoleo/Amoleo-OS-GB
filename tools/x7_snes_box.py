"""Box textures for the GB X7 menu's SNES mode, which turns the box in 3D: snes/box.asm draws it from these.

BOXES/SNES/<hash>/PAGE007/SCREEN00.BIN, behind the six sides (x7_snes_view.py), in blocks as those. The first block's data:
    0 how many blocks, 1 width, 2 height and 3 depth in texels, 4 a bit for each side that has a zoomed picture
    16 the colours: 110 each for front and back, then 64 each for right, left, top and underside
    968 the name, for sprites: 26 tiles, and 26 below
Then 16 blocks of 20 columns of 224 bytes: 160 columns with the front, and 160 with the back. In each column
    0 the front, 160 the right side lying on its side (a column of it is a row here), 192 the top;
    or the back, the left side and the underside.
A side is 2 texels in, with its edge again around it. Colours count from 1 for front and back, 111 for the sides and 175 for the ends.
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
from pathlib import Path

import numpy as np
from PIL import Image

import x7_snes
from x7_snes_view import DATA, _file, _five, letters

PAGE, LONG, DEEP, EDGE = 7, 156, 28, 2
COLUMNS, ROWS, EACH = 160, 224, 20
NAME_AT, NAME_TILES = 968, 26
RUNS = {"F": (1, 110), "B": (1, 110), "R": (111, 64), "L": (111, 64), "T": (175, 64), "U": (175, 64)}
ORDER = "FBRLTU"                            # of the colours


def _texture(face: Image.Image, width: int, height: int, first: int, colours: int):
    """(rows of indexes with the edge around them, the colours as BGR555)"""
    small = face.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
    small = Image.fromarray(_five(np.asarray(small)))
    few = small.quantize(colours, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    palette = np.array((few.getpalette() or [])[:colours * 3], np.uint8)
    palette = np.concatenate([palette, np.zeros(colours * 3 - len(palette), np.uint8)]).reshape(-1, 3).astype(np.uint16) >> 3
    words = palette[:, 0] | palette[:, 1] << 5 | palette[:, 2] << 10
    return np.pad(np.asarray(few).astype(np.uint8) + first, EDGE, "edge"), words.astype("<u2").tobytes()


def _name(text: str) -> bytes:
    """52 tiles for sprites, in colour 1: the name in the middle of 208 dots."""
    text = "".join(c if 32 <= ord(c) < 127 else "?" for c in text)[:NAME_TILES * 8 // 6]
    dots, font = np.zeros((16, NAME_TILES * 8), np.uint8), letters()
    at = (NAME_TILES * 8 - len(text) * 6) // 2
    for n, c in enumerate(text):
        dots[2:14, at + n * 6:at + n * 6 + 6] = font[ord(c) - 32]
    out = b""
    for row in range(2):
        for tile in range(NAME_TILES):
            for line in np.packbits(dots[row * 8:row * 8 + 8, tile * 8:tile * 8 + 8], axis=1)[:, 0]:
                out += bytes([line, 0])
            out += bytes(16)
    return out


def textures(faces: dict[str, Image.Image], name: str) -> bytes:
    """The file, for faces F, R, B, L, T and U; one marked `missing` has no zoomed picture."""
    front = faces["F"]
    scale = LONG / max(front.size)
    width, height = (max(8, round(n * scale)) for n in front.size)
    deep = [faces[k].width * height / faces[k].height for k in "RL" if not faces[k].info.get("missing")]
    deep += [faces[k].height * width / faces[k].width for k in "TU" if not faces[k].info.get("missing")]
    depth = min(DEEP, max(4, round(sum(deep) / len(deep)))) if deep else round(height * 0.17)
    sizes = {"F": (width, height), "B": (width, height), "R": (depth, height), "L": (depth, height), "T": (width, depth), "U": (width, depth)}
    made = {k: _texture(faces[k], *sizes[k], *RUNS[k]) for k in ORDER}
    head = bytearray(DATA)
    zoomed = sum(1 << n for n, k in enumerate("FRBLTU") if not faces[k].info.get("missing"))
    head[:5] = bytes([17, width, height, depth, zoomed])
    colours = b"".join(made[k][1] for k in ORDER)
    head[16:16 + len(colours)] = colours
    title = _name(name)
    head[NAME_AT:NAME_AT + len(title)] = title
    data = bytes(head)
    for big, side, end in ("FRT", "BLU"):
        bank = np.zeros((COLUMNS, ROWS), np.uint8)
        for key, first, picture in ((big, 0, made[big][0].T), (side, 160, made[side][0]), (end, 192, made[end][0].T)):
            bank[:picture.shape[0], first:first + picture.shape[1]] = picture
        for at in range(0, COLUMNS, EACH):
            data += bank[at:at + EACH].tobytes().ljust(DATA, b"\0")
    return _file(data)


def files(faces: dict[str, Image.Image], name: str) -> dict[str, bytes]:
    return {f"PAGE{PAGE:03d}/SCREEN00.BIN": textures(faces, name)}
