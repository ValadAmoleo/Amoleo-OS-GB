"""The help line's words, packed for screen.asm.

Where a line does what the GBA menu's does, its words are read from hub/shared/slot_help.h, so
the two can't drift apart. The rest are lines the GBA menu lacks, or that work differently."""
import re
from collections import Counter
from pathlib import Path

GBA = dict(re.findall(r'\{"([^"]+)","([^"]+)"\}', (Path(__file__).parents[2] / 'hub/shared/slot_help.h').read_text(encoding='utf-8')))

# Start's menu, by the numbers its rows have in menu.asm and at `everdrive` in screen.asm, from 1
START = [
    GBA['Appearance'],
    GBA['Animation'],
    GBA['Wrap carousel'],
    GBA['UI sounds'],
    GBA['Start shelf'].split(' Press A')[0] + ' This: the one you are on.',     # A pins it there
    'Shows the time and the name in USERNAME.TXT.',                             # only the time there
    GBA['Font'],
    GBA['Show titles'],
    'Shows the shelves of Game Boy Color games.',
    'Shows your favourite games.',
    "The cartridge's own options, and its stock OS.",
    GBA['Help'],
    GBA['About'],
    'The colours of the text: a set one, or Time of day (by the clock).',       # other themes than the GBA's
    'The console at the foot of the shelf.',
    'On: more colours in the art. Off: plain art.',
    'Lets games use cheat codes.',
    "Swaps A and B in the EverDrive's menus.",
    'Hides the system folders. Our art goes with them.',
    "The EverDrive's in-game menu, with save states.",
    'For a cartridge that has trouble in a Game Boy Pocket.',
    "The EverDrive's main menu: clock, cheats, recent games and tests.",
    GBA['Exit to EverDrive menu'].replace("own menu", "own OS"),
    'An Analogue Pocket at the foot of the shelf.',
    'Uses the SNES for the shelf, until you restart.',
]
# Select's menu, which has no help on the GBA: the stock lines, then ours
SELECT = [
    'Loads the game and starts it.',
    'Loads the game but stays in the menu.',
    "Opens the game's cheats.",
    "Shows the game's mapper and sizes.",
    "Shows the game's box. The D-pad turns it.",
    "Shows the game's manual.",
    'Adds or removes a favourite.',
    "Shows the game's details.",
    'In-game menu for this game.',
]
LONGEST = 94                                # the buffer in help_wait, less the space after it


def pack():
    """(pairs, Select's text, Start's text). A byte from $80 stands for two others, listed in pairs; 0 ends a line."""
    lines = SELECT + START
    assert all(0 < len(line) <= LONGEST for line in lines)
    text = [[*line.encode('ascii'), 0] for line in lines]
    pairs = []
    while len(pairs) < 128:
        seen = Counter()
        for line in text:
            last = None
            for pair in zip(line, line[1:]):
                last = None if pair == last or 0 in pair else pair      # "aaa" holds one "aa"
                if last:
                    seen[pair] += 1
        pair, times = max(seen.items(), key=lambda item: (item[1], item[0]))
        if times < 3:                       # an entry costs two bytes
            break
        for line in text:
            at = 0
            while at < len(line) - 1:
                if (line[at], line[at + 1]) == pair:
                    line[at:at + 2] = [128 + len(pairs)]
                at += 1
        pairs.append(pair)
    words = [bytes(b for line in some for b in line) for some in (text[:len(SELECT)], text[len(SELECT):])]
    return bytes(b for pair in pairs for b in pair), *words


def spread(text, room):
    """[(address, bytes)] filling room, [(address, size)]. A 1 and an address lead to the next."""
    out = []
    for n, (at, size) in enumerate(room):
        if len(text) <= size:
            return out + [(at, text)]
        assert size > 3 and n + 1 < len(room), f'{len(text) - size} bytes of help text do not fit'
        out.append((at, text[:size - 3] + b'\1' + room[n + 1][0].to_bytes(2, 'little')))
        text = text[size - 3:]
