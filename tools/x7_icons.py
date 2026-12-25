"""Icons for the tags of a game, under its cartridge in the EverDrive GB X7 menu.

usage: x7_icons.py --art <card or folder with SYSTEM/SLOT/CARTS/X7> --roms <folder of games>

Reads the tags described in docs/TAGS.md (source tags in names, region and feature files in
the game's folder) and writes the icons into art files that already exist, in bytes that the
picture leaves unused. convert_labels.py --target x7 does the same as it makes the art, so
this is for adding icons to older art, or after changing tags. It can be run again.

In the art file: sector 0 has the icons' palette at 142 (4 colours) and at 150 how many tiles
they take. The tiles are in the spare end of the colour tiles, and, in greys for an original
Game Boy, in the spare ends of the greys. A store's icon starts at a tile, as it has colours of its
own on a Color: bit 15 of the palette's n'th colour is set if tile n is part of it. That console has no use for the symbols in UNUSED, so
its strip is without them; how many tiles it takes, plus 1, is at 151 (0 in older art: the same).
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
import argparse
import re
from pathlib import Path

import gbc_art
import x7_sgb

PALETTE, COUNT, GREY_COUNT, MOST = 142, 150, 151, 16
STORE, STORE_MARK = 9 * 512 + 0x301, 0x49       # after the line colours: a mark, and at 0x308 the store's palette
COLOUR_TILES = 5 * 512 + 110 * 16
GREY_TILES = [512 + 0x370 + i * 16 for i in range(8)] + [512 + 0x770 + i * 16 for i in range(8)]

SOURCES = (('Wii Disc', 'SET'), ('Wii', 'WII U'), ('3DS', '3DS'), ('Switch', 'NSO'), ('Steam', 'STEAM'),
           ('Evercade', 'EVER'), ('Itch', 'ITCH'), ('No-Intro', ''), ('Sonic Advance +', 'SET'),
           ('Pokemon Box', 'SET'), ('Teenage', 'SET'), ('Charlie', 'SET'))
INNER = ('Collection', 'Remix', 'Anthology')
REGIONS = {'japan': 1, 'japanese': 1, 'usa': 2, 'english': 2, 'europe': 3, 'pal': 3, 'germany': 4, 'german': 4,
           'france': 5, 'french': 5, 'italy': 6, 'italian': 6, 'spain': 7, 'spanish': 7, 'korea': 8, 'china': 9,
           'australia': 10, 'world': 11}
COUNTRIES = ('japan', 'usa', 'europe', 'germany', 'france', 'italy', 'spain', 'korea', 'china', 'australia', 'world')
FEATURES = {'link cable supported': 'link', 'link cable supported - split screen': 'link',
            'link cable supported - single screen': 'link', 'real-time clock': 'clock', 'rumble support': 'rumble',
            'rumble support on pocket': 'rumble', 'motion sensor': 'motion', 'gbc enhanced': 'colour',
            'gbc compatible': 'colour'}     # not GBA or Game Boy Player: neither is any use here

WHITE, BLACK = (255, 255, 255), (0, 0, 0)
RED, BLUE, GOLD, GREEN, SEA = (206, 30, 48), (40, 80, 200), (255, 206, 48), (20, 140, 70), (60, 130, 220)
AMBER = (255, 160, 0)
DARK, LIGHT = (85, 85, 85), (170, 170, 170)        # an original Game Boy's greys
GLOBE = ('...llsss...', '..lllssll..', '.llllsslll.', '.sllssslll.',
         '.ssllsslll.', '.sslllslls.', '..sllssls..', '...lssss...')
INK = {'.': BLACK, 'w': WHITE, 'k': BLACK, 'r': RED, 'g': GREEN, 'b': BLUE, 'y': GOLD}
SYMBOLS = {                      # after the other menus' symbols, light on the black shelf
    'link': ('.........', 'ww.....ww', 'ww.....ww', 'wwwwwwwww', 'wwwwwwwww', 'ww.....ww', 'ww.....ww', '.........'),
    'clock': ('..wwwww..', '.w..w..w.', 'w...w...w', 'w...www.w', 'w.......w', 'w.......w', '.w.....w.', '..wwwww..'),
    'rumble': ('.........', '.w.www.w.', 'w..www..w', '.w.www.w.', 'w..www..w', '.w.www.w.', 'w..www..w', '.........'),
    'motion': ('..wwww.w.', '.w....ww.', '.w....www', '.w.......', '.......w.', 'www....w.', '.ww....w.', '.w.wwww..'),
    'colour': ('rrrrrrrrr', 'rrrrrrrrr', 'rrrrrrrrr', 'wwwwwwwww', 'wwwwwwwww', 'bbbbbbbbb', 'bbbbbbbbb', 'bbbbbbbbb'),
}
UNUSED = 'colour',                           # by an original Game Boy
CROSSES = {'rumble': AMBER, 'motion': RED}      # what the X7 has no part for
STORES = {                        # after the other menus' too; white, for an original Game Boy
    '3DS': ('..www..', '.w...w.', 'wwwwwww', 'ww.w.ww',   # the shopping bag
            'wwwwwww', 'w.www.w', 'ww...ww', 'wwwwwww'),
    'WII U': ('...........', '.wwwwwwwww.', 'www.....www', 'w.w.....w.w',   # the GamePad
              'www.....www', 'www.....www', '.wwwwwwwww.', '...........'),
    'NSO': ('.wwww.wwww.', 'w...w.wwwww', 'w.w.w.wwwww', 'w...w.wwwww',   # the two Joy-Con
            'w...w.ww.ww', 'w...w.wwwww', 'w...w.wwwww', '.wwww.wwww.'),
    'STEAM': ('......www..', '.....w...w.', '.....w.w.w.', 'w....w...w.',   # the wheel and crank
              'www.w.www..', '.wwwww.....', '..w.ww.....', '...ww......'),
    'EVER': ('..wwwwwww.w', '..w.....w.w', '..w.w.w.www', 'www.w.w.w..',   # Cadey, a cartridge with a face, waving
             'w.w.....w..', 'w.wwwwwww..', '...w.w.w...', '...w.w.w...'),
    'ITCH': ('.wwwwwwwww.', 'wwwwwwwwwww', 'ww.ww.ww.ww', '.wwwwwwwww.',   # the shop front
             '.www...www.', '.ww.www.ww.', '.ww.www.ww.', '.wwwwwwwww.'),
    'SET': ('...wwwwww', '...w....w', 'wwwwww..w', 'w....w..w',   # a stack of games
            'w....w..w', 'w....wwww', 'w....w...', 'wwwwww...'),
}
COLOURED = {                      # the same on a Color: three colours of its own, and the shapes in them
    '3DS': (((0, 0, 0), (255, 255, 255), (240, 128, 8)), ('..222..', '.2...2.', '3333333', '33.3.33',
            '3333333', '3.333.3', '33...33', '3333333')),
    'WII U': (((0, 0, 0), (255, 255, 255), (0, 156, 204)), ('...........', '.333333333.', '33322222333', '3.3222223.3',
              '33322222333', '33322222333', '.333333333.', '...........')),
    'NSO': (((0, 0, 0), (255, 255, 255), (228, 8, 24)), ('.3333.3333.', '3...3.33333', '3.2.3.33333', '3...3.33333',
            '3...3.33233', '3...3.33333', '3...3.33333', '.3333.3333.')),
    'STEAM': (((0, 0, 0), (90, 150, 230), (255, 255, 255)), ('......333..', '.....3...3.', '.....3.2.3.', '3....3...3.',
              '333.2.333..', '.33222.....', '..3.33.....', '...33......')),
    'EVER': (((64, 64, 74), (228, 8, 24), (255, 255, 255)), ('..3333333.2', '..3111113.2', '..313131322', '223131313..',
             '2.3111113..', '2.3333333..', '...2.2.2...', '...2.2.2...')),
    'ITCH': (((0, 0, 0), (255, 255, 255), (248, 88, 88)), ('.333333333.', '32332323323', '22.22.22.22', '.333333333.',
             '.333...333.', '.33.333.33.', '.33.333.33.', '.333333333.')),
    'SET': (((0, 0, 0), (255, 255, 255), (232, 168, 32)), ('...333333', '...3....3', '333333..3', '322223..3',
            '322223..3', '322223333', '322223...', '333333...')),
}


def source_of(tag):
    """What one tag says about where a copy came from: one of STORES, '' for no icon, or None."""
    for word, shown in SOURCES:
        if tag.lower().startswith(word.lower()):
            return shown
    return 'SET' if any(word.lower() in tag.lower() for word in INNER) else None


def region_of(tag):
    """The regions a tag names, or () if it names anything else."""
    found = [REGIONS.get(part.strip().lower()) for part in re.split('[,&]', tag)]
    return tuple(found) if all(found) else ()


def plain_name(name, version=False):
    """The name as the menu shows it."""
    hidden = lambda tag: source_of(tag) is not None or version and region_of(tag)
    plain = re.sub(r'\[([^\]]*)\] *', lambda m: '' if hidden(m[1]) else m[0], name)
    return plain.rstrip(' -') or 'Original'


def tags_of(folder: Path, *names):
    """(regions, source, features) of a game: files in its folder, and tags in its names."""
    regions, source, features = (), None, []
    for file in sorted(folder.glob('[[]*].txt')) if folder else ():
        tag = file.name[1:-5].lower()
        if tag in FEATURES:
            if FEATURES[tag] not in features:
                features.append(FEATURES[tag])
        elif not regions and tag.split(',')[0].strip() in COUNTRIES:
            regions = tuple(REGIONS[p.strip()] for p in tag.split(',') if p.strip() in COUNTRIES)[:2]
    for name in names:                      # the last name is the most particular
        found = [source_of(tag) for tag in re.findall(r'\[([^\]]*)\]', name)]
        source = next((f for f in found if f), source)
        named = next((r for r in map(region_of, re.findall(r'\[([^\]]*)\]', name)) if r), ())
        regions = named[:2] or regions
    order = list(SYMBOLS)
    return regions, source, sorted(features, key=order.index)


def _flag(region, x, y):                    # 11 x 8, as in common/slot_star.h
    dx, dy = 2 * x - 10, 2 * y - 7
    far = dx * dx + dy * dy
    if region == 1:
        return RED if far <= 29 else WHITE
    if region == 2:
        return (WHITE if x + y & 1 else BLUE) if x < 5 and y < 4 else WHITE if y & 1 else RED
    if region == 3:
        star = x == 5 and y in (1, 6) or y in (3, 4) and x in (2, 8) or y in (2, 5) and x in (3, 7)
        return GOLD if star else BLUE
    if region == 4:                         # its black has an outline, as the shelf is black too
        return (WHITE if not y or x in (0, 10) else BLACK) if y < 3 else RED if y < 5 else GOLD
    if region in (5, 6):
        return (BLUE if region == 5 else GREEN) if x < 4 else WHITE if x < 7 else RED
    if region == 7:
        return RED if y < 2 or y > 5 else GOLD
    if region == 8:
        return (RED if dy < 0 else BLUE) if far <= 29 else WHITE
    if region == 9:
        return GOLD if 1 <= x <= 3 and 1 <= y <= 3 else RED
    if region == 10:
        if x < 5 and y < 4:
            return RED if x == 2 or y == 1 else WHITE if x == y or x + y == 3 else BLUE
        return WHITE if (x, y) in ((8, 1), (8, 6), (9, 3), (2, 6)) else BLUE
    return {'s': SEA, 'l': GREEN, '.': BLACK}[GLOBE[y][x]]


def _grey_flag(region, x, y, whole):
    """The flags that would look like another, or like nothing, in an original Game Boy's greys."""
    if region == 4:
        return DARK if y < 3 else LIGHT if y < 5 else WHITE
    if region in (5, 6):                    # an F or an I in the white, if there is room for all of it
        if 3 <= x <= 7:
            letter = ('www', 'w..', 'ww.', 'w..', 'w..') if region == 5 else ('www', '.w.', '.w.', '.w.', 'www')
            return BLACK if whole and 4 <= x <= 6 and 1 <= y <= 5 and letter[y - 1][x - 4] == 'w' else WHITE
        return DARK if (x < 4) == (region == 5) else LIGHT
    if region == 8:                         # two halves, and the bars in its corners
        if x in (1, 2, 8, 9) and y in (1, 6):
            return DARK
        return (LIGHT if y < 4 else DARK) if (2 * x - 10) ** 2 + (2 * y - 7) ** 2 <= 29 else WHITE
    if region == 11:
        return {'s': DARK, 'l': WHITE, '.': BLACK}[GLOBE[y][x]]
    return _flag(region, x, y)


def picture(regions, source, features, grey=False):
    """The strip as 8 rows of colours, at most 128 wide; grey is for an original Game Boy."""
    parts = []
    flag = (lambda *at: _grey_flag(*at, regions[0] == regions[-1])) if grey else _flag
    if regions:
        parts.append([[flag(regions[-1] if x > 5 else regions[0], x, y) for x in range(11)] for y in range(8)])
    if source:
        parts.append([[INK[c] for c in row] for row in STORES[source]])
    for name in features:
        parts.append(_symbol(name))
    rows = [[] for _ in range(8)]
    for part in parts:
        if len(rows[0]) + 3 + len(part[0]) > MOST * 8:
            break
        for y in range(8):
            rows[y] += ([BLACK] * 3 if rows[y] else []) + part[y]
    width = -(-len(rows[0]) // 8) * 8
    before = (width - len(rows[0])) // 2
    return [[BLACK] * before + row + [BLACK] * (width - before - len(row)) for row in rows]


def coloured(regions, source, features):
    """The strip on a Color: its rows, black where the store's icon is, and that icon by tile."""
    if not source:
        return picture(regions, source, features), {}
    black = lambda n: [[BLACK] * n for _ in range(8)]
    join = lambda *parts: [sum(rows, []) for rows in zip(*parts)]
    flag = picture(regions, None, ())           # two tiles, or none
    shape = COLOURED[source][1]
    wide = -(-len(shape[0]) // 8) * 8
    shape = ['.' * ((wide - len(shape[0])) // 2) + row for row in shape]    # in the middle of its tiles
    first = len(flag[0]) // 8
    rest = list(features)
    while True:                                 # as many symbols as there is room for
        rows = join(flag, black(max(wide, len(shape[0]) + 3)), *(p for n in rest for p in (_symbol(n), black(3))))
        rows = [row[:-3] for row in rows] if rest else [row[:first * 8 + wide] for row in rows]
        if len(rows[0]) <= MOST * 8:
            break
        rest.pop()
    rows = join(rows, black(-len(rows[0]) % 8))
    tiles = {first + n: [int(c) if c != '.' else 0 for row in shape for c in row.ljust(wide, '.')[n * 8:n * 8 + 8]]
             for n in range(wide // 8)}
    return rows, tiles


def _symbol(name):
    shape = [[INK[c] for c in row] for row in SYMBOLS[name]]
    if name in CROSSES:
        for y in range(8):
            for x in {(y * 8 + 3) // 7, 8 - (y * 8 + 3) // 7}:
                shape[y][x] = CROSSES[name]
    return shape


def _palette(rows):
    """Black, two colours and white: the pair that costs the strip least."""
    pixels = [c for row in rows for c in row]
    used = sorted(set(pixels) - {BLACK, WHITE})
    # a colour that turned black would leave a hole in its icon
    near = lambda c, p: min(gbc_art._distance(c, o) + (60000 if o == BLACK else 0) for o in p)
    count = {c: pixels.count(c) + (40 if c in CROSSES.values() else 0) for c in used}
    pairs = [(a, b) for a in used or [WHITE] for b in used or [WHITE]]
    a, b = min(pairs, key=lambda p: sum(n * near(c, (BLACK, WHITE, *p)) for c, n in count.items()))
    return [BLACK, a, b, WHITE]


def add(art: bytes, regions=(), source=None, features=()) -> bytes:
    """The art file with these icons in place of any it had."""
    out = bytearray(art)
    assert len(out) == gbc_art.SIZE, 'not an X7 art file'
    out[PALETTE:GREY_COUNT + 1] = bytes(10)
    for at in (*GREY_TILES, *range(COLOUR_TILES, COLOUR_TILES + MOST * 16, 16)):
        out[at:at + 16] = bytes(16)
    out[STORE:STORE + 15] = bytes(15)
    rows, store = coloured(regions, source, features)
    if not rows[0]:
        return bytes(out)
    palette = _palette(rows)
    words = lambda colours: [r | g << 5 | b << 10 for r, g, b in map(gbc_art._five, colours)]
    as_bytes = lambda words: b''.join(w.to_bytes(2, 'little') for w in words)
    out[PALETTE:COUNT] = as_bytes(w | (n in store) << 15 for n, w in enumerate(words(palette)))
    if store:
        out[STORE] = STORE_MARK
        out[STORE + 7:STORE + 15] = as_bytes(words((BLACK, *COLOURED[source][0])))
    out[COUNT] = len(rows[0]) // 8
    grey = lambda c: min(3, (c[0] * 299 + c[1] * 587 + c[2] * 114) // 1000 * 4 // 255) if c != BLACK else 0
    tile = lambda rows, n: [c for row in rows for c in row[n * 8:n * 8 + 8]]
    for n in range(out[COUNT]):
        colours = store.get(n) or [min(range(4), key=lambda i: gbc_art._distance(c, palette[i])) for c in tile(rows, n)]
        out[COLOUR_TILES + n * 16:COLOUR_TILES + n * 16 + 16] = gbc_art._tile_bytes(colours)
    rows = picture(regions, source, [name for name in features if name not in UNUSED], True)
    out[GREY_COUNT] = len(rows[0]) // 8 + 1
    for n in range(len(rows[0]) // 8):
        out[GREY_TILES[n]:GREY_TILES[n] + 16] = gbc_art._tile_bytes([grey(c) for c in tile(rows, n)])
    return bytes(out)


def own_game(rom: Path):
    """Whether a ROM is its folder's game: <Game [tag]>/<Game>.gb, not <Game>/<Version>/<Game>.gb."""
    named = lambda folder, stem: plain_name(folder.name).casefold() == plain_name(stem).casefold()
    if not named(rom.parent, rom.stem):
        return False
    game = rom.parent.parent                    # <Game>/<Version>/<Version>.gb is a version still
    return not any(named(game, other.stem) for kind in ('*.gb', '*.gbc') for other in game.glob(kind))


def shelves(roots):
    """(art key, tags) for every game, and every version of one, under these folders."""
    for root in roots:
        for rom in sorted(root.rglob('*')):
            if rom.suffix.upper() not in ('.GB', '.GBC') or rom.name.startswith('.') or not rom.is_file():
                continue
            folder = rom.parent
            if own_game(rom):
                tags = tags_of(folder, rom.stem, folder.name)
                yield rom.name, tags
                yield folder.name, tags
            else:                           # <Game>/<Version>/<rom>
                game = folder.parent
                # a version has the game's features; its own name can say another region
                yield f'{game.name}/{folder.name}', tags_of(game, game.name, folder.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--art', type=Path, required=True)
    parser.add_argument('--roms', type=Path, required=True, action='append')
    args = parser.parse_args()
    folder = args.art / 'SYSTEM/SLOT/CARTS/X7'
    if not folder.is_dir():
        parser.error(f'{folder} is not there')
    changed = same = 0
    for name, tags in shelves(args.roms):
        file = gbc_art.file_name(name)
        path = folder / file[0] / file
        if not path.is_file():
            continue
        old = path.read_bytes()
        new = add(old, *tags)
        if new != old:
            path.write_bytes(new)
            x7_sgb.renew(path)
            changed += 1
        else:
            same += 1
    print(f'{changed} art files updated, {same} left as they were')


if __name__ == '__main__':
    main()
