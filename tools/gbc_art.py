"""Turn a cartridge picture into the Game Boy Color file the X7 menu patch loads.

Layout (5632 bytes): sector 0 holds 4 palettes (32 bytes) then one attribute byte
per tile (110). Sectors 1-4 hold the cartridge in greys (GREYS): sectors 1-2 its columns
6-9 then column 4, sectors 3-4 its columns 0-3 then column 5. Sectors 5-8 hold the 110
colour tiles, loaded at VRAM bank 1 8800. The greys come first so a neighbour's piece is
reached with less reading. The 4-column runs are the pieces
shown when the game is a neighbour; all of it turns the game grey as it slides away.
Sectors 9-10 hold the colours line by line (see `_line_colours`): while it waits for a
button the cart rewrites one of the four palettes before each line, so each palette
changes every 4 lines. The tiles are the same either way, so sector 0's palettes are a
complete picture for whenever the cart is too busy to do that.
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
from PIL import Image

COLUMNS, ROWS = 10, 11          # 80 x 88 pixels
WIDTH, HEIGHT = COLUMNS * 8, ROWS * 8
FIRST_PALETTE = 4               # the menu's own text uses the low palettes
SIZE = 11 * 512
LINES = ROWS * 8
MARK = 0x53                    # ends the line colours: the cart looks for it
GREYS = (0, 5, 10, 15)          # the cart's side palette, 5-bit levels


def _tile_bytes(shades):
    return bytes(sum(((s >> bit) & 1) << (7 - x) for x, s in enumerate(shades[row * 8:row * 8 + 8]))
                 for row in range(8) for bit in (0, 1))


def _grey(canvas, first, columns):
    """`columns` tile columns of the cartridge from `first`, in the grey palette."""
    grey = canvas.convert('L')
    return b''.join(_tile_bytes([(v * 3 + 127) // 255 for v in grey.crop((x * 8, y * 8, x * 8 + 8, y * 8 + 8)).getdata()])
                    for y in range(ROWS) for x in range(first, first + columns))


def file_name(rom_name: str) -> str:
    """8.3 name the cart code computes from the ROM's file name (djb2, 32-bit)."""
    value = 5381
    for byte in rom_name.encode('cp936', 'replace'):
        value = (value * 33 + byte) & 0xffffffff
    return f'{value:08X}.ART'


def _five(colour):
    return tuple((c * 31 + 127) // 255 for c in colour)


def _distance(a, b):
    return 2 * (a[0] - b[0]) ** 2 + 4 * (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def _four_colours(pixels):
    strip = Image.new('RGB', (len(pixels), 1))
    strip.putdata(pixels)
    reduced = strip.quantize(4, method=Image.Quantize.MEDIANCUT, kmeans=4).convert('RGB')
    colours = sorted(set(reduced.getdata()), key=sum)
    return (colours + [colours[-1]] * 4)[:4]


def _cost(tile, palette):
    return sum(min(_distance(p, c) for c in palette) for p in tile)


def _line_colours(source, shown, palette_of, static):
    """The colours of each line, keeping the tiles that `static`'s four palettes chose.

    source: the picture; shown: its tiles as (palette, shade) per pixel; static: the 32
    bytes of palettes. Returns the 768-byte stream for the cart and the picture it gives.
    """
    shade = shown
    word = lambda c: (c[0] | c[1] << 5 | c[2] << 10).to_bytes(2, 'little')
    flat = [[int.from_bytes(static[p * 8 + i * 2:p * 8 + i * 2 + 2], 'little') for i in range(4)] for p in range(4)]
    flat = [[(v & 31, v >> 5 & 31, v >> 10 & 31) for v in p] for p in flat]
    colours = [[list(flat[p]) for _ in range(LINES)] for p in range(4)]
    for p in range(4):
        sums = {}
        for y in range(LINES):
            for x in range(COLUMNS * 8):
                if palette_of[y // 8 * COLUMNS + x // 8] == p:
                    total = sums.setdefault((_segment(p, y), shade[y][x]), [0, 0, 0, 0])
                    for c in range(3):
                        total[c] += source[x, y][c]
                    total[3] += 1
        for y in range(LINES):
            for i in range(4):
                if (_segment(p, y), i) in sums:
                    r, g, b, n = sums[_segment(p, y), i]
                    colours[p][y][i] = _five((r // n, g // n, b // n))

    # the state at the top, then for each line the palette rewritten just before it, then
    # the four static palettes to leave behind
    stream = bytearray()
    for p in range(4):
        stream += b''.join(word(c) for c in colours[p][0])
    for y in range(LINES):
        stream += b''.join(word(c) for c in colours[y % 4][y])
    stream += static

    preview = Image.new('RGB', (COLUMNS * 8, LINES))
    preview.putdata([tuple(v * 255 // 31 for v in colours[palette_of[y // 8 * COLUMNS + x // 8]][y][shade[y][x]])
                     for y in range(LINES) for x in range(COLUMNS * 8)])
    return bytes(stream), preview


def _segment(palette, line):
    """Which colours `palette` holds on `line`: it is rewritten on lines 4k + palette."""
    return max(0, (line - palette) // 4)


def encode(picture: Image.Image, background=(0, 0, 0)) -> tuple[bytes, Image.Image]:
    """Return the file bytes and a preview of what the cart will show."""
    fitted = picture.convert('RGBA')
    fitted.thumbnail((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    canvas = Image.new('RGBA', (WIDTH, HEIGHT), background + (255,))
    canvas.alpha_composite(fitted, ((WIDTH - fitted.width) // 2, (HEIGHT - fitted.height) // 2))
    canvas = canvas.convert('RGB')
    tiles = [list(canvas.crop((x * 8, y * 8, x * 8 + 8, y * 8 + 8)).getdata())
             for y in range(ROWS) for x in range(COLUMNS)]
    # Start the four palettes from tiles of different brightness, then refine.
    order = sorted(range(len(tiles)), key=lambda i: sum(map(sum, tiles[i])))
    groups = [order[i * len(order) // 4:(i + 1) * len(order) // 4] for i in range(4)]
    for _ in range(6):
        palettes = [_four_colours([p for i in g for p in tiles[i]]) if g else [background] * 4
                    for g in groups]
        choice = [min(range(4), key=lambda n: _cost(t, palettes[n])) for t in tiles]
        groups = [[i for i, c in enumerate(choice) if c == n] for n in range(4)]

    head = bytearray()
    for palette in palettes:
        for colour in palette:
            r, g, b = _five(colour)
            head += (r | g << 5 | b << 10).to_bytes(2, 'little')
    head += bytes(0x08 | (FIRST_PALETTE + n) for n in choice)        # bit 3: VRAM bank 1

    data = bytearray()
    shown = [[0] * WIDTH for _ in range(HEIGHT)]                    # each pixel's shade
    for index, (tile, number) in enumerate(zip(tiles, choice)):
        palette = palettes[number]
        shades = [min(range(4), key=lambda s: _distance(p, palette[s])) for p in tile]
        for row in range(8):
            line = shades[row * 8:row * 8 + 8]
            for bit in (0, 1):
                data.append(sum(((s >> bit) & 1) << (7 - x) for x, s in enumerate(line)))
        for i, shade in enumerate(shades):
            shown[index // COLUMNS * 8 + i // 8][index % COLUMNS * 8 + i % 8] = shade
    stream, preview = _line_colours(canvas.load(), shown, choice, bytes(head[:32]))
    out = bytes(head).ljust(512, b'\0')
    for edge, middle in ((6, 4), (0, 5)):
        out += (_grey(canvas, edge, 4) + _grey(canvas, middle, 1)).ljust(2 * 512, b'\0')
    out += bytes(data).ljust(4 * 512, b'\0')
    out += (stream + bytes([MARK])).ljust(2 * 512, b'\0')
    return out, preview
