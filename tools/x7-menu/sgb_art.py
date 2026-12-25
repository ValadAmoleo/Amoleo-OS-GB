"""consoles/sgb.png and sgb2.png, 256 by 40, to sgb_art.bin, which patch_screen.py puts in the menu's file.

usage: sgb_art.py        (Pillow is needed here; building the menu only needs sgb_art.bin)
They are the last five rows of a Super Game Boy's border, 256 pixels wide. The two have to be the same
shape: they share their tiles and map, so a colour here is a pair, one for each console, and there are 14.
The 15th is what is round the console, which is black in the pictures: sgb.asm makes it the theme's paper.
The file: how many colours, the two palettes (32 bytes each), five rows of map from FIRST to LAST, 2 KB of tiles."""
from pathlib import Path

HERE = Path(__file__).parent
MODELS = 'sgb', 'sgb2'
ROW = 23                                # the border's first row below the screen
FIRST, LAST = 5, 26                     # the columns with the console in, black outside them
WIDTH = (LAST - FIRST + 1) * 2          # bytes
TILES = 64
PAPER = 15


def tile_bytes(px):
    out = bytearray(32)
    for y in range(8):
        for x in range(8):
            for plane, at in ((0, y * 2), (1, y * 2 + 1), (2, 16 + y * 2), (3, 17 + y * 2)):
                out[at] |= (px[y * 8 + x] >> plane & 1) << 7 - x
    return bytes(out)


def flipped(px, h, v):
    return tuple(px[(7 - y if v else y) * 8 + (7 - x if h else x)] for y in range(8) for x in range(8))


def convert():
    from PIL import Image
    one, two = (Image.open(HERE / 'consoles' / f'{name}.png').convert('RGB') for name in MODELS)
    assert one.size == two.size == (256, 40)
    for im in (one, two):
        for box in ((0, 0, FIRST * 8, 40), ((LAST + 1) * 8, 0, 256, 40)):
            assert not im.crop(box).getbbox(), 'the console is too wide'
    one, two = one.load(), two.load()
    black, outside, more = ((0, 0, 0),) * 2, set(), [(0, 0), (255, 0)]
    while more:                                     # all the black that can be reached from the corners
        x, y = more.pop()
        if (x, y) not in outside and 0 <= x < 256 and 0 <= y < 40 and (one[x, y], two[x, y]) == black:
            outside.add((x, y))
            more += (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)
    pairs = {black: 1}
    tiles = [(0,) * 64, (PAPER,) * 64]              # clear, and paper: sgb.asm uses both
    cells = bytearray()
    for row in range(5):
        for column in range(FIRST, LAST + 1):
            at = [(column * 8 + x, row * 8 + y) for y in range(8) for x in range(8)]
            px = tuple(PAPER if p in outside else pairs.setdefault((one[p], two[p]), len(pairs) + 1) for p in at)
            for flips in range(4):
                if flipped(px, flips & 1, flips >> 1) in tiles:
                    break
            else:
                flips = 0
                tiles.append(px)
            cells += bytes([tiles.index(flipped(px, flips & 1, flips >> 1)), 0x10 | flips << 6])
    assert len(pairs) < PAPER, f'{len(pairs)} colours, and there is room for 14'
    assert len(tiles) <= TILES, f'{len(tiles)} tiles, and there is room for {TILES}'
    out = bytearray([len(pairs)])
    for model in (0, 1):
        colours = b'\0\0' + b''.join(sum((v * 31 // 255) << 5 * i for i, v in enumerate(pair[model])).to_bytes(2, 'little') for pair in pairs)
        out += colours.ljust(32, b'\0')
    return bytes(out + cells + b''.join(map(tile_bytes, tiles)).ljust(TILES * 32, b'\0'))


def parts():
    """(the two palettes, the map, the tiles)"""
    data = (HERE / 'sgb_art.bin').read_bytes()
    size = 5 * WIDTH
    assert len(data) == 65 + size + TILES * 32
    return data[1:65], data[65:65 + size], data[65 + size:]


if __name__ == '__main__':
    made = convert()
    (HERE / 'sgb_art.bin').write_bytes(made)
    print(f'{made[0]} colours, {len(made)} bytes')
