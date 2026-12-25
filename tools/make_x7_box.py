#!/usr/bin/env python3
"""Make the screens the X7 menu patch's box viewer shows.

    python make_x7_box.py --faces DIR --title "Pokemon Red Version" --roms J:/Games --output OUT

DIR holds front, back, left, right, top and bottom as .png or .jpg. Only the front is needed. Every game folder under
--roms whose name, without [tags], is --title gets its own copy, named by the djb2 hash of
the folder name as the cartridge art is:

    OUT/SYSTEM/SLOT/BOXES/X7/<hash>/SCREEN<face><position>.BIN

face is F R B L T U (front, right, back, left, top, underside). position is Z (the whole
face) or a zoomed screen, A to Y: a 5 by 5 grid, row by row. A spine has only the grid's
first column (A F K P U), and the top and underside only its first row (A to E). A face
with no picture of its own has no zoomed screens, and the cart does not zoom in on it.

Each file is 16 sectors: 8 palettes of 4 colours (64 bytes) and 360 attribute bytes, then
360 tiles (0-255 go in VRAM bank 1 at 8000, the rest in bank 0 at 8800), then the colours
the cart writes line by line (see `encode`), which allow far more than 32 on a screen.

SHADES<face><position>.BIN is the same screen for an original Game Boy (see `encode_grey`).

STEADY<face><position>.BIN and TURNFLAT.BIN are what the cart shows with the line colours
switched off (Select+Start): plain palettes, nothing rewritten while the screen is drawn.

TURNDATA.BIN is what the cart turns the box from: a sector of palettes (for each of front,
right, back and left, 96 bytes: see `turn_data`), then the four faces as 96 pixel tall columns, one byte
a pixel, 37 columns to each block of 7 sectors (one block to each spare WRAM bank), then
a sector each for the top and the underside (see `end_tiles`), which show as it tilts.

TURNGREY.BIN is the same for an original Game Boy: the top and underside first, then the
columns packed four pixels to a byte, 21 to a sector, in the order they are needed. The
cart reads the ones it wants each time, having no memory to keep them in.
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import gbc_art
import x7_icons
import x7_snes_box
import x7_snes_view

FACES = {"F": "front", "R": "right", "B": "back", "L": "left", "T": "top", "U": "bottom"}
SCREEN_W, SCREEN_H, TILES, GRID, ZOOM_WIDTH = 160, 144, 360, 5, 480
GRIDS = {"F": (GRID, GRID), "B": (GRID, GRID), "R": (1, GRID), "L": (1, GRID), "T": (GRID, 1), "U": (GRID, 1)}  # columns, rows
WEIGHT = np.array([2.0, 4.0, 1.0])
TURN_HEIGHT = 96
TURN_WIDTHS = {"F": 93, "R": 16, "B": 93, "L": 16}     # in this order in TURNDATA.BIN
TURN_BANKS, BANK_COLUMNS = 6, 37
ENDS, END_SIZE = "TU", (96, 16)


def _four(pixels: np.ndarray) -> np.ndarray:
    """The four colours (5-bit levels) that best serve these pixels."""
    values = pixels.astype(float)
    order = values @ WEIGHT
    ranked = values[np.argsort(order, kind="stable")]
    # start from the ends and two points between, so black text and white paper survive
    centres = ranked[[0, len(ranked) // 3, 2 * len(ranked) // 3, len(ranked) - 1]].copy()
    for _ in range(6):
        nearest = (((values[:, None] - centres[None]) ** 2) * WEIGHT).sum(2).argmin(1)
        for k in range(4):
            if (nearest == k).any():
                centres[k] = values[nearest == k].mean(0)
    return np.rint(centres * 31 / 255).astype(int)


def _fit_screen(rgb: np.ndarray):
    """Eight palettes for the whole screen: the start the line by line colours work from."""
    tiles = rgb.reshape(18, 8, 20, 8, 3).swapaxes(1, 2).reshape(TILES, 64, 3)
    order = np.argsort(tiles.mean(1) @ WEIGHT, kind="stable")
    choice = np.zeros(TILES, int)
    for n, group in enumerate(np.array_split(order, 8)):
        choice[group] = n
    palettes = np.zeros((8, 4, 3), int)
    for _ in range(4):
        for n in range(8):
            if (choice == n).any():
                palettes[n] = _four(tiles[choice == n].reshape(-1, 3))
        shown = palettes * 255 / 31
        distance = (((tiles[:, :, None, None] - shown[None, None]) ** 2) * WEIGHT).sum(4)
        choice = distance.min(3).sum(1).argmin(1)
    return palettes, choice


# While it waits for a button the cart rewrites palette y % 8 just before line y, so each
# palette holds new colours every 8 lines. SEGMENT[p, y]: which of them palette p has on y.
SEGMENT = np.maximum(0, (np.arange(SCREEN_H)[None] - np.arange(8)[:, None]) // 8)
CHUNKS = (48, 48, 47)          # lines 1 to 143, as many to each sector of the file's tail


def _match(rgb: np.ndarray, colours: np.ndarray):
    """Each tile's palette and each pixel's shade, the best these line colours allow."""
    shown = colours[np.arange(8)[:, None], SEGMENT] * 255 / 31          # palette, line, 4, rgb
    error = np.stack([(((rgb - shown[p, :, s][:, None]) ** 2) * WEIGHT).sum(2)
                      for p in range(8) for s in range(4)]).reshape(8, 4, SCREEN_H, SCREEN_W)
    best = error.min(1)                                                  # palette, y, x
    choice = best.reshape(8, 18, 8, 20, 8).sum((2, 4)).argmin(0)        # tile row, column
    wide = choice.repeat(8, 0).repeat(8, 1)
    shades = np.take_along_axis(error, wide[None, None], 0)[0].argmin(0)
    return choice, wide, shades


def encode(picture: Image.Image) -> tuple[bytes, Image.Image]:
    """A 160 x 144 picture as the file the cart loads, and what it will look like.

    Sector 0: each palette's first colours and the 360 attribute bytes. Sectors 1-12: the
    tiles. Sectors 13-15: the palette rewritten before each of lines 1 to 143."""
    rgb = np.asarray(picture.convert("RGB"), dtype=float)
    palettes, start = _fit_screen(rgb)
    segments = SEGMENT.max() + 1
    colours = np.repeat(palettes[:, None], segments, 1).astype(float)    # palette, segment, 4, rgb
    wide = start.reshape(18, 20).repeat(8, 0).repeat(8, 1)
    for p in range(8):                                   # each stretch its own four colours
        for s in range(segments):
            pixels = rgb[(SEGMENT[p] == s)[:, None] & (wide == p)]
            if len(pixels):
                colours[p, s] = _four(pixels)
    lines = np.arange(SCREEN_H)[:, None]
    for _ in range(8):
        choice, wide, shades = _match(rgb, colours)
        key = (wide * segments + SEGMENT[wide, lines]) * 4 + shades
        count = np.bincount(key.ravel(), minlength=8 * segments * 4)
        total = np.stack([np.bincount(key.ravel(), rgb[:, :, c].ravel(), 8 * segments * 4) for c in range(3)], 1)
        means = np.rint(total / np.maximum(count, 1)[:, None] * 31 / 255).reshape(colours.shape)
        colours = np.where(count.reshape(8, segments, 4, 1) > 0, means, colours)
    choice, wide, shades = _match(rgb, colours)
    colours = colours.astype(int)

    word = lambda four: b"".join(int(r | g << 5 | b << 10).to_bytes(2, "little") for r, g, b in four)
    head = bytearray(b"".join(word(colours[p, 0]) for p in range(8)))
    head += bytes(int(n) | (0x08 if i < 256 else 0) for i, n in enumerate(choice.ravel()))
    bits = 1 << np.arange(7, -1, -1)
    rows = shades.reshape(18, 8, 20, 8).swapaxes(1, 2).reshape(TILES, 8, 8)
    data = np.stack([((rows >> bit) & 1) @ bits for bit in (0, 1)], axis=2).astype(np.uint8).tobytes()
    tail, y = bytearray(), 1
    for count in CHUNKS:
        tail += b"".join(word(colours[n % 8, SEGMENT[n % 8, n]]) for n in range(y, y + count)).ljust(512, b"\0")
        y += count

    preview = colours[wide, SEGMENT[wide, lines], shades] * 255 // 31
    return (bytes(head).ljust(512, b"\0") + data.ljust(12 * 512, b"\0") + bytes(tail),
            Image.fromarray(preview.astype(np.uint8)))


def encode_plain(picture: Image.Image) -> bytes:
    """STEADY<face><position>.BIN: the same screen with the line colours switched off, so
    eight palettes for the whole picture. The first 13 sectors of a SCREEN file's layout."""
    rgb = np.asarray(picture.convert("RGB"), dtype=float)
    palettes, choice = _fit_screen(rgb)
    tiles = rgb.reshape(18, 8, 20, 8, 3).swapaxes(1, 2).reshape(TILES, 64, 3)
    shown = palettes[choice] * 255 / 31
    shades = (((tiles[:, :, None] - shown[:, None]) ** 2) * WEIGHT).sum(3).argmin(2).reshape(TILES, 8, 8)
    head = bytearray(b"".join(int(r | g << 5 | b << 10).to_bytes(2, "little") for r, g, b in palettes.reshape(-1, 3)))
    head += bytes(int(n) | (0x08 if i < 256 else 0) for i, n in enumerate(choice))
    bits = 1 << np.arange(7, -1, -1)
    data = np.stack([((shades >> bit) & 1) @ bits for bit in (0, 1)], axis=2).astype(np.uint8).tobytes()
    return bytes(head).ljust(512, b"\0") + data.ljust(12 * 512, b"\0")


def _greys(picture: Image.Image) -> np.ndarray:
    """Dithered to the four shades, 0 white to 3 black."""
    shades = Image.new("P", (1, 1))
    shades.putpalette([v for level in (255, 170, 85, 0) for v in (level,) * 3] + [0] * 756)
    dithered = picture.convert("L").convert("RGB").quantize(palette=shades, dither=Image.Dither.FLOYDSTEINBERG)
    return np.asarray(dithered) & 3


def encode_grey(picture: Image.Image) -> tuple[bytes, Image.Image]:
    """The same screen for an original Game Boy: 360 tiles in four shades, dithered.

    0 is white and 3 black. 12 sectors; the tiles are in screen order, which is also the
    order they are loaded in (see `grey_box` in screen.asm)."""
    pixels = _greys(picture)
    rows = pixels.reshape(18, 8, 20, 8).swapaxes(1, 2).reshape(TILES, 8, 8)
    bits = 1 << np.arange(7, -1, -1)
    data = np.stack([((rows >> bit) & 1) @ bits for bit in (0, 1)], axis=2).astype(np.uint8).tobytes()
    return data.ljust(12 * 512, b"\0"), Image.fromarray((255 - 85 * pixels).astype(np.uint8)).convert("RGB")


def screens(faces: dict[str, Image.Image]):
    """(name, 160 x 144 picture) for every screen of a box."""
    height = faces["F"].height          # every face is drawn to the front's scale
    for letter, face in faces.items():
        scale = SCREEN_H / height
        if face.width * scale > SCREEN_W:
            scale = SCREEN_W / face.width
        small = face.resize((max(1, round(face.width * scale)), max(1, round(face.height * scale))),
                            Image.Resampling.LANCZOS)
        view = Image.new("RGB", (SCREEN_W, SCREEN_H))
        view.paste(small, ((SCREEN_W - small.width) // 2, (SCREEN_H - small.height) // 2))
        yield letter + "Z", view
        if face.info.get("missing"):
            continue
        zoom = ZOOM_WIDTH / faces["F"].width        # the same for every face, unless it would not fit across its grid
        columns, rows = GRIDS[letter]
        zoom = min([zoom] + [SCREEN_W / face.width] * (columns == 1) + [SCREEN_H / face.height] * (rows == 1))
        large = face.resize((max(1, round(face.width * zoom)), max(1, round(face.height * zoom))), Image.Resampling.LANCZOS)
        # what is smaller than the screen sits in the middle of it, on black
        across, down = max(large.width, SCREEN_W), max(large.height, SCREEN_H)
        if large.size != (across, down):
            page = Image.new("RGB", (across, down))
            page.paste(large, ((across - large.width) // 2, (down - large.height) // 2))
            large = page
        for row in range(rows):
            for column in range(columns):
                x = column * (across - SCREEN_W) // (GRID - 1)
                y = row * (down - SCREEN_H) // (GRID - 1)
                yield letter + chr(ord("A") + row * GRID + column), large.crop((x, y, x + SCREEN_W, y + SCREEN_H))


def _with_black(pixels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Black and the three colours that best serve these pixels, and each pixel's choice."""
    values = pixels.astype(float)
    ranked = values[np.argsort(values @ WEIGHT, kind="stable")]
    centres = np.vstack([np.zeros(3), ranked[[len(ranked) // 6, len(ranked) // 2, 5 * len(ranked) // 6]]])
    for _ in range(8):
        nearest = (((values[:, None] - centres[None]) ** 2) * WEIGHT).sum(2).argmin(1)
        for k in range(1, 4):
            if (nearest == k).any():
                centres[k] = values[nearest == k].mean(0)
    levels = np.rint(centres * 31 / 255).astype(int)
    nearest = (((values[:, None] - (levels * 255 / 31)[None]) ** 2) * WEIGHT).sum(2).argmin(1)
    return levels, nearest


def turn_data(faces: dict[str, Image.Image], rows: int = 8) -> bytes:
    """TURNDATA.BIN. A front or back has a palette for each 8 rows, a spine for each 48.

    The palettes fill 96 bytes a face, in the first sector. The cart has six places for a
    big face's twelve, and rewrites them part way down each frame."""
    head, columns = bytearray(), []
    for letter, width in TURN_WIDTHS.items():
        small = np.asarray(faces[letter].resize((width, TURN_HEIGHT), Image.Resampling.LANCZOS), dtype=float)
        band = rows if width > 16 else 48
        shades = np.zeros((TURN_HEIGHT, width), np.uint8)
        palettes = bytearray()
        for top in range(0, TURN_HEIGHT, band):
            levels, nearest = _with_black(small[top:top + band].reshape(-1, 3))
            shades[top:top + band] = nearest.reshape(band, width)
            for r, g, b in levels:
                palettes += int(r | g << 5 | b << 10).to_bytes(2, "little")
        head += palettes.ljust(96, b"\0")
        columns += [shades[:, x].tobytes() for x in range(width)]
    body = bytearray()
    for bank in range(TURN_BANKS):
        body += b"".join(columns[bank * BANK_COLUMNS:(bank + 1) * BANK_COLUMNS]).ljust(7 * 512, b"\0")
    for letter in ENDS:
        body += end_tiles(faces[letter])
    return bytes(head).ljust(512, b"\0") + bytes(body)


def _tiles(shades: np.ndarray) -> bytes:
    """Pixels of 0 to 3 as Game Boy tiles, left to right and then down."""
    rows, columns = shades.shape[0] // 8, shades.shape[1] // 8
    cells = shades.reshape(rows, 8, columns, 8).swapaxes(1, 2).reshape(-1, 8)
    return np.packbits(np.stack([cells & 1, cells >> 1], 1).astype(np.uint8), axis=2).tobytes()


def end_tiles(face: Image.Image) -> bytes:
    """The top or underside, 96 by 16: 24 tiles, then a palette for each 8 rows."""
    small = np.asarray(face.resize(END_SIZE, Image.Resampling.LANCZOS), dtype=float)
    shades, palettes = np.zeros(small.shape[:2], np.uint8), bytearray()
    for top in range(0, END_SIZE[1], 8):
        levels, nearest = _with_black(small[top:top + 8].reshape(-1, 3))
        shades[top:top + 8] = nearest.reshape(8, -1)
        for r, g, b in levels:
            palettes += int(r | g << 5 | b << 10).to_bytes(2, "little")
    return (_tiles(shades) + bytes(palettes)).ljust(512, b"\0")


def turn_grey(faces: dict[str, Image.Image]) -> bytes:
    """TURNGREY.BIN. 0 is black and 3 white, the other way round from SHADES."""
    def greys(letter, size):
        return 3 - _greys(faces[letter].resize(size, Image.Resampling.LANCZOS))
    made = b"".join(_tiles(greys(letter, END_SIZE)).ljust(512, b"\0") for letter in ENDS)
    columns = []
    for letter in "LFRBL":
        shades = greys(letter, (TURN_WIDTHS[letter], TURN_HEIGHT)).T.reshape(-1, TURN_HEIGHT // 4, 4)
        columns += [bytes(column) for column in (shades @ np.array([64, 16, 4, 1])).astype(np.uint8)]
    for at in range(0, len(columns), 21):
        made += b"".join(columns[at:at + 21]).ljust(512, b"\0")
    return made


def load_faces(folder: Path) -> dict[str, Image.Image]:
    """The six faces. Only a front is needed; any other that is missing is plain grey, and marked so."""
    faces = {}
    for letter, name in FACES.items():
        found = next((p for p in (folder / f"{name}.png", folder / f"{name}.jpg") if p.is_file()), None)
        if found:
            faces[letter] = Image.open(found).convert("RGB")
        elif letter == "F":
            sys.exit(f"no {name} in {folder}")
    front = faces["F"]
    # how deep the box is, at the front's scale, from whichever thin face there is
    scaled = [face.width * front.height // face.height for key, face in faces.items() if key in "RL"]
    scaled += [face.height * front.width // face.width for key, face in faces.items() if key in "TU"]
    depth = scaled[0] if scaled else front.height * 25 // 144
    for letter in FACES:
        if letter not in faces:
            size = front.size if letter == "B" else (depth, front.height) if letter in "RL" else (front.width, depth)
            faces[letter] = Image.new("RGB", size, (128, 128, 128))
            faces[letter].info["missing"] = True
    return {letter: faces[letter] for letter in FACES}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--faces", type=Path, required=True)
    parser.add_argument("--title", required=True, help="the game folder's name without [tags]")
    parser.add_argument("--roms", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    faces = load_faces(args.faces)
    games = sorted({p.parent.name for p in args.roms.rglob("*")
                    if p.suffix.lower() in (".gb", ".gbc")
                    and re.sub(r"\s*\[[^\]]*\]", "", p.parent.name).strip() == args.title
                    and p.stem == p.parent.name})
    if not games:
        sys.exit(f"no game folder called {args.title} under {args.roms}")
    made = {}
    for name, picture in screens(faces):
        made[f"SCREEN{name}"] = encode(picture)[0]
        made[f"SHADES{name}"] = encode_grey(picture)[0]
        made[f"STEADY{name}"] = encode_plain(picture)
    made["TURNDATA"] = turn_data(faces)
    made["TURNGREY"] = turn_grey(faces)
    made["TURNFLAT"] = turn_data(faces, 16)          # for when the line colours are off
    snes = {}                                        # for SNES mode
    for page, face in enumerate((faces[letter] for letter in FACES), 1):
        zoomed = None if face.info.get("missing") else x7_snes_view.large(face)
        snes.update(x7_snes_view.page_files(page, len(FACES), x7_snes_view.whole(face), zoomed))
    for game in games:
        folder = args.output / "SYSTEM/SLOT/BOXES/X7" / gbc_art.file_name(game)[:8]
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in made.items():
            (folder / f"{name}.BIN").write_bytes(data)
        turned = x7_snes_box.files(faces, x7_icons.plain_name(game))
        x7_snes_view.write([args.output / "SYSTEM/SLOT/BOXES/SNES" / folder.name], {**snes, **turned})
        print(f"{game}: {len(made) + len(snes) + len(turned)} files")


if __name__ == "__main__":
    main()
