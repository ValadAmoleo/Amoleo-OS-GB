"""A game's cartridge in Super Game Boy colours, for the EverDrive GB X7 menu.

usage: x7_sgb.py --art <card or folder with SYSTEM/SLOT/CARTS/X7>

Makes SYSTEM/SLOT/CARTS/SGB/<digit>/<hash>.ART from each art file in CARTS/X7, which it only reads.
convert_labels.py --target x7 does the same as it makes the art, so this is for art that is there already,
from a card made before there was an SGB mode. It can be run again.

An SGB colours the picture by 8x8 squares, each in one of four palettes: the text and the neighbours have
one, so a cartridge has three. Each is three colours and a white that all of them share. The picture is made
for that, and its shades go from dark to light in every palette, so that it is also the one in greys, which
is what shows while the shelf moves.

The file is the first five sectors of an X7 one (see gbc_art.py), with this picture in place of the greys.
In place of the colours' attributes, at 32: a mark, then six commands to send: the palettes (01, 09), and
which square has which (3c, four long). The menu puts its own greys in the first. Palette 1 is the shell's:
its darkest is black, as all of the cartridge and what is above and below it are in it while it goes into
the console.
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
import argparse
import random
from pathlib import Path

import gbc_art

MARK, AT, SIZE = 0x53, 32, 5 * 512
ROW = 5                         # of the screen, for the cartridge's first
CELLS = gbc_art.COLUMNS * gbc_art.ROWS
BLACK, WHITE = (0, 0, 0), (31, 31, 31)
PIECES = ((512, (6, 7, 8, 9)), (512 + 704, (4,)), (3 * 512, (0, 1, 2, 3)), (3 * 512 + 704, (5,)))


def _shades(tile):
    return [(tile[y * 2] >> x & 1) | (tile[y * 2 + 1] >> x & 1) << 1 for y in range(8) for x in range(7, -1, -1)]


def _colours(data):
    words = [data[i] | data[i + 1] << 8 for i in range(0, len(data), 2)]
    return [(w & 31, w >> 5 & 31, w >> 10 & 31) for w in words]


def cells(art: bytes) -> list[list[tuple]]:
    """The 110 squares of the Color picture in an X7 art file, 64 colours of 0 to 31 each."""
    stream = _colours(art[9 * 512:9 * 512 + 32 + 88 * 8])
    state = [stream[p * 4:p * 4 + 4] for p in range(4)]
    lines = []                              # the four palettes on each line
    for y in range(88):
        state[y % 4] = stream[16 + y * 4:20 + y * 4]
        lines.append(list(state))
    out = []
    for n in range(CELLS):
        palette = (art[AT + n] & 7) - gbc_art.FIRST_PALETTE
        shades = _shades(art[5 * 512 + n * 16:][:16])
        out.append([lines[n // 10 * 8 + i // 8][palette][s] for i, s in enumerate(shades)])
    return out


def _palettes(squares, colours, tries=5):
    """(three palettes, dark to light, and which one each square has). squares: {colour's number: how many}."""
    far = [[gbc_art._distance(a, b) for b in colours] for a in colours]
    white = [gbc_art._distance(c, WHITE) for c in colours]
    black = [gbc_art._distance(c, BLACK) for c in colours]
    edge = [n % 10 in (0, 9) or n // 10 in (0, 1, 10) for n in range(CELLS)]
    best = None
    for seed in range(tries):
        dice = random.Random(seed)
        which = [0 if edge[n] else dice.choice((1, 2)) for n in range(CELLS)]
        for _ in range(10):
            palettes, costs = [], []
            for p in range(3):
                count = {}
                for square, own in zip(squares, which):
                    if own == p:
                        for c, n in square.items():
                            count[c] = count.get(c, 0) + n
                used = sorted(count)
                free = 3 if p else 2                # and black
                if not used:
                    palettes.append([BLACK] * 3)
                    costs.append(black)
                    continue
                fixed = [white] if p else [white, black]
                mid = []                            # start far from what there is
                for _ in range(free):
                    near = [min([row[c] for row in fixed] + [far[m][c] for m in mid]) for c in used]
                    mid.append(used[max(range(len(used)), key=lambda i: near[i] * count[used[i]] ** .5)])
                own = [colours[m] for m in mid]
                for _ in range(8):
                    sums = [[0, 0, 0, 0] for _ in own]
                    for c in used:
                        d = [gbc_art._distance(colours[c], o) for o in own]
                        i = min(range(free), key=d.__getitem__)
                        if d[i] <= min(row[c] for row in fixed):
                            for k in range(3):
                                sums[i][k] += colours[c][k] * count[c]
                            sums[i][3] += count[c]
                    own = [tuple(s[k] / s[3] for k in range(3)) if s[3] else o for s, o in zip(sums, own)]
                own = [tuple(round(v) for v in o) for o in own] + ([] if p else [BLACK])
                own.sort(key=lambda c: 2 * c[0] + 4 * c[1] + c[2])
                palettes.append(own)
                costs.append([min(gbc_art._distance(c, o) for o in (*own, WHITE)) for c in colours])
            price = [[sum(n * cost[c] for c, n in square.items()) for cost in costs] for square in squares]
            new = [min(range(3), key=row.__getitem__) for row in price]
            total = sum(map(min, price))
            if best is None or total < best[0]:
                best = total, palettes, new
            if new == which:
                break
            which = new
    return best[1:]


def _word(colour):
    return (colour[0] | colour[1] << 5 | colour[2] << 10).to_bytes(2, 'little')


def encode(art: bytes) -> tuple[bytes, list, list]:
    """The SGB file for an X7 art file; and its three palettes and which each square has."""
    from PIL import Image
    assert len(art) == gbc_art.SIZE and art[9 * 512 + 768] == gbc_art.MARK, 'not an X7 art file with its colours by line'
    picture = cells(art)
    strip = Image.new('RGB', (64, CELLS))
    strip.putdata([tuple(v * 255 // 31 for v in c) for square in picture for c in square])
    strip = strip.quantize(40, method=Image.Quantize.MEDIANCUT, kmeans=2)
    few = strip.getpalette()
    colours = [gbc_art._five(few[i * 3:i * 3 + 3]) for i in range(len(few) // 3)]
    numbers = list(strip.getdata())
    squares = []
    for n in range(CELLS):
        count = {}
        for c in numbers[n * 64:n * 64 + 64]:
            count[c] = count.get(c, 0) + 1
        squares.append(count)
    palettes, which = _palettes(squares, colours)

    tiles = []
    for square, own in zip(picture, which):
        choice = (*palettes[own], WHITE)
        tiles.append(gbc_art._tile_bytes([min(range(4), key=lambda s: gbc_art._distance(c, choice[s])) for c in square]))
    out = bytearray(art[:SIZE])
    light_first = [b''.join(_word(c) for c in reversed(p)) for p in palettes]
    commands = b'\x01' + _word(WHITE) + bytes(6) + light_first[0] + b'\0'
    commands += b'\x09' + _word(WHITE) + light_first[1] + light_first[2] + b'\0'
    whole = [0] * (20 * gbc_art.ROWS)                       # the neighbours' squares are the text's palette
    for n, own in enumerate(which):
        whole[n // 10 * 20 + 5 + n % 10] = own + 1
    commands += bytes((0x3c, 0, ROW, len(whole), 0, 0))
    commands += bytes(sum(whole[i + k] << (6 - k * 2) for k in range(4)) for i in range(0, len(whole), 4)) + bytes(3)
    assert len(commands) == 96
    out[AT:AT + CELLS] = (bytes([MARK]) + commands).ljust(CELLS, b'\0')
    for at, columns in PIECES:
        for n, (y, x) in enumerate((y, x) for y in range(gbc_art.ROWS) for x in columns):
            out[at + n * 16:at + n * 16 + 16] = tiles[y * 10 + x]
    return bytes(out), palettes, which


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--art', type=Path, required=True)
    carts = parser.parse_args().art / 'SYSTEM/SLOT/CARTS'
    if not (carts / 'X7').is_dir():
        parser.error(f'{carts / "X7"} is not there')
    from concurrent.futures import ProcessPoolExecutor
    import os
    files = sorted(carts.glob('X7/?/*.ART'))
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        made = list(pool.map(_one, files, chunksize=8))
    print(f'{made.count("made")} pictures made, {made.count("same")} there already, {made.count("old")} too old: convert their art again')


def renew(path: Path):
    """After a change to a file in CARTS/X7: the SGB's, if the card has them."""
    if (path.parents[2] / 'SGB').is_dir():
        _one(path)


def _one(path: Path) -> str:
    art = path.read_bytes()
    if len(art) != gbc_art.SIZE or art[9 * 512 + 768] != gbc_art.MARK:
        return 'old'
    to = path.parents[2] / 'SGB' / path.parent.name / path.name
    new = encode(art)[0]
    if to.is_file() and to.read_bytes() == new:
        return 'same'
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_bytes(new)
    return 'made'


if __name__ == '__main__':
    main()
