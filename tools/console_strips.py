#!/usr/bin/env python3
"""Draw the console strips at the foot of the shelf into common/slot_console_art.h.

Each strip is 240x19 indexes into a short list of shades, so one drawing serves
every colourway: the firmware mixes the shades from the chosen colour.
"""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
W, H = 240, 19
TINT, METAL_BASE, FIXED = 1, 2, 3
MOUTH = 108  # the slot opening: every cartridge on the shelf is 104 wide
shades = [(0, 0, (0, 0, 0))]            # 0 is transparent

class Shade(int):
    """A palette index that remembers how it was mixed."""

def shade(base, mix, rgb=(0, 0, 0)):
    key = (base, mix, rgb)
    if key not in shades:
        shades.append(key)
    s = Shade(shades.index(key))
    s.key = key
    return s

C, METAL = shade(TINT, 0), shade(METAL_BASE, 0)

def fix(r, g, b):
    return shade(FIXED, 0, (r, g, b))

def lite(c, t):
    return shade(c.key[0], round(t * 100))

def dim(c, t):
    return shade(c.key[0], -round(t * 100))

def body(d, c, x0, x1, top, radius, gloss=0.22):
    """A console edge: outline, lit top lip, shade towards the bottom."""
    d.rounded_rectangle([x0, top, x1, H + radius], radius, fill=c, outline=dim(c, .6))
    d.line([x0 + radius, top + 1, x1 - radius, top + 1], fill=lite(c, gloss + .15))
    d.line([x0 + radius // 2 + 1, top + 2, x1 - radius // 2 - 1, top + 2], fill=lite(c, gloss))
    d.rectangle([x0 + 1, H - 4, x1 - 1, H - 1], fill=dim(c, .14))

def mouth(d, c, top, w=86, depth=4):
    """The slot the cartridge goes into, centred and as wide as the cartridge."""
    w = MOUTH
    x0, x1 = 120 - w // 2, 120 + w // 2 - 1
    d.rectangle([x0 - 2, top, x1 + 2, top + depth + 1], fill=dim(c, .3))
    d.rectangle([x0, top, x1, top + depth], fill=fix(8, 8, 10))
    d.line([x0 - 2, top + depth + 2, x1 + 2, top + depth + 2], fill=lite(c, .25))

def screw(d, c, x, y):
    d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=lite(c, .45), outline=dim(c, .55))
    d.point((x, y), fill=dim(c, .6))

def gba(d, c):          # wide, sloping shoulders, big L and R
    for x0, x1 in ((2, 46), (193, 237)):
        d.rounded_rectangle([x0, 1, x1, 12], 6, fill=dim(c, .22), outline=dim(c, .65))
        d.line([x0 + 6, 2, x1 - 6, 2], fill=lite(c, .3))
    body(d, c, 0, 239, 5, 12)
    x = 120 - MOUTH // 2
    d.polygon([(x - 10, 5), (x - 4, 1), (243 - x, 1), (249 - x, 5)], fill=c, outline=dim(c, .6))
    d.line([x - 3, 2, 242 - x, 2], fill=lite(c, .35))
    mouth(d, c, 5)
    screw(d, c, 120, 15)

def sp(d, c):           # square clamshell: two flat halves and a hinge line
    body(d, c, 8, 231, 4, 4)
    d.line([8, 10, 231, 10], fill=dim(c, .55)); d.line([8, 11, 231, 11], fill=lite(c, .28))
    for x in (16, 206):
        d.rectangle([x, 1, x + 17, 4], fill=dim(c, .2), outline=dim(c, .65))
    mouth(d, c, 4, depth=4)
    d.rectangle([186, 14, 193, 15], fill=fix(80, 220, 90)); d.rectangle([197, 14, 200, 15], fill=fix(255, 160, 40))

def micro(d, c):        # small, with a rim of bare metal round a coloured face
    metal = METAL
    body(d, metal, 44, 195, 4, 9, gloss=.5)
    d.rounded_rectangle([50, 9, 189, H + 8], 6, fill=c, outline=dim(c, .5))
    d.line([58, 10, 181, 10], fill=lite(c, .3))
    mouth(d, metal, 4, depth=3)
    for x in (48, 188):
        d.rectangle([x, 1, x + 3, 4], fill=dim(metal, .2))
    d.point((174, 15), fill=fix(90, 170, 255)); d.point((175, 15), fill=fix(90, 170, 255))

def pocket(d, c):       # from the back: the ribbed lower half with L and R on its corners
    d.rounded_rectangle([36, 8, 203, H + 4], 3, fill=c, outline=dim(c, .6))
    mouth(d, c, 8, w=120, depth=2)
    for x0 in (36, 187):
        d.rounded_rectangle([x0, 7, x0 + 16, 12], 2, fill=c, outline=dim(c, .7))
        d.line([x0 + 2, 8, x0 + 14, 8], fill=lite(c, .4))
    for y in (14, 17):                       # ribs
        d.line([41, y, 198, y], fill=dim(c, .65)); d.line([41, y + 1, 198, y + 1], fill=lite(c, .16))

def pocket_back(d, c):  # the upper half, behind the cartridge as it goes in
    # the firmware carries this panel on up the screen, behind the cartridge
    d.rectangle([36, -1, 203, H + 1], fill=dim(c, .22), outline=dim(c, .6))
    d.polygon([(115, 3), (124, 3), (120, 6), (119, 6)], outline=dim(c, .7))   # insert arrow
    pocket(d, c)

def ds(d, c):           # thick, chunky DS: slot-2 door, pillowy corners, strap post
    body(d, c, 0, 239, 3, 8, gloss=.18)
    d.rounded_rectangle([113 - MOUTH // 2, 1, 126 + MOUTH // 2, 14], 4, fill=c, outline=dim(c, .5))
    d.line([117 - MOUTH // 2, 2, 122 + MOUTH // 2, 2], fill=lite(c, .3))
    mouth(d, c, 3, depth=4)
    d.line([0, 11, 108 - MOUTH // 2, 11], fill=dim(c, .45)); d.line([131 + MOUTH // 2, 11, 239, 11], fill=dim(c, .45))
    d.ellipse([200, 4, 206, 9], fill=dim(c, .7))            # microphone side detail
    d.rectangle([28, 4, 40, 7], fill=dim(c, .5))            # stylus / strap post

def dslite(d, c):       # thinner, one long glossy curve
    body(d, c, 4, 235, 5, 14, gloss=.45)
    d.line([20, 8, 70, 8], fill=lite(c, .65)); d.line([172, 8, 218, 8], fill=lite(c, .45))
    d.line([4, 12, 235, 12], fill=dim(c, .35))
    mouth(d, c, 5, depth=3)
    d.rectangle([200, 15, 207, 15], fill=dim(c, .5))

def player(d, c):       # the unit under a GameCube: squat box, feet, vents
    body(d, c, 18, 221, 3, 3, gloss=.15)
    d.rectangle([18, 13, 221, 14], fill=dim(c, .45))
    for x in range(24, 46, 4):
        d.line([x, 6, x, 10], fill=dim(c, .5))
        d.line([239 - x, 6, 239 - x, 10], fill=dim(c, .5))
    d.rectangle([18, 16, 34, 18], fill=dim(c, .55)); d.rectangle([205, 16, 221, 18], fill=dim(c, .55))
    mouth(d, c, 3, w=90, depth=5)
    d.rectangle([116, 15, 123, 16], fill=lite(c, .35))


# name, drawing, colourways. The order is the firmware's device number.
DEVICES = [
    ('GBA', gba, [('Indigo', (78, 66, 146)), ('Glacier', (120, 170, 200)), ('Black', (44, 44, 48)), ('Arctic', (222, 224, 226))]),
    ('GBA SP', sp, [('Platinum', (176, 178, 184)), ('Onyx', (44, 44, 48)), ('Cobalt', (40, 74, 160)), ('Flame', (178, 42, 42))]),
    ('GBA Micro', micro, [('Black', (44, 44, 48)), ('Silver', (168, 172, 180)), ('Blue', (52, 96, 176)), ('Pink', (222, 130, 162))]),
    ('Pocket', pocket, [('Black', (38, 38, 42)), ('White', (226, 226, 222))]),
    ('DS', ds, [('Titanium', (160, 162, 168)), ('Blue', (40, 110, 190)), ('Graphite', (60, 60, 66)), ('White', (228, 230, 232))]),
    ('DS Lite', dslite, [('White', (232, 234, 236)), ('Black', (30, 30, 34)), ('Ice Blue', (150, 200, 226)), ('Pink', (236, 140, 150))]),
    ('Player', player, [('Indigo', (78, 66, 146)), ('Black', (40, 40, 44)), ('Orange', (222, 110, 30)), ('Platinum', (172, 174, 180))]),
]

def indexes(draw):
    im = Image.new('L', (W, H), 0)
    draw(ImageDraw.Draw(im), C)
    return im.tobytes()

def rows(strip):
    return ['    ' + ','.join(map(str, strip[i:i + 40])) + ',' for i in range(0, len(strip), 40)]

def rgb(c):
    return 'SLOT_RGB(%d,%d,%d)' % c

def main():
    strips = [indexes(draw) for _, draw, _ in DEVICES]
    back = indexes(pocket_back)
    out = ['/* Generated by tools/console_strips.py. GPL-3.0. */',
           '#ifndef SLOT_CONSOLE_ART_H', '#define SLOT_CONSOLE_ART_H',
           '#define SLOT_CONSOLES %d' % len(DEVICES),
           '#define SLOT_SHADES %d' % len(shades),
           'typedef struct {unsigned char base;signed char mix;uint16_t fixed;} SlotShade;',
           'static const SlotShade slot_shades[SLOT_SHADES]={']
    out += ['    {%d,%d,%s},' % (b, m, rgb(f)) for b, m, f in shades]
    out += ['};', 'static const char *const slot_console_names[SLOT_CONSOLES]={%s};' % ','.join('"%s"' % n for n, _, _ in DEVICES)]
    out += ['static const unsigned char slot_tint_counts[SLOT_CONSOLES]={%s};' % ','.join(str(len(c)) for _, _, c in DEVICES)]
    out += ['static const char *const slot_tint_names[SLOT_CONSOLES][4]={']
    out += ['    {%s},' % ','.join('"%s"' % n for n, _ in c) for _, _, c in DEVICES]
    out += ['};', 'static const uint16_t slot_tints_rgb[SLOT_CONSOLES][4]={']
    out += ['    {%s},' % ','.join(rgb(v) for _, v in c) for _, _, c in DEVICES]
    out += ['};', 'static const unsigned char slot_strips[SLOT_CONSOLES][240*19]={']
    for strip in strips:
        out += ['    {'] + rows(strip) + ['    },']
    out += ['};',
            '/* The Pocket has more behind the cartridge than in front of it. */',
            '#define SLOT_POCKET %d' % [n for n, _, _ in DEVICES].index('Pocket'),
            'static const unsigned char slot_pocket_back[240*19]={']
    out += rows(back) + ['};', '#endif', '']
    (ROOT / 'common/slot_console_art.h').write_bytes('\r\n'.join(out).encode())
    print('%d consoles, %d shades' % (len(DEVICES), len(shades)))

main()
