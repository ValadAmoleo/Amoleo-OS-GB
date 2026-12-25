"""Cartridge pictures for the SNES version of the GB X7 menu, on a Super Game Boy.

A file has two, one for the shelf and a smaller one for a game's versions. Each is 5120 bytes, as the menu sends it to the SNES (see x7-menu/snes/shelf.asm): 128 bytes of which the first 16
are the menu's to fill in, but for 12 and 13, where a favourite's star goes, and 156 tiles of 16 colours, 12 across and 13 down. Of the 128: from 16 two palettes, so
that a cartridge has 30 colours, and from 80 a word for each column of tiles, whose bit n is 1 when the tile n down
has the second. Word 4 makes the words of the file add up to 0."""
from PIL import Image, ImageChops

import x7_icons

WIDTH, HEIGHT = 96, 104
SMALL = 76                                  # across, in the middle of the same
SIZE = 5120


def word(colour):
    r, g, b = (round(c * 31 / 255) for c in colour)
    return r | g << 5 | b << 10


def tile(px):
    out = bytearray(32)
    for y in range(8):
        for x in range(8):
            for plane, at in enumerate((y * 2, y * 2 + 1, 16 + y * 2, 17 + y * 2)):
                out[at] |= (px[y * 8 + x] >> plane & 1) << 7 - x
    return bytes(out)


def balanced(block):
    """With its word 4 set, so that all of them add up to 0."""
    block = bytearray(block)
    block[4:6] = bytes(2)
    block[4:6] = (-sum(int.from_bytes(block[i:i + 2], 'little') for i in range(0, len(block), 2)) & 0xffff).to_bytes(2, 'little')
    return bytes(block)


def pack(picture, across, down, colours=15):
    """RGBA, `across` tiles by `down`, 156 in all: (block, preview)."""
    assert picture.size == (across * 8, down * 8) and across * down == 156
    picture = picture.convert('RGBA')
    mask = picture.getchannel('A').point(lambda a: 255 if a > 127 else 0)
    solid = Image.new('RGBA', picture.size, (0, 0, 0, 255))
    solid.alpha_composite(picture)
    solid = solid.convert('RGB')
    palette = sorted({colour for colour, on in zip(solid.getdata(), mask.getdata()) if on})
    if len(palette) <= colours:                         # as it is
        px = [(palette.index(colour) + 1 if on else 0) for colour, on in zip(solid.getdata(), mask.getdata())]
    else:
        few = solid.quantize(colours, Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE)
        palette = few.getpalette()[:colours * 3]
        palette = [tuple(palette[i:i + 3]) for i in range(0, len(palette), 3)]
        px = [(v + 1 if on else 0) for v, on in zip(few.getdata(), mask.getdata())]
    out = bytearray(b'AO'.ljust(128, b'\0'))
    for n, colour in enumerate(palette, 1):
        out[16 + n * 2:18 + n * 2] = word(colour).to_bytes(2, 'little')
    for y in range(down):
        for x in range(across):
            out += tile([px[(y * 8 + v) * across * 8 + x * 8 + u] for v in range(8) for u in range(8)])
    preview = Image.new('RGB', picture.size)
    preview.putdata([tuple((c * 31 + 127) // 255 * 255 // 31 for c in palette[v - 1]) if v else (0, 0, 0) for v in px])
    return balanced(out.ljust(SIZE, b'\0')), preview


# The GBA menus' badges: common/slot_star.h and slot_source.h, whose colours these are
EDGE, INK, PAPER = (48, 32, 8), (40, 40, 47), (250, 250, 250)
SYMBOLS = {**x7_icons.SYMBOLS, 'motion': ('..kkkkk.k', '.k....kk.', 'k....kkk.', 'k........', '........k', '.kkk....k', '.kk....k.', '.k.kkkk..')}
STORES = {
    '3DS': ('ooooooooooo', 'oooowwwoooo', 'ooowooowooo', 'oowwwwwwwoo', 'oowwwwwwwoo', 'oowwowowwoo',
            'oowwwwwwwoo', 'oowwooowwoo', 'oowwwwwwwoo', 'oowwwwwwwoo', 'ooooooooooo'),
    'WII U': ('ccccccccccc', 'ccccccccccc', 'cwwwwwwwwwc', 'wwcccccccww', 'wkcwwwwwckw', 'wwcwwwwwcww',
              'wkcwwwwwcww', 'wwcccccccww', 'cwwwwwwwwwc', 'ccccccccccc', 'ccccccccccc'),
    'NSO': ('rrrrrrrrrrr', 'rrwwwrwwrrr', 'rwrrwrwwwrr', 'rwwrwrwwwwr', 'rwrrwrwwwwr', 'rwrrwrwwrwr',
            'rwrrwrwwwwr', 'rwrrwrwwwwr', 'rwrrwrwwwrr', 'rrwwwrwwrrr', 'rrrrrrrrrrr'),
    'STEAM': ('nnnnnnnnnnn', 'nnnnnnwwwnn', 'nnnnnwnnnwn', 'nnnnnwnwnwn', 'nnnnnwnnnwn', 'wwnnwnwwwnn',
              'nwwwnwnnnnn', 'nnwnnnwnnnn', 'nnwnnnwnnnn', 'nnnwwwnnnnn', 'nnnnnnnnnnn'),
    'EVER': ('dddddddddrr', 'ddddddddddr', 'dwwwwwwwwda', 'dwkkkkkkkwa', 'rakwkwkwkaa', 'awkwkwkwkwd',
             'dwkkkkkkkwd', 'rwwwwwwwwwd', 'rddrrddrrdd', 'dddrrddrddd', 'drrddrrdddd'),
    'ITCH': ('wwwwwwwwwww', 'wiiiiiiiiiw', 'iiwiiwiiwii', 'iwiiwiiwiiw', 'wiiiiiiiiiw', 'wiiwwwwwiiw',
             'wiwwiiiwwiw', 'wiwiiiiiwiw', 'wiiiwwwiiiw', 'wiiiiiiiiiw', 'wwwwwwwwwww'),
    'SET': ('ggggggggggg', 'gggkkkkkkkg', 'gggkwwwwwkg', 'gkkkkkkkwkg', 'gkwwwwwkwkg', 'kkkkkkkwwkg',
            'kwwwwwkwkkg', 'kwwwwwkwkgg', 'kwwwwwkkkgg', 'kkkkkkkgggg', 'ggggggggggg'),
}
PAINT = {'o': (240, 128, 8), 'c': (0, 156, 204), 'r': (228, 8, 24), 'n': (24, 40, 72), 'i': (248, 88, 88), 'g': (232, 168, 32),
         'a': (148, 148, 156), 'd': (64, 64, 74), 'k': INK, 'w': PAPER}


def badged(picture, panel, regions=(), source=None, features=()):
    """The cartridge with its flag, store and symbols on the label, which is `panel` (left, top, width, height) of it."""
    picture = picture.copy()
    left, top, width, height = panel

    def badge(x, y, rows):
        for v, row in enumerate(rows):
            for u, colour in enumerate(row):
                picture.putpixel((x + u, y + v), (*colour, 255))
    edged = lambda rows: [[EDGE] * (len(rows[0]) + 2), *([EDGE, *row, EDGE] for row in rows), [EDGE] * (len(rows[0]) + 2)]
    if regions:
        flag = [[x7_icons._flag(regions[-1] if x > 5 else regions[0], x, y) for x in range(11)] for y in range(8)]
        if regions[0] == 4:                     # this has an edge, so its black needs none
            flag = [[(20, 20, 20) if y < 3 else c for c in row] for y, row in enumerate(flag)]
        badge(left + 1, top + 1, edged(flag))
    if source:
        badge(picture.width // 2 - 6, top + 1, edged([[PAINT[c] for c in row] for row in STORES[source]]))
    for n, name in enumerate(name for name in features if name not in x7_icons.UNUSED):
        rows = edged([[PAPER if c == '.' else INK for c in row] for row in SYMBOLS[name]])
        for y in range(10) if name in x7_icons.CROSSES else ():
            x = (y * 10 + 4) // 9
            rows[y][x] = rows[y][10 - x] = x7_icons.CROSSES[name]
        badge(left + 1 + 12 * n, top + height - 11, rows)
    return picture


SEEN = .55 ** 2, .8 ** 2, .45 ** 2          # how much a difference in red, green and blue shows


def _palette(pixels):
    few = Image.new('RGB', (len(pixels), 1))
    few.putdata(pixels)
    found = few.quantize(15, Image.Quantize.MEDIANCUT, kmeans=6, dither=Image.Dither.NONE).getpalette()[:45]
    found += found[:3] * (15 - len(found) // 3)
    return [tuple(five(c) for c in found[i:i + 3]) for i in range(0, 45, 3)]


def five(c):
    return round(round(c * 31 / 255) * 255 / 31)


def _drawn(solid, palette):
    """(each pixel's colour in the palette, how far off each tile is)"""
    chart = Image.new('P', (1, 1))
    chart.putpalette([c for colour in (palette * 18)[:256] for c in colour])
    px = solid.quantize(palette=chart, dither=Image.Dither.NONE)
    away = ImageChops.difference(px.convert('RGB'), solid).point([min(255, v * v // 16) for v in range(256)] * 3)
    parts = [part.convert('F').reduce(8).getdata() for part in away.split()]
    return [v % 15 for v in px.getdata()], [sum(v * by for v, by in zip(tile_of, SEEN)) for tile_of in zip(*parts)]


def encode(picture, star=(71, 35)):
    """A cartridge, already WIDTH across or near it: (block, preview). star: where a favourite's goes."""
    canvas = Image.new('RGBA', (WIDTH, HEIGHT))
    if picture.width > WIDTH or picture.height > HEIGHT:
        picture = picture.copy()
        picture.thumbnail((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    canvas.alpha_composite(picture.convert('RGBA'), ((WIDTH - picture.width) // 2, HEIGHT - picture.height))
    on = [a > 127 for a in canvas.getchannel('A').getdata()]
    solid = Image.new('RGBA', canvas.size, (0, 0, 0, 255))
    solid.alpha_composite(canvas)
    solid = solid.convert('RGB').point([five(v) for v in range(256)] * 3)
    colours, across, down = list(solid.getdata()), WIDTH // 8, HEIGHT // 8
    places = [[(y * 8 + v) * WIDTH + x * 8 + u for v in range(8) for u in range(8)] for y in range(down) for x in range(across)]
    pixels = [[colours[at] for at in place if on[at]] for place in places]
    if not any(pixels):
        return balanced(b'AO'.ljust(SIZE, b'\0')), Image.new('RGB', canvas.size)
    means = [[sum(channel) / len(px) for channel in zip(*px)] if px else [0, 0, 0] for px in pixels]
    light, warm = [m[0] * .3 + m[1] * .6 + m[2] * .1 for m in means], [m[0] - m[2] for m in means]
    middle = lambda values: sorted(v for v, px in zip(values, pixels) if px)[sum(map(bool, pixels)) // 2]
    label = [3 <= n // across <= 11 and 2 <= n % across <= 9 for n in range(len(places))]
    best = None
    for second in ([v > middle(light) for v in light], [v > middle(warm) for v in warm], label):
        for _ in range(8):                  # each palette from its tiles, then each tile to the nearer palette
            groups = [sum((px for px, two in zip(pixels, second) if two == which), []) for which in (False, True)]
            if not all(groups):
                break
            palettes = [_palette(group) for group in groups]
            drawn = [_drawn(solid, palette) for palette in palettes]
            moved = [bool(px) and b < a for px, a, b in zip(pixels, drawn[0][1], drawn[1][1])]
            wrong = sum(min(a, b) for px, a, b in zip(pixels, drawn[0][1], drawn[1][1]) if px)
            if best is None or wrong < best[0]:
                best = wrong, palettes, drawn, moved
            if moved == second:
                break
            second = moved
    if best is None:                        # one colour
        palettes = [_palette(sum(pixels, []))] * 2
        best = 0, palettes, [_drawn(solid, palettes[0])] * 2, [False] * len(places)
    _, palettes, drawn, second = best
    out, columns, preview = bytearray(b'AO'.ljust(SIZE, b'\0')), [0] * across, [(0, 0, 0)] * len(on)
    for which, palette in enumerate(palettes):
        for n, colour in enumerate(palette, 1):
            out[16 + which * 32 + n * 2:18 + which * 32 + n * 2] = word(colour).to_bytes(2, 'little')
    for n, (place, two) in enumerate(zip(places, second)):
        columns[n % across] |= int(two) << n // across
        out[128 + n * 32:160 + n * 32] = tile([drawn[two][0][at] + 1 if on[at] else 0 for at in place])
        for at in place:
            if on[at]:
                preview[at] = palettes[two][drawn[two][0][at]]
    for x, bits in enumerate(columns):
        out[80 + x * 2:82 + x * 2] = bits.to_bytes(2, 'little')
    shown = Image.new('RGB', canvas.size)
    shown.putdata(preview)
    out[12:14] = bytes(star)
    return balanced(out), shown
