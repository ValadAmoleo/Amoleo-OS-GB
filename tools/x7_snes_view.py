"""Full screens for the GB X7 menu's SNES mode: manual pages, a box's sides and About this game's screenshots.

A screen is 512 by 224 in the SNES's high resolution, whose dots are half as wide as usual: 896 cells of 16 by 8 dots, each with
one of eight palettes of 15 colours. A picture is in a folder of its own, SYSTEM/SLOT/<MANUALS or BOXES>/SNES/<hash>/PAGE<n>, as
SCREEN00.BIN, all of it, and SCREEN01.BIN, zoomed. PAGE001 up are a manual's pages, or a box's front, right,
back, left, top and underside, and PAGE201 up About this game: its text, and then the screenshots.

A file is blocks of 5120 bytes as x7_snes.py's are (128 for the Game Boy, 4992 of data). The data, one block after another:
    0 how many pages there are, 1 whether there is a zoomed one, 2 whether it is text in the theme's colours, 3 how many blocks; 4 and 6 how many bytes of tiles (words):
    those of the top 14 rows and of the bottom 14, each counted from a clear cell; 64 the palettes, 320 the map, 32 by 28
    words; 2112 the tiles, 64 bytes a cell.
A zoomed one is any size, and moves about on the screen. Its first block: 0 how many pages, 1 pieces across, 2 and down, 3 how
many blocks, 4 and 6 its size in dots of the usual width (words), 64 the palettes. Then a block for each piece, row by row: 16 by 4
cells, 64 bytes each, and at 4096 a byte for each cell, 4 times its palette.
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
from pathlib import Path
import re
import textwrap

import numpy as np
from PIL import Image

import x7_snes

WIDTH, HEIGHT = 256, 224                    # in dots of the usual width
ACROSS, DOWN = 32, 28
DATA = x7_snes.SIZE - 128
TILES_AT = 2112
SHOTS = 201
PIECE = 16, 4                               # cells of a zoomed picture in a block
LONG, READING = 480, 376                    # a zoomed side's longer edge, and a zoomed page's width
WEIGHTS = np.array(x7_snes.SEEN, np.float32)


def _palette(pixels):
    """15 colours of five bits for (n, 3) pixels."""
    if len(pixels) > 6000:
        pixels = pixels[::len(pixels) // 6000 + 1]
    few = np.unique(pixels, axis=0)
    if len(few) <= 15:
        return np.concatenate([few, np.repeat(few[:1], 15 - len(few), 0)])
    strip = Image.fromarray(pixels[None].astype(np.uint8))
    found = np.array(strip.quantize(15, Image.Quantize.MEDIANCUT, kmeans=3, dither=Image.Dither.NONE).getpalette()[:45], np.uint8).reshape(-1, 3)
    return np.concatenate([found, np.repeat(found[:1], 15 - len(found), 0)])


def _five(colours):
    return np.round(np.round(np.asarray(colours, np.float32) * 31 / 255) * 255 / 31).astype(np.uint8)


def _away(cells, palette):
    """(each dot's nearest colour, how far off it is), for (cells, dots, 3)."""
    gap = cells[:, :, None].astype(np.float32) - palette[None, None].astype(np.float32)
    far = (gap * gap) @ WEIGHTS
    near = far.argmin(2)
    return near, np.take_along_axis(far, near[..., None], 2)[..., 0]


def _tiles(cell):
    """The two tiles of 8 by 8 dots, four bits each, of a cell's colours (128, row by row)."""
    out = bytearray()
    for half in cell.reshape(8, 2, 8).swapaxes(0, 1):
        bits = np.packbits(half[..., None] >> np.arange(4) & 1, axis=1)[:, 0]      # (row, plane)
        out += bits[:, :2].tobytes() + bits[:, 2:].tobytes()
    return bytes(out)


def _fit(cells):
    """(eight palettes of 15 colours that serve cells of 128 dots, which one each has, which are drawn: the others are black, and clear)."""
    drawn = cells.reshape(len(cells), -1).any(1)
    palettes, which = np.zeros((8, 15, 3), np.uint8), np.zeros(len(cells), int)
    if not drawn.any():
        return palettes, which, drawn
    some, means = cells[drawn], cells[drawn].astype(np.float32).mean(1)
    # cells to start each palette from, as unlike as can be
    seeds = [int(np.abs(means - np.median(means, 0)).sum(1).argmin())]
    away = ((means - means[seeds[0]]) ** 2) @ WEIGHTS
    for _ in range(7):
        seeds.append(int(away.argmax()))
        away = np.minimum(away, ((means - means[seeds[-1]]) ** 2) @ WEIGHTS)
    chosen = np.stack([((means - means[seed]) ** 2) @ WEIGHTS for seed in seeds]).argmin(0)
    best = None
    for _ in range(7):
        wrong, found = [], []
        for n in range(8):
            own = some[chosen == n]
            if not len(own):                                    # it gets the cell that is worst off
                own = some[[int(best[2].argmax())]] if best else some[:1]
            found.append(_five(_palette(own.reshape(-1, 3))))
            wrong.append(_away(some[:, ::3], found[-1])[1].sum(1))
        wrong = np.stack(wrong)
        total = wrong.min(0).sum()
        if best is None or total < best[0]:
            best = total, found, wrong.min(0), wrong.argmin(0)
        if (wrong.argmin(0) == chosen).all():
            break
        chosen = wrong.argmin(0)
    which[drawn] = best[3]
    return np.stack(best[1]), which, drawn


def _cells(picture):
    """(its cells, 128 dots each, row by row, how many across, and down)."""
    solid = _five(np.asarray(picture.convert('RGB')))
    down, across = solid.shape[0] // 8, solid.shape[1] // 16
    return solid.reshape(down, 8, across, 16, 3).swapaxes(1, 2).reshape(across * down, 128, 3), across, down


def _picture(cells, across, down):
    return Image.fromarray(cells.reshape(down, across, 8, 16, 3).swapaxes(1, 2).reshape(down * 8, across * 16, 3))


def _put_palettes(head, palettes):
    for n, palette in enumerate(palettes):
        for m, colour in enumerate(palette, 1):
            head[64 + n * 32 + m * 2:66 + n * 32 + m * 2] = x7_snes.word(tuple(int(c) for c in colour)).to_bytes(2, 'little')


def _file(data):
    return b''.join(x7_snes.balanced(b'AO'.ljust(128, b'\0') + data[at:at + DATA].ljust(DATA, b'\0')) for at in range(0, len(data), DATA))


def encode(picture, pages=1, zooms=False, themed=None):
    """A picture of 512 by 224: (SCREEN00.BIN, how it looks). `zooms` when it has a SCREEN01.BIN. With `themed`, up to 15
    colours, it only has those and black, and SNES mode puts its theme's in their place."""
    assert picture.size == (WIDTH * 2, HEIGHT)
    cells, _, _ = _cells(picture)
    if themed:
        palettes, which, drawn = np.zeros((8, 15, 3), np.uint8), np.zeros(len(cells), int), np.ones(len(cells), bool)
        palettes[0, :len(themed)] = _five(themed)
    else:
        palettes, which, drawn = _fit(cells)
    head, places = bytearray(TILES_AT), []
    shown, halves = np.zeros_like(cells), []
    _put_palettes(head, palettes)
    for half in range(2):
        known, tiles = {bytes(64): 0}, bytearray(64)
        for at in range(half * 448, half * 448 + 448):
            place = 0
            if drawn[at]:
                near = _away(cells[at:at + 1], palettes[which[at]])[0][0] + 1
                if themed:
                    near[~cells[at].any(1)] = 0
                shown[at] = np.concatenate([np.zeros((1, 3), np.uint8), palettes[which[at]]])[near]
                made = _tiles(near)
                place = known.setdefault(made, len(tiles) // 64)
                if place == len(tiles) // 64:
                    tiles += made
            places.append(place * 2 | int(which[at]) << 10)
        if len(tiles) > 448 * 64:                                   # none is clear: the last takes that one's place
            tiles[:64] = tiles[448 * 64:]
            del tiles[448 * 64:]
            places[-448:] = [at & ~1023 if at & 1023 == 896 else at for at in places[-448:]]
        halves.append(bytes(tiles))
    head[320:320 + 1792] = b''.join(at.to_bytes(2, 'little') for at in places)
    data = bytes(head) + halves[0] + halves[1]
    out = bytearray(data)
    out[:4] = bytes([pages, zooms, bool(themed), -(-len(data) // DATA)])
    out[4:8] = b''.join(len(half).to_bytes(2, 'little') for half in halves)
    return _file(bytes(out)), _picture(shown, ACROSS, DOWN)


def encode_large(picture, pages=1):
    """A zoomed picture, at least as large as the screen: (SCREEN01.BIN, how it looks)."""
    width, height = -(-picture.width // 2 // 8) * 8, -(-picture.height // 8) * 8
    across, down = -(-width // 8 // PIECE[0]), -(-height // 8 // PIECE[1])
    assert across <= 4 and across * down <= 127, picture.size
    all_of_it = Image.new('RGB', (across * PIECE[0] * 16, down * PIECE[1] * 8))
    all_of_it.paste(picture, (0, 0))
    cells, columns, rows = _cells(all_of_it)
    palettes, which, drawn = _fit(cells)
    shown, tiles = np.zeros_like(cells), [bytes(64)] * len(cells)
    for at in np.flatnonzero(drawn):
        near = _away(cells[at:at + 1], palettes[which[at]])[0][0]
        shown[at] = palettes[which[at]][near]
        tiles[at] = _tiles(near + 1)
    head = bytearray(DATA)
    head[:4] = bytes([pages, across, down, 1 + across * down])
    head[4:8] = width.to_bytes(2, 'little') + height.to_bytes(2, 'little')
    _put_palettes(head, palettes)
    data = bytes(head)
    for piece in range(across * down):
        first = piece // across * PIECE[1] * columns + piece % across * PIECE[0]
        own = [first + y * columns + x for y in range(PIECE[1]) for x in range(PIECE[0])]
        data += (b''.join(tiles[at] for at in own) + bytes(int(which[at]) << 2 for at in own)).ljust(DATA, b'\0')
    return _file(data), _picture(shown, columns, rows)


def _screen(picture, width, height, smooth=True):
    """The picture at that size, in dots of the usual width, in the middle of a black screen as wide, or wider."""
    how = Image.Resampling.LANCZOS if smooth else Image.Resampling.NEAREST
    small = picture.convert('RGB').resize((width * 2, height), how)
    out = Image.new('RGB', (max(WIDTH, width) * 2, max(HEIGHT, height)))
    out.paste(small, ((out.width - small.width) // 4 * 2, (out.height - small.height) // 2))
    return out


def whole(picture):
    """All of it, as large as the screen lets it be."""
    scale = min(WIDTH / picture.width, HEIGHT / picture.height)
    return _screen(picture, max(1, round(picture.width * scale)), max(1, round(picture.height * scale)))


def large(picture, page=False):
    """The zoomed one, with nothing in the first 8 dots, which are never seen."""
    scale = READING / picture.width if page else LONG / max(picture.size)
    scale = min(scale, 1016 / picture.height, 504 / picture.width)
    zoomed = _screen(picture, max(1, round(picture.width * scale)), max(1, round(picture.height * scale)))
    out = Image.new('RGB', (zoomed.width + 16, zoomed.height))
    out.paste(zoomed, (16, 0))
    return out


def page_files(page, pages, picture, zoomed=None):
    """{where in the folder: file} for one page, from `whole` and `large`."""
    files = {f'PAGE{page:03d}/SCREEN00.BIN': encode(picture, pages, zoomed is not None)[0]}
    if zoomed is not None:
        files[f'PAGE{page:03d}/SCREEN01.BIN'] = encode_large(zoomed, pages)[0]
    return files


def write(folders, files):
    for folder in folders:
        for name, data in files.items():
            place = Path(folder) / name
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_bytes(data)


def shot(picture):
    """A console's screen, half as large again."""
    return _screen(picture, 240, 216) if picture.size == (160, 144) else whole(picture)


def letters():
    """The GBA menus' letters, 6 by 12, for ASCII 32 to 126: (letters, rows, columns) of bool."""
    text = (Path(__file__).resolve().parents[1] / 'common/slot_menu_font.inc').read_text()
    rows = np.array([int(n, 16) for n in re.findall(r'0x[0-9a-f]{2}', text)][:95 * 12], np.uint8).reshape(95, 12)
    return (rows[..., None] >> np.arange(7, 1, -1) & 1).astype(bool)


TEXT_WIDTH, TEXT_ROWS, FACT = 38, 14, 13            # as SLOT_INFO_* in common/slot_game_info.h, but for more room
THEMED = (56, 56, 56), (74, 66, 57), (255, 255, 255), (173, 173, 173)       # the panel, what is chosen, letters and dim ones


def text_pages(title, facts, paragraphs, more=0):
    """About this game's text, on panels as the GBA menus': 512 by 224 each, `more` pictures coming after. All of it ASCII."""
    lines = []                                      # (a fact's name, words)
    for name, words in facts:
        for n, part in enumerate(textwrap.wrap(words, TEXT_WIDTH - FACT) or ['']):
            lines.append(('' if n else name[:FACT - 1], part))
    if lines and paragraphs:
        lines.append(None)
    for paragraph in paragraphs:
        lines += [(None, part) for part in textwrap.wrap(paragraph, TEXT_WIDTH)] or [None]
    pages, page = [], []
    for line in lines:
        if len(page) == TEXT_ROWS:
            pages.append(page)
            page = []
        if page or line:                            # none starts with an empty line
            page.append(line)
    if page or not pages:
        pages.append(page)
    return [_text_page(title, page, n, len(pages) + more) for n, page in enumerate(pages, 1)]


def _text_page(title, lines, number, pages):
    out, font = np.zeros((HEIGHT, WIDTH, 3), np.uint8), letters()

    def write(text, x, y, colour):
        for n, letter in enumerate(text):
            out[y:y + 12, x + n * 6:x + n * 6 + 6][font[ord(letter) - 32]] = colour
    ground, chosen, ink, dim = THEMED
    out[8:216, 8:248] = ground
    out[14:30, 10:246] = chosen
    title = title[:TEXT_WIDTH]
    write(title, 128 - len(title) * 3, 16, ink)
    for n, line in enumerate(lines):
        name, words = line or (None, '')
        write(name or '', 14, 34 + n * 12, dim)
        write(words, 14 + (0 if name is None else FACT * 6), 34 + n * 12, ink)
    foot = f'{number}/{pages}   Left/Right: pages   B: back' if pages > 1 else 'B: back'
    write(foot, 14, 203, dim)
    return Image.fromarray(out.repeat(2, 1))


def numbered(files, first, pages):
    """`shot_files` with the first one's number `first`, of `pages` with the text."""
    out = {}
    for n, data in enumerate(files.values()):
        block = bytearray(data[:x7_snes.SIZE])
        block[4:6], block[128] = bytes(2), pages
        out[f'PAGE{first + n:03d}/SCREEN00.BIN'] = x7_snes.balanced(bytes(block)) + data[x7_snes.SIZE:]
    return out


def shot_files(pictures):
    """About this game's screenshots."""
    files = {}
    for page, picture in enumerate(pictures, SHOTS):
        files.update(page_files(page, len(pictures), shot(picture)))
    return files
