"""The SNES version's file for the card, and a cartridge of it for emulators.

usage: snes_file.py <test cartridge.gb> <picture.ART>...       two shelves of them, after x7_snes.py's encode"""
import re
import sys
from functools import cache
from pathlib import Path

HERE = Path(__file__).parent
sys.path += [str(HERE), str(HERE.parent), str(HERE.parents[2] / 'hub/tools')]
import x7_snes                      # noqa: E402
from asm import assemble            # noqa: E402
from asm816 import assemble as assemble_snes    # noqa: E402

RAM = {'link_now': 0xd800, 'head': 0xd810, 'head_words': 0xd818, 'shelf_games': 0xd8a0, 'shelf_picked': 0xd8a1, 'shelf_first': 0xd8a2, 'shelf_start': 0xd8a3, 'shelf_star': 0xd8a4, 'shelf_versions': 0xd8a5, 'shelf_big': 0xd8a6, 'shelf_view': 0xd8a7, 'view_at': 0xd8a8, 'view_first': 0xd8aa}


PROGRAM, MORE_AT, BLOCK = 4096, 1280, x7_snes.SIZE
SOURCES = 'shelf.asm', 'split.asm', 'panel.asm', 'versions.asm', 'view.asm', 'pan.asm', 'box_start.asm', 'box.asm', 'box_zoom.asm'      # sent with DATA_TRN, what comes with the letters, a block of its own, and two for a box


@cache
def program():
    """(the five parts, their labels)"""
    code, labels = assemble_snes('\n'.join((HERE / name).read_text() for name in SOURCES), 0x7eb000)
    at = [0, *(labels[f'<{n}>'] for n in range(1, 5)), None]
    first, more, last, box, zoom = (code[a:b] for a, b in zip(at, at[1:]))
    assert len(first) <= PROGRAM, f'the SNES program is {len(first)} of {PROGRAM} bytes'
    assert len(more) <= x7_snes.SIZE - MORE_AT, f'and its other part {len(more)} of {x7_snes.SIZE - MORE_AT}'
    assert len(last) <= x7_snes.SIZE - 128, f'and the last {len(last)}'
    assert len(box) <= x7_snes.SIZE - 128, f'and box.asm {len(box)}'
    assert len(zoom) <= labels['ZOOM_ROOM'], f'and box_zoom.asm {len(zoom)}'
    return first.ljust(PROGRAM, b'\0'), more, last, box, zoom, labels


def letters():
    """The GBA menus' letters, 6 by 12, for ASCII 32 to 127, and behind them the rest of the program."""
    text = (HERE.parents[2] / 'hub/shared/slot_menu_font.inc').read_text()
    glyphs = bytes(int(n, 16) for n in re.findall(r'0x[0-9a-f]{2}', text))[:95 * 12]
    assert not any(b & 0x80 for b in glyphs)
    return x7_snes.balanced(((b'AO'.ljust(128, b'\0') + glyphs).ljust(MORE_AT, b'\0') + program()[1]).ljust(x7_snes.SIZE, b'\0'))


@cache
def file():
    """(the card's file: the program, the letters, the two consoles, the last of the program, box.asm and box_zoom.asm; the program's labels)"""
    from PIL import Image
    code, _, last, box, zoom, labels = program()
    consoles = [x7_snes.pack(Image.open(HERE.parent / 'consoles' / f'{name}-snes.png'), 26, 6)[0] for name in ('sgb', 'sgb2')]
    return code + letters() + b''.join(consoles) + b''.join(x7_snes.balanced((b'AO'.ljust(128, b'\0') + part).ljust(x7_snes.SIZE, b'\0')) for part in (last, box, zoom)), labels


def cartridge(shelves, texts=(bytes(512),), versions=3, views=({}, {}, {})):
    """shelves: two lists of (name, picture), and as many of the second as the first's games have for versions. texts: what Start shows, as snes_part.py has the menu send it.
    views: a box's pictures, a manual's and About this game's, {(page, screen): file}, both from 0."""
    whole, labels = file()
    whole += b''.join(picture for shelf in shelves for _, picture in shelf)
    text_at, whole = len(whole) // 512, whole + b''.join(texts)
    views_at, index = len(whole) // 512, bytearray(512)
    whole += bytes(512)
    for n, pictures in enumerate(views):
        for (page, screen), data in pictures.items():
            at = n * 128 + (page * 8 + screen) * 2
            index[at:at + 2] = (len(whole) // 512).to_bytes(2, 'little')
            whole += data
    whole = whole[:views_at * 512] + index + whole[(views_at + 1) * 512:]
    names = 'game_names:\n' + ''.join(f'    db "{name}",0\n' for shelf in shelves for name, _ in shelf)
    source = '\n'.join(((HERE / 'test_cart.asm').read_text(), (HERE / 'link_start.asm').read_text(), (HERE / 'link.asm').read_text(), (HERE / 'link_both.asm').read_text(), names))
    code, symbols = assemble(source, 0x150, {**RAM, 'snes_nmi': labels['nmi'] & 0xffff, 'TEXT_AT': text_at, 'TEXTS': len(texts), 'GAMES_ONE': len(shelves[0]), 'GAMES_TWO': len(shelves[1]), 'VERSIONS': versions, 'VIEWS': views_at})
    rom = bytearray(0x4000)
    rom[0x100:0x104] = b'\0\xc3\x50\x01'
    rom[0x134:0x144] = b'SNES SHELF'.ljust(16, b'\0')
    size = max(3, (len(whole) // 0x4000 + 1).bit_length() - 1)
    rom[0x146:0x14c] = bytes([3, 0x19, size, 0, 1, 0x33])   # an SGB's, MBC5, 256 KB or more
    rom[0x150:0x150 + len(code)] = code
    assert len(whole) <= ((2 << size) - 1) * 0x4000 and size < 8
    rom += whole.ljust(((2 << size) - 1) * 0x4000, b'\0')
    return rom, symbols, labels


def text_block(cells, help_line=b'', number=1, settings=bytes((2, 0, 0))):
    """What snes_part.py's code sends for a screen of text: 360 bytes."""
    out = bytearray(b'AO\x15\x70\0\0' + bytes([number, len(help_line)]) + settings).ljust(16, b'\0') + cells
    out[4:6] = sum(out[6:]).to_bytes(2, 'little')
    return bytes((out.ljust(384, b'\0') + help_line).ljust(512, b'\0'))
