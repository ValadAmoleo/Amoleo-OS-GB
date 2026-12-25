"""Draw the shells of the cartridges that are not the usual shape.

  dozer     Drill Dozer: a ridged grip above the label
  twisted   WarioWare: Twisted!: a deep rounded top over the gyro and motor
  tall      Yoshi, Boktai, Koro Koro Puzzle: a tall rounded top
  rumble    Game Boy Color rumble games: a thin label over a battery cover

Everything is drawn here, on the converter's canvas of three times the menu's size.
The part that goes into the console is always as wide as an ordinary cartridge, so it
fits the console's slot; the heights are squeezed to what the menus can hold.
Each shape gives assets/slot/special/<shape>_<real|flat>.png, in greys that
convert_labels.py colours (128 is the plastic's own colour), and _inside.png, what shows
through clear plastic. The rumble shape has _door_<real|flat>.png, its battery cover, too.
Build-only; needs Pillow. Copyright 2026. GPL-3.0-or-later.
"""
from pathlib import Path
import math
import random
from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / 'assets/slot/special'
SS = 4
PLASTIC = 128
RUMBLE = 312, 330            # two rows of the menu's shorter than the others, which is how a menu tells them apart
BOARD, CHIP, GOLD, STEEL = (44, 128, 80), (34, 36, 40), (196, 160, 78), (176, 178, 184)


class Layer:
    """Drawing in canvas units, smoothed by drawing large."""
    def __init__(self, size):
        self.size = size
        self.image = Image.new('RGBA', (size[0] * SS, size[1] * SS))
        self.draw = ImageDraw.Draw(self.image)

    def _c(self, colour):
        return (colour,) * 3 + (255,) if isinstance(colour, int) else (*colour, 255)

    def box(self, x0, y0, x1, y1, colour, radius=0, corners=(True,) * 4):
        self.draw.rounded_rectangle([v * SS for v in (x0, y0, x1, y1)], radius * SS, fill=self._c(colour), corners=corners)

    def oval(self, x0, y0, x1, y1, colour):
        self.draw.ellipse([v * SS for v in (x0, y0, x1, y1)], fill=self._c(colour))

    def shape(self, points, colour):
        self.draw.polygon([(x * SS, y * SS) for x, y in points], fill=self._c(colour))

    def groove(self, x0, x1, y, deep=3.5):
        self.box(x0, y + deep, x1, y + deep * 1.8, 168, deep / 3)
        self.box(x0, y, x1, y + deep, 74, deep / 3)

    def raised(self, x0, y0, x1, y1, radius, fill=PLASTIC):
        """A panel standing out of the plastic, lit from above."""
        self.box(x0 - 1.5, y0 - 1.5, x1 + 1.5, y1 + 1.5, 182, radius + 1)
        self.box(x0 - .5, y0 + 1, x1 + 2, y1 + 2.5, 72, radius + 1)
        self.box(x0, y0, x1, y1, fill, radius)

    def well(self, x, y, w, h):
        """The recess a label sits in."""
        self.box(x - 4, y - 4, x + w + 4, y + h + 4, 78, 6)
        self.box(x - 1, y - 1, x + w + 4, y + h + 4, 172, 5)

    def paste(self, image):
        self.image.alpha_composite(image)
        self.draw = ImageDraw.Draw(self.image)

    def rim(self, width):
        """Light along the upper edges of the outline, shade along the lower ones."""
        alpha, step = self.image.getchannel('A'), width * SS
        blank = Image.new('L', alpha.size)
        def moved(dy):
            shifted = blank.copy()
            shifted.paste(alpha, (0, dy))
            return shifted
        for edge, tone, strength in ((ImageChops.subtract(alpha, moved(step)), 205, 200),
                                     (ImageChops.subtract(alpha, moved(-step)), 62, 190)):
            layer = Image.new('RGBA', alpha.size, (tone,) * 3 + (0,))
            layer.putalpha(edge.point(lambda v: v * strength // 255))
            self.paste(layer)

    def glow(self, x0, y0, x1, y1, tone, strength, blur):
        """A soft patch of light or shade, kept inside the outline."""
        mask = Image.new('L', self.image.size)
        ImageDraw.Draw(mask).rounded_rectangle([v * SS for v in (x0, y0, x1, y1)], 12 * SS, fill=strength)
        mask = ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(blur * SS)), self.image.getchannel('A'))
        layer = Image.new('RGBA', self.image.size, (tone,) * 3 + (0,))
        layer.putalpha(mask)
        self.paste(layer)

    def done(self, grain=0):
        image = self.image.resize(self.size, Image.Resampling.LANCZOS)
        if grain:
            noise, pixels = random.Random(7), image.load()
            for y in range(image.height):
                for x in range(image.width):
                    r, g, b, a = pixels[x, y]
                    if a:
                        n = noise.randint(-grain, grain)
                        pixels[x, y] = (*(max(0, min(255, v + n)) for v in (r, g, b)), a)
        return image


def arched(layer, x0, x1, top, bottom, depth, square):
    """A lid whose top is one smooth curve, `depth` tall; the larger `square`, the flatter."""
    middle, half = (x0 + x1) / 2, (x1 - x0) / 2
    points = []
    for n in range(-180, 181):
        t = math.sin(math.radians(n / 2))
        points.append((middle + half * t, top + depth * (1 - (1 - abs(t) ** square) ** (1 / square))))
    layer.shape(points + [(x1, bottom), (x0, bottom)], PLASTIC)


def gba_body(layer, lid):
    """The part below the lid: an ordinary cartridge's width, with the lip above it."""
    layer.box(10, lid - 20, 350, 288, PLASTIC, 6, (False, False, True, True))
    layer.box(0, lid - 34, 360, lid, PLASTIC, 9, (False, False, True, True))


def gba_marks(layer, lid, real):
    layer.box(10, lid, 350, lid + 4, 70)                                          # the lip's shadow
    layer.well(39, 126, 282, 129)
    layer.shape([(156, 270), (204, 270), (180, 281)], 76)
    layer.shape([(163, 272), (197, 272), (180, 279)], 112)
    if real:
        layer.glow(12, 262, 348, 292, 60, 70, 6)
        layer.glow(8, lid - 26, 352, lid - 12, 190, 60, 5)


def dozer(real):
    s = Layer((360, 288))
    s.box(10, 0, 350, 80, PLASTIC, 30, (True, True, False, False))
    s.shape([(10, 28), (350, 28), (360, 90), (0, 90)], PLASTIC)
    gba_body(s, 116)
    s.rim(5)
    for n, y in enumerate((17, 34, 51, 68)):
        s.groove(30 - n * 5, 330 + n * 5, y, 4)
        if real:
            s.glow(30 - n * 5, y + 7, 330 + n * 5, y + 13, 190, 80, 2)
    s.raised(112, 88, 248, 101, 6)
    gba_marks(s, 116, real)
    return s


def twisted(real):
    s = Layer((360, 288))
    arched(s, 6, 354, 0, 100, 84, 2.6)
    s.shape([(6, 78), (354, 78), (360, 98), (0, 98)], PLASTIC)
    gba_body(s, 116)
    s.rim(6)
    s.box(40, 78, 320, 81, 92, 1)                                                 # where the front steps back
    s.box(40, 81, 320, 83, 172, 1)
    s.raised(112, 92, 248, 104, 6)
    if real:
        s.glow(60, 14, 250, 26, 232, 150, 5)
        s.glow(20, 60, 340, 80, 74, 70, 7)
    else:
        s.box(110, 13, 230, 17, 214, 2)
    gba_marks(s, 116, real)
    return s


def tall(real):
    s = Layer((360, 288))
    arched(s, 2, 358, 0, 100, 60, 3.6)
    gba_body(s, 116)
    s.rim(6)
    s.box(34, 30, 326, 96, 88, 30)                                                # the thumb rest, pressed in
    s.box(35, 33, 325, 97, 170, 30)
    s.box(36, 33, 324, 94, 122, 29)
    if real:
        s.glow(44, 36, 316, 52, 84, 90, 6)
        s.glow(50, 76, 310, 92, 186, 80, 6)
        s.glow(60, 8, 300, 18, 215, 120, 4)
    s.box(96, 56, 264, 72, 96, 5)
    s.box(98, 59, 264, 73, 152, 5)
    s.box(98, 58, 262, 71, 122, 5)
    gba_marks(s, 116, real)
    return s


def gba_inside(kind):
    s = Layer((360, 288))
    s.box(16, 60, 344, 282, (62, 66, 68), 4)
    s.box(24, 96, 336, 268, BOARD, 3)
    if kind == 'twisted':
        s.box(66, 26, 294, 100, BOARD, 6)
        s.box(84, 34, 146, 88, CHIP, 5)                                           # the motor
        s.box(96, 44, 134, 78, (92, 94, 98), 12)
        s.box(218, 34, 276, 88, CHIP, 5)                                          # the gyro
        s.box(168, 44, 196, 74, (206, 206, 200), 3)
    else:
        s.box(24, 18, 336, 100, BOARD, 6)
        for x in (112, 176, 236):
            s.box(x, 32, x + 40, 62, CHIP, 3)
            for y in (35, 43, 51):
                s.box(x - 5, y, x, y + 4, STEEL)
                s.box(x + 40, y, x + 45, y + 4, STEEL)
        s.oval(52, 28, 88, 64, (222, 200, 120))                                   # the light sensor
        s.oval(60, 36, 80, 56, (120, 96, 60))
    s.oval(168, 104, 192, 122, STEEL)
    for n in range(32):
        s.box(38 + n * 9, 268, 44 + n * 9, 286, GOLD)
    return s


DOOR = (126, 190)                                                                 # its top and bottom


def rumble(real):
    s = Layer(RUMBLE)
    s.box(8, 150, 304, 330, PLASTIC, 6, (False, False, True, True))
    s.box(3, 0, 309, 192, PLASTIC, 17, (True, True, False, False))
    s.rim(5)
    s.box(8, 192, 304, 197, 60)
    s.well(18, 15, 276, 111)
    s.raised(60, 208, 252, 238, 6, 118)
    for x in (92, 120, 148, 176, 204):                                            # the lettering, too small to read
        s.box(x, 216, x + 16, 230, 88, 3)
    s.raised(104, 262, 208, 280, 9, 118)
    s.groove(20, 290, 300, 3)
    if real:
        s.glow(12, 309, 300, 333, 60, 70, 6)
        s.glow(12, 196, 300, 206, 60, 80, 5)
    for x in (32, 280):
        s.oval(x - 13, 256, x + 13, 282, 66)
    return s


def rumble_door(real):
    """A cover that bulges over the battery, with its catch at the top."""
    s, (top, bottom) = Layer(RUMBLE), DOOR
    s.box(3, top, 309, bottom, PLASTIC, 5)
    for y in range(top, bottom):
        k = (y - top) / (bottom - top)
        light = max(0, 1 - abs(k - .3) / .26)
        tone = 128 + int(74 * light) - int(66 * max(0, k - .52) / .48) if real else \
            (182 if .2 < k < .38 else 84 if k > .84 else 128)
        s.box(4, y, 308, y + 1.2, tone)
    for x in (58, 251):
        s.box(x, top + 2, x + 3, bottom - 2, 70)
    s.box(114, top - 3, 198, top + 17, 62, 4)
    s.box(117, top, 195, top + 13, 150, 3)
    s.shape([(141, top + 28), (171, top + 28), (156, top + 44)], 66)
    s.shape([(146, top + 29), (166, top + 29), (156, top + 40)], 196)
    s.box(3, top - 2, 309, top + 1, 66)
    s.box(3, bottom, 309, bottom + 3, 52)
    return s


def rumble_inside():
    s = Layer(RUMBLE)
    s.box(14, 8, 298, 324, (58, 62, 66), 6)
    s.box(20, 196, 292, 302, BOARD, 3)
    s.box(24, 132, 288, 186, (190, 192, 198), 8)                                  # the AAA battery
    s.box(48, 132, 210, 186, (52, 116, 84), 2)
    s.box(210, 132, 252, 186, CHIP)
    s.oval(40, 204, 102, 266, (206, 208, 212))                                    # the save battery
    s.oval(47, 211, 95, 259, (164, 168, 174))
    s.box(126, 208, 176, 290, CHIP, 3)
    s.box(196, 208, 236, 264, CHIP, 3)
    for y in range(212, 286, 9):
        s.box(118, y, 126, y + 4, STEEL)
        s.box(176, y, 184, y + 4, STEEL)
    for n in range(32):
        s.box(26 + n * 8.2, 300, 31.5 + n * 8.2, 328, GOLD)
    return s


def screws():
    """Metal, whatever the plastic: drawn last."""
    s = Layer(RUMBLE)
    for x in (32, 280):
        s.oval(x - 9, 260, x + 9, 278, (186, 188, 194))
        s.box(x - 7, 267, x + 7, 271, (84, 86, 92))
        s.box(x - 2, 262, x + 2, 276, (84, 86, 92))
    return s


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, make in (('dozer', dozer), ('twisted', twisted), ('tall', tall), ('rumble', rumble), ('rumble_door', rumble_door)):
        make(True).done(grain=5).save(OUT / f'{name}_real.png', optimize=True)
        make(False).done().save(OUT / f'{name}_flat.png', optimize=True)
    for name in ('twisted', 'tall'):
        gba_inside(name).done().save(OUT / f'{name}_inside.png', optimize=True)
    gba_inside('tall').done().save(OUT / 'dozer_inside.png', optimize=True)
    rumble_inside().done().save(OUT / 'rumble_inside.png', optimize=True)
    screws().done().save(OUT / 'rumble_screws.png', optimize=True)
    print(len(list(OUT.glob('*.png'))), 'pictures in', OUT)


if __name__ == '__main__':
    main()
