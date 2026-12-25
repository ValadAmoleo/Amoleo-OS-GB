"""Colour the shells that are not the usual shape (drawn by generate_special_shells.py).

Copyright 2026. GPL-3.0-or-later.
"""
from functools import lru_cache
from PIL import Image, ImageChops

SPARKLE = 100
CLEAR = 150


def _ink(tone, colour):
    if tone >= 128:
        return colour + ((255 - colour) * (tone - 128) + 63) // 127
    return colour - (colour * (128 - tone) + 64) // 128


def _coloured(path, colour, finish, opacity=255):
    """A grey picture in a plastic's colour; clear plastic keeps its lines and edges solid."""
    image = Image.open(path).convert('RGBA')
    rgb, out = bytes.fromhex(colour), []
    for i, (tone, _, _, alpha) in enumerate(image.getdata()):
        pixel = [_ink(tone, c) for c in rgb]
        if finish != 'solid':
            alpha = alpha * min(255, opacity + abs(tone - 128) * 2) // 255
            if finish == 'glitter' and alpha:
                h = ((i % image.width * 0x9e3779b9) ^ (i // image.width * 0x85ebca6b)) & 0xffffffff
                h ^= h >> 15
                h = h * 0x2c1b3c6d & 0xffffffff
                h ^= h >> 12
                if h % 100 == 0:
                    pixel = [(c * (255 - SPARKLE) + 255 * SPARKLE) // 255 for c in pixel]
                    alpha = 255
        out.append((*pixel, alpha))
    image.putdata(out)
    return image


@lru_cache(maxsize=64)
def special_face(folder, shape, colour, finish, cover, real):
    """The empty shell on the converter's canvas. `cover` is the battery cover's own colour, if any."""
    name, style = shape.lower(), 'real' if real else 'flat'
    face = _coloured(folder / f'{name}_{style}.png', colour, finish, CLEAR)
    door = folder / f'{name}_door_{style}.png'
    if door.is_file():
        face.alpha_composite(_coloured(door, cover or colour, 'solid' if cover else finish, CLEAR))
    if finish != 'solid':
        inside = Image.open(folder / f'{name}_inside.png').convert('RGBA')
        inside.alpha_composite(face)
        # The menus have no see-through pixels: keep the outline of the solid shell.
        outline = Image.open(folder / f'{name}_{style}.png').getchannel('A')
        if door.is_file():
            outline = ImageChops.lighter(outline, Image.open(door).getchannel('A'))
        inside.putalpha(outline)
        face = inside
    screws = folder / f'{name}_screws.png'
    if screws.is_file():
        face.alpha_composite(Image.open(screws).convert('RGBA'))
    return face
