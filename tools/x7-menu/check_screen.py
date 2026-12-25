"""Run the patched menu through every feature on a made-up card, on both consoles, and on a simulated SGB.

usage: check_screen.py [scenario ...]      (run beside out/GBCOS.BIN; Pillow is needed)
The menu's own code and the OS's run in emulate.py's Console, which also notices writes to
video memory that a real console would lose. Each scenario is a process of its own.
It cannot say how a real card or cartridge behaves."""
import io
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[2] / 'hub/tools'), str(Path(__file__).parent / 'snes')]
from emulate import A, B, DISK_WRITE, DOWN, LEFT, MOUNT, RIGHT, SELECT, START, UP, Card, Console    # noqa: E402,F401
import patch_screen
from patch_screen import OS_ENTRIES, SHELF_GAMES, build, companion, filled, restoring, spin                              # noqa: E402
import about_pictures                                                                           # noqa: E402
import sgb_art                                                                                  # noqa: E402
import sgb_screen                                                                               # noqa: E402
import link_sim                                                                                 # noqa: E402
import snes_file                                                                                # noqa: E402
import sgb_sim                                                                                  # noqa: E402
import make_about                                                                               # noqa: E402
import help_text                                                                                # noqa: E402
import gbc_art                                                                                  # noqa: E402
import make_x7_box                                                                              # noqa: E402
import make_x7_manual                                                                           # noqa: E402
import x7_icons                                                                                 # noqa: E402
import x7_sgb                                                                                   # noqa: E402

SETTINGS = 0xc135
FLASH = 0xc136


def art(n, tags=((), None, ())):
    from PIL import Image
    n += 1
    im = Image.new('RGB', (80, 88), ((n * 67) % 200 + 40, (n * 113) % 200 + 40, (n * 31) % 200 + 40))
    im.paste((250, 250, 240), (12, 30, 68, 78))
    im.paste((20, 20, 60), (20, 40, 60, 60))
    return x7_icons.add(gbc_art.encode(im)[0], *tags)


class Shown(Console):
    """keys may hold functions: each is called with the machine while it waits there."""
    def run(self, pc, stop=0xfff0, limit=90_000_000):
        me = self

        class Seen(list):
            def append(self, item):
                me.waiting()
                list.append(self, item)
        self.screens = Seen(self.screens)
        return super().run(pc, stop, limit)

    def resting(self):                          # a look at the pad while art loads is not one a scenario has scripted
        return self.mem[0xbd08] == 7 and SYM['rest_one'] <= self.at < SYM['rest_left']

    def read(self, a):
        return 0xff if a == 0xff00 and self.resting() else super().read(a)

    def write(self, a, v):
        if a == 0xff00 and self.resting():
            self.sel = v
        else:
            super().write(a, v)

    def frame(self):                            # what the wait does in every frame
        kept = dict(self.r), self.z, self.n, self.hc, self.cy, self.sp
        self.push(0xfff2)
        pc = self.word(0x1fd9)      # `frame`, or the stock wait once the stock OS is back
        while pc != 0xfff2:
            pc = self.step(pc)
        self.r = dict(kept[0])
        self.z, self.n, self.hc, self.cy, self.sp = kept[1:]

    def waiting(self):
        for _ in range(2):
            self.frame()
        while self.keys and callable(self.keys[0]):
            self.keys.pop(0)(self)


class ShownSgb(sgb_sim.Sgb, Shown):
    pass


def rom():
    global STOCK, ROM, SYM, MENU, SPIN
    STOCK = Path('out/GBCOS.BIN').read_bytes()
    ROM, SYM = build(STOCK)
    MENU = filled(*companion(STOCK, ROM, SYM), STOCK)
    SPIN = spin(ROM, SYM)


def tree(shelves, versions=None, tags=None, extra=None, registry=True, sgb=False):
    """shelves: {system: {shelf: [game]}}. A game called "No ..." has no art. sgb: with an SGB's colours too."""
    x7, n = {}, 0
    out = {'GBCSYS': {'GBCOS.BIN': b'x' * 1024, 'AMOLEOOS.BIN': MENU}, 'Games': {}, 'SYSTEM': {'SLOT': {'CARTS': {'X7': x7}}}}
    if registry:
        out['GBCSYS']['REGISTRY.BIN'] = bytes(512)
    for system, all_of in shelves.items():
        out['Games'][system] = {}
        for shelf, games in all_of.items():
            out['Games'][system][shelf] = {}
            for game in games:
                folder = {x7_icons.plain_name(game) + '.gb': bytes(1024)}
                for version in (versions or {}).get(game, ()):
                    folder[version] = {game + '.gb': bytes(1024)}
                out['Games'][system][shelf][game] = folder
                if not game.startswith('No '):
                    file = gbc_art.file_name(game)
                    x7.setdefault(file[0], {})[file] = art(n, (tags or {}).get(game, ((), None, ())))
                    n += 1
    if sgb:
        out['SYSTEM']['SLOT']['CARTS']['SGB'] = {d: {name: x7_sgb.encode(data)[0] for name, data in files.items()} for d, files in x7.items()}
    out.update(extra or {})
    return out


def go(card, keys, colour, pad=(), late=0, sgb=False):
    c = (ShownSgb if sgb else Shown)(ROM, card if isinstance(card, Card) else Card(card), keys, colour)
    c.mem[0xc2b3] = 2 if sgb else 3 if colour else 1        # as the OS finds out at power on
    assert c.run(MOUNT) and not c.r['e'], 'the card did not mount'
    c.sp = 0xdfff
    c.pad = list(pad)
    c.run(0xa000)
    assert not c.keys, f'{len(c.keys)} buttons were never asked for'
    assert sum(c.dropped.values()) <= late, f'lost writes at {[(hex(a), part) for a, part in c.dropped]}, {sum(c.dropped.values())} in all'
    assert 0xdfff - c.low < 1300, f'stack {0xdfff - c.low}'
    return c


def see(want, *absent):
    """A check of what the screen says, to put among the buttons."""
    def check(c):
        text = [line for line in c.text() if line]
        for word in [want] if isinstance(want, str) else want:
            assert any(word in line for line in text), f'{word!r} is not in {text}'
        for word in absent:
            assert not any(word in line for line in text), f'{word!r} is in {text}'
    return check


def colours(box, least):
    def check(c):
        found = len(set(c.picture().crop(box).getdata()))
        assert found >= least, f'{found} colours in {box}, not {least}'
    return check


ROWS = 'Appearance', 'Animation', 'Wrap', 'UI sounds', 'Start shelf', 'Show footer', 'Font', 'Show titles', 'Color games', 'Favourites', 'EverDrive', 'Help', 'About'


def menu(row, colour):
    """Start, down to a row of the menu, and A."""
    rows = [name for name in ROWS if name != 'Color games' or not colour]
    return [START] + [DOWN] * rows.index(row) + [A]


def fits(c):
    """The menu's title and rows are where they always are, whatever they are set to."""
    raw = c.mem[0xc145:0xc145 + 360]
    lines = [bytes(b & 127 for b in raw[y * 20:y * 20 + 20]).decode() for y in range(18)]
    assert lines[1].strip() and not any(lines[y].strip() for y in (0, 2, 4, 6, 8, 10, 12, 14, 15, 16)), lines
    assert all(line[0] == line[19] == ' ' for line in lines[:17]), lines
    bars = [y for y in range(18) if all(b & 128 for b in raw[y * 20:y * 20 + 20])]
    assert len(bars) == 1 and bars[0] in (3, 5, 7, 9, 11, 13) and sum(b >> 7 for b in raw) == 20, bars


SHELF = {'GB': {'Backups': ['Tetris', 'Wario Land', 'Zelda'], 'Extras': ['Homebrew One', 'Homebrew Two']},
         'GBC': {'Backups': ['Shantae', 'No Art Here']}}
CART = (45, 18, 115, 100)


def no_letters(c):
    """Nothing of a name that was in the picture's place shows beside the picture."""
    _same(bytes(c.mem[0xc145 + 8 * 20 + 4:][:1] + c.mem[0xc145 + 8 * 20 + 15:][:1]), b'  ')


def shelf(colour):
    go(tree(SHELF), [see('Tetris'), colours(CART, 3), RIGHT, see('Wario Land'), RIGHT, see('Zelda'), RIGHT, see('Tetris'),
                     LEFT, see('Zelda'), DOWN, see(['Extras', 'Homebrew One']),
                     *([] if colour else menu('Color games', colour) + [see('Color games     On'), B]), DOWN, see(['GBC', 'No Art Here']),
                     RIGHT, see('Shantae'), colours(CART, 3),
                     no_letters, B, see('Shantae')], colour)        # B has nowhere to go back to


def color_games(colour, sgb=False):
    """An original Game Boy leaves GBC out, wherever the menu is asked to go there, until told not to."""
    data = tree(SHELF, registry=True)
    data['GBCSYS'].update({'favourites.bin': bytes(512), 'recentlist.bin': bytes(1024)})    # there already, so that no id moves
    card, found = Card(data), []

    def here(c):                                # the ids of the folders down to this game
        at = 0xc6f3 + c.mem[0xbc84] * 4
        found.append(bytes(c.mem[0xbca0:0xbcac]) + bytes(c.mem[at:at + 4]))
    go(card, [RIGHT, see('Wario Land'), SELECT, *[DOWN] * 4, A, UP, see('GBC'), RIGHT, see('Shantae'), here,
              SELECT, *[DOWN] * 4, A, LEFT, SELECT, *[DOWN] * 4, A, DOWN, RIGHT, RIGHT, see('Zelda'), SELECT, *[DOWN] * 4, A,
              *menu('Favourites', True), see(['Wario Land', 'Shantae', 'No Art Here', 'Zelda'])], True)
    gone = [] if colour else ['Shantae', 'No Art Here']
    kept = ['Wario Land', 'Zelda'] + (['Shantae', 'No Art Here'] if colour else [])
    go(card, [*menu('Favourites', colour), see(kept, *gone), DOWN, *([DOWN] * 2 if colour else []), A, see('Zelda', 'GBC')], colour, sgb=sgb)
    if colour:
        return
    go(card, [see(['GB', 'Tetris'], 'GBC'), UP, see(['Extras', 'Homebrew One']), DOWN, see(['Backups', 'Tetris'], 'GBC'),
              DOWN, DOWN, see(['Backups', 'Tetris'], 'GBC'), START, *[DOWN] * 8, see('Color games    Off'), *[UP] * 8, A, see('Theme', 'Line colours', 'Case'), see('Console        SGB' if sgb else 'Pocket         Off')], False, sgb=sgb)
    # shown, and hidden again while on one of its shelves
    go(card, [*menu('Color games', False), see('Color games     On'), DOWN, see('Color games     On'), A, see(['Wario Land', 'Shantae', 'Zelda']),
              B, B, see('Tetris'), DOWN, DOWN, see(['GBC', 'No Art Here']), RIGHT, see('Shantae')], False, sgb=sgb)
    go(card, [see('Tetris'), UP, see(['GBC', 'No Art Here']), *menu('Color games', False), see('Color games    Off'), B, see('No Art Here'),
              DOWN, see(['Backups', 'Tetris'], 'GBC')], False, sgb=sgb)
    # the last game played, or the pinned shelf, is a Color one
    recent = Card({**data, 'GBCSYS': {**data['GBCSYS'], 'recentlist.bin': (bytes(0xc8) + b'\x5a\xa5' + found[0]).ljust(1024, b'\0')}})
    go(recent, [see(['GBC', 'Shantae'])], True)
    go(recent, [see(['GB', 'Tetris'], 'GBC'), RIGHT, see('Wario Land')], False, sgb=sgb)
    pin = Card(data)
    go(pin, [UP, see('GBC'), *menu('Start shelf', True), A, see('Start shelf   This'), B], True)
    go(pin, [see(['GBC', 'No Art Here'])], True)
    go(pin, [see(['GB', 'Tetris'], 'GBC')], False, sgb=sgb)
    # and with nothing else on the card it stays
    go(tree({'GBC': SHELF['GBC']}), [see(['GBC', 'No Art Here']), RIGHT, see('Shantae')], False, sgb=sgb)


def lines_switch(colour):
    """Select and Start together change the line colours, and nothing on an original Game Boy, which has none."""
    c = go(tree(SHELF), [SELECT, RIGHT, see('Wario Land')], colour, [4, 4, 4, 12, 12, 12, 0, 0, 0])
    _same(c.mem[0xc138], int(colour))


def favourites(colour):
    card = Card(tree(SHELF))
    go(card, [RIGHT, SELECT, see('Favourite', 'Unfavourite'), *[DOWN] * 4, A, see('Wario Land'),
              *menu('Favourites', colour), see(['Favourites', 'Wario Land']), A, see('Wario Land')], colour)
    go(card, [see('Tetris'), *menu('Favourites', colour), see('Wario Land'), A, see('Wario Land'), SELECT, see('Unfavourite'), *[DOWN] * 4, A,
              *menu('Favourites', colour), see('None yet'), B, see('Favourites', 'None yet'), fits, B, see('Wario Land')], colour)
    go(card, [*menu('Favourites', colour), see('None yet')], colour)


def many_favourites(colour):
    games = [f'Game {chr(65 + i)}' for i in range(14)]
    shelf_of = tree({'GB': {'Backups': games}})
    shelf_of['GBCSYS']['favourites.bin'] = bytes(512)       # there already, so that no id moves
    c = go(shelf_of, [], colour)                # an entry is the ids of the folders down to a game
    ids = 0xc6f3
    path = bytes(c.mem[0xbca0:0xbcac])
    shelf_of['GBCSYS']['favourites.bin'] = b''.join(path + bytes(c.mem[ids + i * 4:ids + i * 4 + 4]) for i in range(13))
    shelf_of['GBCSYS']['favourites.bin'] += (path + b'\x99\x99\x01\0').ljust(512 - 13 * 16, b'\0')     # one that is gone
    go(shelf_of, [LEFT, SELECT, *[DOWN] * 4, A, *menu('Favourites', colour), see(['Game A', 'Game L', 'More...'], 'Game M'), *[DOWN] * 12, A,
       see(['Game M', 'Game N'], 'Game A', 'Original'), DOWN, DOWN, A, see('Game N')], colour)


def tags(colour):
    games = ['Adventure Island [3DS eShop]', 'Pinball']
    marks = {games[0]: ((2, 3), '3DS', ()), games[1]: ((2,), None, ('clock', 'rumble'))}

    def icons(n):
        def check(c):
            _same(c.mem[0xff91], n)
            colours((40, 96, 120, 104), 2)(c)
            if colour:                          # in their own palette, not the letters'
                _same(sum(cell in (0x0a, 0x0b) for cell in c.vram[1][0x1980:0x1994]), n)
        return check
    # what an original Game Boy has no use for is left out of its strip
    mixed = tree({'GB': {'Backups': ['Both', 'Only Color']}}, None, {'Both': ((2,), None, ('link', 'colour')), 'Only Color': ((), None, ('colour',))})
    alone = tree({'GB': {'Backups': ['Both']}}, None, {'Both': ((2,), None, ('link',))})
    strips = []
    go(mixed, [lambda c: strips.append(c.picture().crop((0, 96, 160, 104))), icons(5 if colour else 3), RIGHT, see('Only Color'),
               lambda c: _same(c.mem[0xff91], 2 if colour else 0)], colour)
    go(alone, [lambda c: strips.append(c.picture().crop((0, 96, 160, 104))), icons(3)], colour)
    _same(strips[0].tobytes() == strips[1].tobytes(), not colour)
    go(tree({'GB': {'Backups': games}}, {games[1]: ['[Japan]', 'Rev A [USA]']}, marks),
       [see('Adventure Island', '3DS'), icons(3), SELECT, *[DOWN] * 4, A, *menu('Favourites', colour), see('Adventure Island', '['), B, B,
        RIGHT, see('Pinball'), icons(5), A, see(['Pinball', 'Original'], 'Pinball.gb'), RIGHT, see('Rev A', 'USA'), RIGHT, see('Original', 'Japan'),
        B, see('Pinball')], colour)
    # sixteen tiles end with the screen
    full = tree({'GB': {'Backups': ['Full']}}, None, {'Full': ((2, 3), 'EVER', ('link', 'clock', 'rumble', 'motion', 'colour'))})
    for folder in full['SYSTEM']['SLOT']['CARTS']['X7'].values():
        for name in folder:
            folder[name] = folder[name][:x7_icons.COUNT] + bytes([16, 17]) + folder[name][x7_icons.COUNT + 2:]
    go(full, [see('Full'), lambda c: _same(c.vram[1][0x1980:0x1994], bytes(4) + bytes(c.vram[1][0x1984:0x1994])) if colour else None,
              lambda c: _same(0 in c.vram[1][0x1984:0x1994], False) if colour else None], colour)


def stores(colour):
    """A store's icon has its own colours, from the palette the neighbours are grey in just above it."""
    games = {'Alpha [3DS eShop]': ((2,), '3DS', ('link',)), 'Beta [Steam]': ((), 'STEAM', ()), 'Gamma': ((2,), None, ('clock',))}
    greys = bytes.fromhex('0000a5144a29ef3d')

    def shown(store, first, wide, top=8):      # with nothing in greys, they may be in from the start
        def check(c):
            if not colour:
                return
            words = [r | g << 5 | b << 10 for r, g, b in map(gbc_art._five, ((0, 0, 0), *x7_icons.COLOURED[store][0]))] if store else []
            own = b''.join(w.to_bytes(2, 'little') for w in words) or greys
            _same([c.last[y][5][24:32] for y in range(top, 104)], [greys] * (96 - top) + [own] * 8)
            cells = c.vram[1][0x1985:0x1994]                # from the cartridge's left edge
            _same([n for n, cell in enumerate(cells) if cell == 0x0b], list(range(first, first + wide)))
        return check
    look = [see('Alpha'), shown('3DS', 2, 1), RIGHT, see('Beta'), shown('STEAM', 0, 2), RIGHT, see('Gamma'), shown(None, 0, 0), LEFT, see('Beta'), shown('STEAM', 0, 2)]
    go(tree({'GB': {'Backups': list(games)}}, None, games), look, colour)
    go(tree({'GB': {'Backups': list(games)}}, None, games), [*menu('Appearance', colour), A, see('Theme' + 'Light'.rjust(13)), B, B, *look], colour)
    go(tree({'GB': {'Backups': list(games)[:1]}}, None, games), [shown('3DS', 2, 1, 96)], colour)
    # and with the line colours off
    go(tree({'GB': {'Backups': list(games)}}, None, games), [SELECT, RIGHT, see('Beta'), shown('STEAM', 0, 2)], colour, [4, 4, 4, 12, 12, 12, 0, 0, 0])


def _same(got, want):
    assert got == want, f'{got}, not {want}'


def walk(colour):
    """A shelf looks the same however it was reached, with its tiles in other places each time."""
    games = ['Alpha', 'Beta One', 'Gamma', 'Delta Two', 'Omega', 'Sigma Six']
    seen = {}

    def look(c):
        name, now = c.text()[14].strip(), c.picture()
        first = seen.setdefault(name, now)
        assert name, c.text()
        assert first.tobytes() == now.tobytes(), f'{name} looks different, in {ImageChops.difference(first, now).getbbox()}'
    from PIL import ImageChops
    keys = [look]
    for key in [RIGHT] * 9 + [LEFT] * 8 + [RIGHT, RIGHT, LEFT, RIGHT, LEFT, LEFT, LEFT]:
        keys += [key, look]
    go(tree({'GB': {'Backups': games}}), keys, colour)
    _same(len(seen), len(games))


def split(colour):
    """Versions come out from behind the game, and go back; the console stays below."""
    still = []

    def console(c):
        im = c.picture().crop((0, 120, 160, 144)).tobytes()
        still.append(im)
        assert im == still[0] and len(set(c.picture().crop((0, 120, 160, 136)).getdata())) >= 3, 'the console changed'
    go(tree(SHELF, {'Wario Land': ['Japan', 'Rev A']}),
       [RIGHT, see('Wario Land'), console, A, see(['Wario Land', 'Original']), console, RIGHT, see('Japan'), LEFT, see('Original'),
        B, see(['Backups', 'Wario Land']), console, A, RIGHT, RIGHT, see('Rev A'), B, see('Backups'), console,
        LEFT, see('Tetris'), RIGHT, see('Wario Land'), console], colour)


def color_versions(colour, sgb=False):
    """An original Game Boy leaves out the versions that only a Color plays, by the ROM's own header."""
    rom = lambda flag: bytes(0x143) + bytes([flag]) + bytes(1024 - 0x144)
    data = tree(SHELF)
    shelf_of = data['Games']['GB']['Backups']
    shelf_of['Wario Land'].update({
        'A Color': {'[USA].txt': b'x', 'Wario Land [3DS eShop] [A Color].gb': rom(0xc0), 'Wario Land.sav': bytes(512)},
        'B Both': {'Wario Land [3DS eShop] [B Both].gb': rom(0x80)},
        'C Plain': {'Wario Land.gb': rom(0)},
        'D Notes': {'Read me.txt': b'x'},           # no ROM to ask: it stays
        'E Color': {'Wario Land.gbc': rom(0xc0)}})
    shelf_of['Zelda']['Redux'] = {'Zelda.gb': rom(0xc0)}
    all_of = ['Original', 'A Color', 'B Both', 'C Plain', 'D Notes', 'E Color']
    left = all_of if colour else ['Original', 'B Both', 'C Plain', 'D Notes']

    def along(names):
        return [step for name in names for step in (see(name), RIGHT)] + [see('Original')]
    go(tree_card := Card(data), [RIGHT, see('Wario Land'), A, *along(left), B, see(['Backups', 'Wario Land'])], colour, sgb=sgb)
    if colour:
        return
    # "Color games" brings them back, and leaves them out again while on the last of them
    go(tree_card, [*menu('Color games', False), see('Color games     On'), B, RIGHT, see('Wario Land'), A, *along(all_of), LEFT, see('E Color'),
                   *menu('Color games', False), see('Color games    Off'), B, B, see(['Backups', 'Wario Land']), A, *along(left)], False, sgb=sgb)
    # a game left with nothing to choose from starts at once
    with_one = go(tree(SHELF), [RIGHT, RIGHT, see('Zelda'), A], False, sgb=sgb)
    only_color = go(Card(data), [RIGHT, RIGHT, see('Zelda'), A], False, sgb=sgb)
    _same(only_color.text(), with_one.text())


def dot(colour):
    """The mark for line colours off, on Color only."""
    mark = lambda want: lambda c: _same(sum(p[0] > 200 and p[1] < 60 and p[2] > 200 for p in c.picture().crop((150, 0, 160, 8)).getdata()), want)
    lines = [*menu('Appearance', colour), DOWN, DOWN, A, see('Line colours'), B, B]
    if colour:
        go(tree(SHELF), [mark(0), *lines, mark(16), RIGHT, mark(16), *lines, mark(0)], colour)


def scrolling(colour):
    """A title too wide for the screen moves along to its end."""
    name = 'The Legend Of A Very Long Name'
    ends = []

    def wait(c):
        for _ in range(60 + 2 * 8 * (len(name) - 20) + 20):
            Shown.frame(c)
        ends.append(bytes(c.vram[0][0x19c0:0x19d4]).decode('latin1'))
    go(tree({'GB': {'Backups': [name, 'Zelda']}}), [see('The Legend Of A Very'), wait, RIGHT, see('Zelda')], colour)
    assert ends[0].endswith('Long Name'), ends


def settings(colour):
    card = Card(tree(SHELF, extra={'USERNAME.TXT': b'Player\r\n'}))
    row = lambda name: menu(name, colour)
    c = go(card, [see(['Tetris', 'Player', '18:42']), *row('Font'), see('Thin'), fits, LEFT, see('Chunky'), fits, RIGHT, B, *row('Show titles'), B, see('Player', 'Tetris'),
                  *row('Show footer'), B, see('Backups', 'Player', '18:42'), *row('Animation'), see('Animation      Off'), B, *row('Wrap'), B, LEFT,
                  *row('Start shelf'), see('Start shelf  First'), fits, B], colour)
    before = bytes(c.mem[SETTINGS:SETTINGS + 16])
    assert before[0] == 0xa7 and before[1] & 0x3f, before.hex()
    c = go(card, [see('Backups', 'Player', 'Tetris')], colour)
    _same(bytes(c.mem[SETTINGS:SETTINGS + 16]), before)


def menu_rows(colour):
    """Up from the first row is the last, every row keeps to its place, and a page comes back to its row."""
    keys = [START, fits, UP, see('About'), fits, DOWN, see('Appearance')]
    for _ in range(len(ROWS) - colour):
        keys += [DOWN, fits]
    keys += [see('Appearance'), A, fits, see(['Appearance', 'Theme'], 'Settings'), B, see('Settings')]
    go(tree(SHELF), keys + [LEFT, see('Settings'), B, see('Tetris')], colour)


def pinned(colour):
    card = Card(tree(SHELF))
    go(card, [DOWN, see('Extras'), *menu('Start shelf', colour), A, see('Start shelf   This'), B], colour)
    go(card, [see(['Extras', 'Homebrew One'])], colour)


def themes(colour):
    names = ('Light', 'Amber', 'Blue', 'Pink', 'Original', 'Time of day', 'Dark') if colour else ('Light', 'Dark', 'Time of day', 'Standard')
    keys = menu('Appearance', colour)
    for name in names:
        keys += [A, see('Theme' + name.rjust(13)), fits]
    for name in names[-2::-1]:
        keys += [LEFT, see('Theme' + name.rjust(13))]
    if colour:
        for name in ('Berry', 'Kiwi', 'Dandelion', 'Teal', 'Pocket Black', 'Pocket White', 'Grape'):
            keys += [DOWN, RIGHT, see('Case' + name.rjust(14)), fits, UP]
    else:
        keys += [DOWN, LEFT, see('Pocket          On'), LEFT, see('Pocket         Off')]
    go(tree(SHELF), keys + [B, B, see('Tetris')], colour)


def says(words, film=False):
    """The help line: these words. film: watch it scroll to the last letter while the menu above stays put."""
    from PIL import ImageChops

    def check(c):
        row = lambda: bytes(c.mem[0xc299:0xc2ad]).decode('latin1')
        if len(words) <= 20:
            _same(row().strip(), words)
            return
        _same(row(), words[:20])
        at = c.mem[0xffc0] | c.mem[0xffc1] << 8
        _same(bytes(c.mem[at:at + c.mem[0xfff2]]).decode('latin1'), words)
        if not film:
            return
        still, end = c.picture().crop((0, 0, 160, 136)), 8 * (len(words) - 20)
        far = waited = 0
        for _ in range(60 + 2 * end + 10):
            Shown.frame(c)
            at = c.mem[0xfff3] * 8 + c.mem[0xffcc]
            assert far <= at <= far + 1, f'from {far} to {at}'
            waited += at == 0
            if at != far and at in (3, end // 16 * 8 + 5, end - 1):
                assert not ImageChops.difference(c.picture().crop((0, 0, 160, 136)), still).getbbox(), 'the menu moved'
            far = at
            if c.mem[0xfff6]:
                break
        _same(far, end)
        assert 55 < waited < 65, f'{waited} frames before it moved'
        Shown.frame(c)
        Shown.frame(c)
        _same(row(), words[-20:])
        shown = c.picture().crop((0, 136, 160, 144))
        c.vram[0][0x1a20:0x1a34] = words[-20:].encode()
        Shown.frame(c)
        Shown.frame(c)
        assert shown.tobytes() == c.picture().crop((0, 136, 160, 144)).tobytes(), 'the end is not in place'
        for _ in range(70):
            Shown.frame(c)
        assert row() == words[:20], 'it did not start again'
    return check


def no_help(c):
    assert not c.mem[0xffa7] and c.mem[0xffef] != 135, 'the help line is still on'


def each_line(lines):
    """Down a menu, reading each line's help; all scroll alike, so only the longest is watched."""
    return [key for words in lines for key in (says(words, words == max(lines, key=len)), DOWN)][:-1]


def start_help_1(colour):                       # in parts, which run side by side
    """Every line of Start's menu says what it does."""
    lines = help_text.START[:13] if not colour else help_text.START[:8] + help_text.START[9:13]
    go(tree(SHELF), [START, *each_line(lines), B, see('Tetris'), no_help], colour)


def start_help_2(colour):
    """And of its pages."""
    lines = help_text.START
    go(tree(SHELF), [*menu('Appearance', colour), *each_line(lines[13:16] if colour else [lines[13], lines[23]]), B, says(lines[0]), B,
                     *menu('EverDrive', colour), *each_line(lines[16:23]), B, B, see('Tetris'), no_help], colour)


def select_help(colour, first, last):
    """And every line of Select's, for a game with a box and a manual."""
    data = tree(SHELF)
    name = gbc_art.file_name('Tetris')[:8]
    data['SYSTEM']['SLOT']['BOXES'] = {'X7': {name: {f'{kind}FZ.BIN': bytes(8192) for kind in ('SCREEN', 'SHADES')}}}
    data['SYSTEM']['SLOT']['MANUALS'] = {'X7': {name: {'MANPAGES.BIN': bytes([1, 1]) + bytes(510)}}}
    go(data, [SELECT, *[DOWN] * first, *each_line((help_text.SELECT[:7] + help_text.SELECT[8:])[first:last]), B, see('Tetris'), no_help], colour)


def select_help_1(colour):
    select_help(colour, 0, 4)


def select_help_2(colour):
    select_help(colour, 4, 8)


def select_help_plain(colour):
    """Without them, Favourite is the fifth line and still has its own words."""
    go(tree(SHELF), [SELECT, *[DOWN] * 4, says(help_text.SELECT[6]), A, see('Tetris'), no_help], colour)


def in_game(colour):
    """A game's own "In-game features": kept on the card, and what the launch reads in place of the main setting."""
    def reads(value, main=1):
        def check(c):
            _same(c.mem[0xffec], value)
            _same(c.mem[0xc030], main)                  # the main setting is left as it was
        return check

    def main(value):
        return lambda c: c.write(0xc030, value)

    def kept(c):
        _same(sum(1 for i in range(64) if c.mem[0xd200 + 8 * i + 4]), 1)

    lines, pick = [SELECT, *[DOWN] * 5], [A]            # the four, "Favourite", then ours
    assert bytes(ROM[0x1a92:0x1a95]) == bytes.fromhex('f0ec00'), 'the launch does not read the choice'
    card = Card(tree(SHELF))
    go(card, [main(1), SELECT, see(['Favourite', 'In-game: Default']), reads(1), B,
              *lines, *pick, see(['In-game features', 'Default', 'Yes', 'No']), DOWN, DOWN, A, see('Tetris'), reads(0), kept,
              SELECT, see('In-game: No'), reads(0), B, RIGHT, see('Wario Land'), SELECT, see('In-game: Default'), reads(1), B,
              LEFT, SELECT, see('In-game: No'), B], colour)
    go(card, [main(0), SELECT, see('In-game: No'), reads(0, 0), *[DOWN] * 5, A, UP, A, see('Tetris'), reads(1, 0),        # to "Yes"
              SELECT, see('In-game: Yes'), reads(1, 0), *[DOWN] * 5, A, UP, A, see('Tetris'), reads(0, 0),                # and back
              SELECT, see('In-game: Default'), reads(0, 0), B], colour)

    # A on a game, which shows no menu: the launch still reads the game's own choice
    go(card, [main(1), SELECT, *[DOWN] * 5, A, DOWN, DOWN, A, see('Tetris')], colour)     # Tetris: "No"
    for first, value in (((A,), 0), ((RIGHT, see('Wario Land'), A), 1)):
        _same(launch_reads(card, [main(1), *first], colour), value)


def launch_reads(card, keys, colour):
    """What the launch reads for the in-game menu, when the keys start a game."""
    read = []

    class Starting(Shown):
        def step(self, pc):
            if pc == 0x09cc and any('Loading' in line for line in self.text()):
                return 0x1a89                       # as in `game_started`
            if pc == 0x1a94:                        # past `ldh a,[$ffec]` and its `nop`
                read.append(self.r['a'])
                raise Loaded
            return super().step(pc)
    was, globals()['Shown'] = Shown, Starting
    try:
        go(card, keys, colour)
    except Loaded:
        pass
    finally:
        globals()['Shown'] = was
    assert read, 'no game was started'
    return read[0]


def help_comes_and_goes(colour):
    """The pages opened from the menu have no help line, and it is back after them."""
    lines = help_text.START
    go(tree(SHELF), [RIGHT, SELECT, *[DOWN] * 4, A, *menu('Favourites', colour), no_help, see(['Favourites', 'Wario Land']), B, says(lines[9]), B, see('Wario Land'), no_help,
                     *menu('Help', colour), no_help, see('On the shelf'), B, says(lines[11]), B, see('Wario Land'), no_help], colour)


def consoles(colour):
    """Each console at the foot of the shelf, and that it is still there after a power cycle and among versions."""
    names = ['Berry', 'Kiwi', 'Dandelion', 'Teal', 'Pocket Black', 'Pocket White', 'Grape'] if colour else ['On', 'Off']
    word = 'Case' if colour else 'Pocket'
    line = [*menu('Appearance', colour), DOWN, A]
    seen, card = [], Card(tree(SHELF, {'Wario Land': ['Japan']}))
    foot = lambda c: c.picture().crop((0, 120, 160, 144))

    def look(c):
        seen.append(foot(c))

    def pocket(c):                              # the same all the way round: L and R, the ribs and the plain edges
        im = foot(c).convert('L').crop((0, 0, 160, 16))         # not the clock
        assert im.tobytes() == im.transpose(0).tobytes(), 'the two sides differ'
        assert len(set(im.crop((8, 9, 152, 10)).getdata())) == 1 and im.getpixel((8, 9)) != im.getpixel((8, 10)), 'no ribs'
    keys = [look]
    for name in names:
        keys += [*line, see(word + name.rjust(18 - len(word))), fits, B, B, look, *([pocket] if name in ('Pocket Black', 'Pocket White', 'On') else [])]
    go(card, keys, colour)
    assert seen[0].tobytes() == seen[-1].tobytes(), 'the first console came back different'
    _same(len({im.tobytes() for im in seen}), len(names))

    def same(c):
        assert foot(c).tobytes() == seen[5 if colour else 1].tobytes(), 'the console changed'
    go(card, [key for _ in range(5 if colour else 1) for key in (*line, B, B)], colour)
    go(card, [same, RIGHT, see('Wario Land'), same, A, see('Original'), same, B, same, DOWN, same], colour)


def border(model):
    """The console is in a Super Game Boy's border, and nothing else is."""
    def check(c):
        from PIL import Image, ImageChops
        want = Image.open(sgb_art.HERE / 'consoles' / f'{sgb_art.MODELS[model]}.png').convert('RGB').point(lambda v: (v * 31 // 255) * 255 // 31)
        tv = c.tv()
        assert c.held is None, 'the picture is still held'
        off = ImageChops.difference(tv.crop((0, 184, 256, 224)), want).getbbox()
        assert not off, f'the console differs in {off}'
        tv.paste((0, 0, 0), (48, 40, 208, 184))
        assert not tv.crop((0, 0, 256, 184)).getbbox(), 'something else is in the border'
        _same(set(c.places), {0})
    return check


def super_game_boy(colour):
    """The console in the border is SGB or SGB2 as set, and changing it leaves the shelf as it was."""
    seen = {}

    def look(c):
        first = seen.setdefault(c.text()[14].strip(), c.picture())
        assert first.tobytes() == c.picture().tobytes(), 'the shelf changed'
        arranged(c)
    line = [*menu('Appearance', False), see('Console', 'Pocket', 'Case', 'Line colours'), DOWN]
    card = Card(tree(SHELF, {'Wario Land': ['Japan']}, extra={'USERNAME.TXT': b'Player\r\n'}))
    c = go(card, [see(['Tetris', 'Player', '18:42']), border(0), look, RIGHT, look, LEFT, look, *line, see('Console        SGB'), fits, A, see('Console       SGB2'), fits, border(1),
                  LEFT, see('Console        SGB'), border(0), RIGHT, border(1), B, see('Settings'), B, look, border(1), RIGHT, look, A, see('Original'), B, look, LEFT, look], False, sgb=True)
    _same((c.wrong, c.mem[SETTINGS]), ([], 0xa5))


def super_game_boy_paper(colour):
    """The border round the screen and the console is the theme's paper, as it is changed and at power on."""
    white, black = (255, 255, 255), (0, 0, 0)

    def paper(want):
        def look(c):
            tv = c.tv()
            _same([tv.getpixel(at) for at in ((0, 0), (255, 0), (20, 100), (235, 100), (48, 50), (207, 50), (0, 223), (255, 223), (38, 200), (217, 200))], [want] * 10)
        return look
    steps = []
    for name, want in (('Light', white), ('Dark', black), ('Time of day', white), ('Standard', black)):
        steps += [RIGHT, see(name), paper(want)]
        card = Card(tree(SHELF, extra={'USERNAME.TXT': b'Player\r\n'}))
        c = go(card, [paper(black), *menu('Appearance', False), *steps, DOWN, A, see('SGB2'), paper(want), B, B, see('Tetris'), paper(want), RIGHT, paper(want)], False, sgb=True)
        _same(c.wrong, [])
        c = go(card, [paper(want), RIGHT, paper(want)], False, sgb=True)       # switched off and on
        _same(c.wrong, [])


def bands(c):
    """The lines of the screen with anything on them, as (first, last) of each run."""
    im = c.picture()
    drawn = [len(im.crop((0, y, 160, y + 1)).getcolors()) > 1 for y in range(144)] + [False]
    starts = [y for y in range(144) if drawn[y] and not (y and drawn[y - 1])]
    return [(y, drawn.index(False, y) - 1) for y in starts]


def arranged(c):
    """An SGB's shelf: the name and time, the shelf's name, the cartridge and the title, and nothing else but its icons."""
    rows = [band for band in bands(c) if not 28 <= band[0] <= band[1] < 36]
    where = [(0, 7), (16, 23), (40, 127), (133, 140)]
    assert len(rows) == 4 and all(low <= a <= b <= high for (a, b), (low, high) in zip(rows, where)), rows
    _same(rows[2], (40, 127))


def super_game_boy_shelf(colour):
    """The roomier shelf: icons above the cartridge, a long title to its end, and none of it on the other screens."""
    name = 'The Legend Of A Very Long Name'
    ends = []

    def icons(c):
        arranged(c)
        assert any(28 <= a <= b < 36 for a, b in bands(c)), 'no icons'

    def wait(c):
        for _ in range(60 + 2 * 8 * (len(name) - 20) + 20):
            c.frame()
        ends.append(bytes(c.vram[0][0x1a20:0x1a34]).decode('latin1'))
        arranged(c)
    data = tree({'GB': {'Backups': [name, 'No Art', 'Zelda']}}, None, {'Zelda': ((2,), '3DS', ('link',))}, extra={'USERNAME.TXT': b'Player\r\n'})
    c = go(data, [see('No Art'), RIGHT, see('The Legend Of A Very'), wait, RIGHT, see('Zelda'), icons, *menu('Help', False)[:-1], DOWN, A, lettered_menu, B, lettered_menu, B, see('Zelda'), icons, RIGHT, see('No Art'), LEFT, icons], False, sgb=True)
    assert ends[0].endswith('Long Name'), ends
    _same(c.wrong, [])


def lettered_menu(c):
    """A menu's rows are where the text buffer has them, not in the shelf's order."""
    raw = [bytes(c.mem[0xc145 + y * 20:0xc145 + y * 20 + 20]) for y in range(18)]
    shown = [bytes(c.vram[0][0x1800 + y * 32:0x1800 + y * 32 + 20]) for y in range(18)]
    _same(shown[:17], raw[:17])                     # the last row is the help line, which moves


def super_game_boy_moves(colour):
    """The cartridge goes down behind the console in the border, and comes up from there, whole at every step and never gone."""
    from PIL import ImageChops
    data = tree(SHELF, None, {'Wario Land': ((2,), '3DS', ('link',))}, sgb=True)
    data['GBCSYS'].update({'favourites.bin': bytes(512), 'recentlist.bin': bytes(1024)})
    found, stills, frames = [], [], []

    class Loaded(Exception):
        pass

    class Watched(ShownSgb):
        def step(self, pc):
            if self.film is None and self.mem[0xff86]:
                self.film = frames
            if pc == 0x09cc and frames and any('Loading' in line for line in self.text()):
                raise Loaded
            return super().step(pc)

    def here(c):
        at = 0xc6f3 + c.mem[0xbc84] * 4
        found.append(bytes(c.mem[0xbca0:0xbcac]) + bytes(c.mem[at:at + 4]))
        stills.append(c.picture())
        c.film = frames

    def downs(films):
        """How far down the cartridge is in each frame, or None without one."""
        still, out = stills[0].crop((40, 40, 120, 128)), []
        for now in films:
            seen = len(now.crop((40, 40, 120, 144)).getcolors()) > 1        # and not only the paper
            out.append(next((d for d in range(104) if seen and not ImageChops.difference(now.crop((40, 40 + d, 120, min(144, 128 + d))), still.crop((0, 0, 80, min(88, 104 - d)))).getbbox()
                             and (not d or len(now.crop((40, 24, 120, 40 + d)).getcolors()) == 1)), None))
            assert not ImageChops.difference(now.crop((0, 0, 160, 24)), stills[0].crop((0, 0, 160, 24))).getbbox() or out[-1] is None, 'the top changed'
        return out
    whole, globals()['ShownSgb'] = ShownSgb, Watched
    try:
        go(Card(data), [RIGHT, see('Wario Land'), here, A], False, sgb=True)
    except Loaded:
        pass
    else:
        raise AssertionError('no game was started')
    finally:
        globals()['ShownSgb'] = whole
    way = downs(frames)
    way = way[:way.index(None)] if None in way else way
    assert way == sorted(way) and way[-1] >= 90 and len(set(way)) > 14, f'it went down by way of {way}'
    frames.clear()
    data['GBCSYS']['recentlist.bin'] = (bytes(0xc8) + b'\x5a\xa5' + found[0]).ljust(1024, b'\0')
    globals()['ShownSgb'] = Watched
    try:
        go(Card(data), [see('Wario Land')], False, sgb=True)
    finally:
        globals()['ShownSgb'] = whole
    way = downs(frames)
    first = next(n for n, d in enumerate(way) if d is not None and d < 100)
    way = way[first:]
    assert None not in way, f'no cartridge for a frame: {way}'
    assert way == sorted(way, reverse=True) and way[-1] == 0 and len(set(way)) > 14, f'it came up by way of {way}'


def idle(frames):
    """The wait for a button, for that many frames."""
    def wait(c):
        for _ in range(frames):
            c.frame()
    return wait


def super_game_boy_colours(colour):
    """The game picked has its colours, in the squares it is in, once the shelf is still, whenever a button came before."""
    white, dark = (0x7fff,), [0x7fff, 10 * 0x421, 5 * 0x421, 0]
    want = {}
    for shelf in SHELF.values():
        for games in shelf.values():
            for game in games:
                want[game] = None
    data = tree(SHELF, None, {'Wario Land': ((2,), '3DS', ('link',))}, sgb=True)
    files = {name: file for folder in data['SYSTEM']['SLOT']['CARTS']['SGB'].values() for name, file in folder.items()}

    class Strict(ShownSgb):
        """No colours but on a cartridge that is where they are, or all of a shell's columns."""
        def frame_done(self):
            super().frame_done()
            if set(self.places) - {0}:
                shell = all(self.places[y * 20 + x] == (1 if 5 <= x < 15 and y >= 5 else 0) for y in range(18) for x in range(20))
                if not shell:
                    here = self.picture().crop((0, 40, 160, 128)).tobytes()
                    assert here == getattr(self, 'still', here), 'it moved with its colours on'
                    self.still = here
            else:
                self.__dict__.pop('still', None)

    def coloured(c):
        game = next(line for line in c.text()[13:15] if line)
        file = files[gbc_art.file_name(game)]
        words = lambda at, n: tuple(int.from_bytes(file[at + i * 2:at + i * 2 + 2], 'little') for i in range(n))
        _same([tuple(p) for p in c.greys], [tuple(dark), white + words(33 + 9, 3), white + words(49 + 3, 3), white + words(49 + 9, 3)])
        squares = [file[65 + 6 + n // 4] >> (6 - n % 4 * 2) & 3 for n in range(220)]
        _same(c.places, [0] * 100 + squares + [0] * 40)
        assert set(squares) - {0}, 'no colours in the file'

    def plain(c):
        _same(set(c.places), {0})
    whole, globals()['ShownSgb'] = ShownSgb, Strict
    try:
        c = go(data, [see('Tetris'), idle(40), coloured, RIGHT, idle(40), coloured, START, plain, B, idle(40), coloured, SELECT, plain, B, idle(40), coloured,
                      DOWN, idle(40), see('Homebrew One'), coloured, *[k for n in range(0, 37, 3) for k in (idle(n), RIGHT)], idle(40), coloured], False, sgb=True)
        _same(c.wrong, [])
        card = Card(data)                           # the greys for a light theme, and a game with nothing in the folder
        c = go(card, [*menu('Appearance', False), RIGHT, see('Light'), idle(6), lambda c: _same(c.greys[0], [0x7fff, 21 * 0x421, 10 * 0x421, 0]), B, B, idle(40),
                      lambda c: _same((c.greys[0], len(set(c.places)) > 1), ([0x7fff, 21 * 0x421, 10 * 0x421, 0], True))], False, sgb=True)
        _same(c.wrong, [])
        name = gbc_art.file_name('Wario Land')
        del data['SYSTEM']['SLOT']['CARTS']['SGB'][name[0]][name]
        c = go(data, [idle(40), coloured, RIGHT, see('Wario Land'), idle(40), plain, RIGHT, idle(40), coloured], False, sgb=True)
        _same(c.wrong, [])
        del data['SYSTEM']['SLOT']['CARTS']['SGB']      # art from before: greys, as on an original Game Boy
        c = go(data, [idle(40), plain, arranged, RIGHT, idle(40), plain, arranged], False, sgb=True)
        _same(c.wrong, [])
    finally:
        globals()['ShownSgb'] = whole


class Loaded(Exception):
    """Far enough: a game is starting."""


def game_started(colour, sgb=False, first=(RIGHT, see('Wario Land'), A), title='', part=True, shelf=None, loading=False):
    """The console as the OS leaves it to the game. From where it has loaded it: the game here is too small for that."""
    kind = 'ShownSgb' if sgb else 'Shown'
    whole = globals()[kind]
    left = []

    class Started(whole):
        def step(self, pc):
            if pc == 0x09cc and not left and any('Loading' in line for line in self.text()):
                if loading and len([line for line in self.text() if line.strip()]) == 1:
                    return super().step(pc)     # the name comes next
                if loading:
                    left.append(self)
                    raise Loaded
                if not sgb:
                    return 0x1a89
                self.after, self.sp = self.sp, self.sp - 2          # the call at 197d, and what it goes to
                self.write(self.sp, 0x89)
                self.write(self.sp + 1, 0x1a)
                for n, letter in enumerate(title.encode().ljust(16, b'\0')):
                    self.mem[0xc03d + n] = letter
                return self.word(0x197e) if part else 0x0ebb
            if pc == 0x0ebb and sgb and hasattr(self, 'after'):
                self.sp = self.after
                return 0x1a89
            if pc == 0x047e:                        # it waits there for the cartridge to reset the console
                left.append(self)
                raise Loaded
            return super().step(pc)
    globals()[kind] = Started
    try:
        go(tree(shelf or SHELF, sgb=sgb), list(first), colour, sgb=sgb)
    except Loaded:
        pass
    finally:
        globals()[kind] = whole
    assert left, 'no game was started'
    return left[0]


def super_game_boy_starts(colour):
    """A game starts with the SGB's own border back and the colours it would have had there, with no restart. Without
    the part of the menu's file that does it, it starts as things are."""
    names = {'TETRIS': None, 'KIRBY DREAM LAND': None, 'SOLARSTRIKER': None, 'X': None, 'ZELDA': None, 'TETRIS2': 'others', 'SOMETHING ELSE': 'others'}
    for name, others in names.items():
        c = game_started(False, sgb=True, title=name)
        _same(c.wrong, [])
        _same(c.commands[-11:], [0x0f] * 8 + [0, 1, 4])
        code = bytes(c.snes[at] for at in sorted(c.snes) if at >= sgb_screen.STOCK_AT)
        _same(code, sgb_screen.STOCK_BORDER)
        four = [int(word, 16) for word in (sgb_screen.OTHERS if others else sgb_screen.TITLES[name]).split()]
        _same((c.greys, set(c.places)), ([four] * 4, {0}))
        assert c.frames - c.stamp >= 4, 'the last command is not given its time'
        _same([line for line in c.text() if line], [])
    snes = sgb_sim.Snes(c.snes)
    _same(snes.run(3), [])                          # not its turn
    _same(snes.run(4), [(0x818, 0x60), (0xc03, 1), (0xc47, 1), (0xf0c, 0), (0xf4b, 0), (0xf4c, 0), (0xc0, 0x8200), (0xc2, 2), '00fed8',
                        '018068', (0xc0, 0x8210), (0xc2, 2), '00fedc'])
    _same(snes.run(4), [])                          # and only once
    c = game_started(False, sgb=True, title='TETRIS', part=False)
    _same((c.wrong, c.snes), ([], {}))
    for colour in (True, False):                    # nothing of it anywhere else
        c = game_started(colour)
        _same(bytes(c.mem[0x1a89:0x1a92]).hex(), 'cd7a21cdcc09cdc109')
        _same(bytes(c.mem[0x197d:0x1980]).hex(), 'cdbb0e')


def super_game_boy_color_only(colour):
    """An SGB plays no Color games either: as an original Game Boy, it leaves them out. For SNES mode, see super_game_boy_snes."""
    color_games(False, sgb=True)
    color_versions(False, sgb=True)


def super_game_boy_snes(colour):
    """SNES mode: the program and its file go over whole, then the shelves, names and pictures the SNES asks for, a game's
    versions, and a game started. Not the program itself: that has only run in a SNES emulator (README)."""
    import x7_snes
    shelves = {'GB': {'Backups': ['Tetris', 'Wario Land', 'Zelda [3DS eShop]'], 'Extras': ['Homebrew One', 'Homebrew Two']},
               'GBC': {'Backups': ['Shantae', 'No Art Here']}}
    card = tree(shelves, versions={'Homebrew Two': ['Hack A', 'Hack B [Japan]']}, sgb=True)
    # what only a Color plays, GBC and this one, is not there for the SNES either
    card['Games']['GB']['Extras']['Homebrew Two']['Color Hack'] = {'Homebrew Two.gbc': bytes(0x143) + b'\xc0' + bytes(1024 - 0x144)}

    def picture(n):
        return x7_snes.balanced(b'AO' + bytes(14) + bytes([n]) * 32 + bytes(80) + bytes(n * 7 + i & 255 for i in range(4992)))
    pictures, made = {}, card['SYSTEM']['SLOT']['CARTS'].setdefault('SNES', {})
    for n, name in enumerate(('Tetris', 'Wario Land', 'Zelda [3DS eShop]', 'Homebrew One', 'Homebrew Two', 'Homebrew Two/Hack A', None), 1):
        file = gbc_art.file_name(name) if name else '00000000.ART'       # what a game without one has
        made.setdefault(file[0], {})[file] = picture(n)
        made[file[0]][file] += picture(n + 100)     # the smaller one, for versions
        pictures[name] = picture(n)[128:], picture(n + 100)[128:]
    whole, done = snes_file.file()[0], []

    def shelf(block):
        return link_sim.words(block), int.from_bytes(block[6:8], 'little'), int.from_bytes(block[8:10], 'little'), block[10]

    def games(c, *names, ask=0, small=0):
        for n, (name, file) in enumerate(names):
            block = yield from c.ask(ask + n)
            _same((link_sim.words(block), block[128:5120] == pictures[file][small]), (name, True))

    def script(c):
        for _ in range(8):
            yield
        assert c.loaded == whole[:4096], 'the program is not as it is in the file'
        for n in range(4):
            block = yield from c.ask(0x7000 + n)
            assert block[128:5120] == whole[(8 + 10 * n) * 512 + 128:(18 + 10 * n) * 512], f'part {n} of the file'
        block = yield from c.expect(link_sim.SHELF, link_sim.LET_GO)
        _same(shelf(block), ('GB - Backups', 3, 0, 0))
        assert block[5184:5250].strip(b'\0 ').startswith(b'18:42'), block[5184:5250]
        yield from games(c, ('Tetris', 'Tetris'), ('Wario Land', 'Wario Land'), ('Zelda', 'Zelda [3DS eShop]'))
        for wanted, found in ((0x7011, ('GB - Extras', 2, 0, 0)), (0x7011, ('GB - Backups', 3, 0, 0)), (0x7010, ('GB - Extras', 2, 0, 0)),
                              (0x8001, ('Homebrew Two', 3, 0, 1))):
            c.mem[SETTINGS] ^= 2                        # Console in the Appearance page
            block = yield from c.turn(wanted)
            _same((shelf(block), block[5220]), (found, c.mem[SETTINGS]))
        versions = ('Original', 'Homebrew Two'), ('Hack A', 'Homebrew Two/Hack A'), ('Hack B', None)
        yield from games(c, *versions, small=1)
        yield from games(c, *versions, ask=0x4000)
        yield from games(c, *versions, ask=0x4200)
        _same(shelf((yield from c.turn(0x7014))), ('GB - Extras', 2, 1, 0))
        # its screens of text, and the letters
        same = ('GB - Extras', 2, 1, 0)
        yield from c.ask(0x7016)
        words, lit, help_line = yield from c.screen(('Settings', 'Appearance'))
        _same((lit, help_line), ([3], help_text.START[0]))
        words, lit, help_line = yield from c.press(DOWN, 'Settings')
        _same((lit, help_line), ([5], help_text.START[1]))
        yield from c.press(A, 'Animation      Off')
        yield from c.press(A, 'Animation       On')
        yield from c.press(B)
        block = yield from c.expect(link_sim.SHELF, link_sim.LET_GO)
        _same(shelf(block), same)
        _same(block[5216:5220], (1 << 8).to_bytes(4, 'little'))
        yield from c.ask(0x7017)
        words, lit, help_line = yield from c.screen(('Game Menu', 'Select And Start', 'Favourite'))
        _same(help_line, help_text.SELECT[0])
        yield from c.press(DOWN, 'Game Menu')
        yield from c.press(B)
        _same(shelf((yield from c.expect(link_sim.SHELF, link_sim.LET_GO))), same)
        yield from c.ask(0x7018)
        yield from c.screen(('Favourites', 'Add to favourites'))
        yield from c.press(B)
        _same(shelf((yield from c.expect(link_sim.SHELF, link_sim.LET_GO))), same)
        _same((block[11], (yield from c.ask(0))[11]), (0, 0))
        yield from c.ask(0x6000)                    # the other game is up: what is chosen is for that one
        yield from c.ask(0x7017)
        yield from c.screen(('Game Menu', 'Favourite'))
        yield from c.press(UP, 'Game Menu')             # round to "In-game", the last line
        yield from c.press(UP, 'Game Menu')
        yield from c.press(A)
        block = yield from c.expect(link_sim.SHELF, link_sim.LET_GO)
        _same((shelf(block), block[11]), (('GB - Extras', 2, 0, 0), 1))
        _same(((yield from c.ask(0))[11], (yield from c.ask(1))[11]), (1, 0))
        yield from c.ask(0x6001)
        c.pads = link_sim.LET_GO
        block = yield from c.turn(0x7011)
        _same(block[5216:5220], (1 << 20 | 1 << 23 | 1 << 26).to_bytes(4, 'little'))
        for letter, found in ((26, 2), (20, 0), (23, 1)):
            _same(shelf((yield from c.turn(0x7020 + letter))), ('GB - Backups', 3, found, 0))
        yield from c.turn(0x7010)
        yield from c.turn(0x8000, link_sim.GOING)
        done.append(len(c.commands))
        c.pads = 0x7ffe
        for _ in range(12):
            yield
        c.pads = link_sim.LET_GO
        for _ in range(900):
            yield
        raise AssertionError('the game was not started')

    class Started(link_sim.Snes, ShownSgb):
        def step(self, pc):
            if len(done) == 1 and pc == 0x09cc and any('Loading' in line for line in self.text()):
                done.append(True)                       # as in `game_started`
                self.after, self.sp = self.sp, self.sp - 2
                self.write(self.sp, 0x89)
                self.write(self.sp + 1, 0x1a)
                for n, letter in enumerate(b'TETRIS'.ljust(16, b'\0')):
                    self.mem[0xc03d + n] = letter
                return self.word(0x197e)
            if pc == 0x0ebb and hasattr(self, 'after'):
                self.sp = self.after
                del self.after
                return 0x1a89
            if len(done) == 2 and self.mem[0x101:0x103] != ROM[0x101:0x103] and self.mem[pc:pc + 2] == b'\x18\xfe':
                done.append(True)                       # it waits for the SGB to start again. The Game Boy does too, and only work RAM is kept
                block = bytes(self.vram[0][:16])
                _same((block[:4], block[7]), (b'AO\x15\x70', 255))
                self.pads, self.script, self.commands = None, None, []
                for n in range(0xff80, 0xffff):
                    self.mem[n] = 0xaa
                self.vram[0][:] = bytes(len(self.vram[0]))
                self.r.update(dict.fromkeys(self.r, 0x55))
                self.sp, self.mem[0xff47] = 0xfffe, 0xfc
                return 0x100
            if pc == 0x047e:
                done.append('over')
                raise Loaded
            return super().step(pc)
    c = Started(ROM, Card(card), [], False)
    c.mem[0xc2b3] = 2
    c.run(MOUNT)
    c.sp = 0xdfff
    c.keys = [START, *[DOWN] * 11, see('SNES mode'), A]
    c.script = script(c)
    try:
        c.run(0xa000)
    except Loaded:
        pass
    _same(done[1:], [True, True, 'over'])               # started, held for the SGB, and handed over
    _same((c.commands, c.greys, set(c.places)), ([0, 1, 4], [[int(word, 16) for word in sgb_screen.TITLES['TETRIS'].split()]] * 4, {0}))
    _same(bytes(c.mem[0x100:0x104]).hex(), 'c38002ff')
    _same((c.wrong, dict(c.dropped)), ([], {}))
    assert 0xdfff - c.low < 1400, f'{0xdfff - c.low} bytes of stack'


def super_game_boy_snes_pictures(colour):
    """SNES mode's box, manual and About this game: the files the SNES asks for, and the shelf again after each."""
    import x7_snes
    card, slot = tree({'GB': {'Backups': ['Tetris', 'Wario Land']}}, sgb=True), None
    slot, name = card['SYSTEM']['SLOT'], gbc_art.file_name('Tetris')[:8]

    def picture(n, blocks=1):
        return b''.join(x7_snes.balanced(b'AO' + bytes(14) + bytes([n, block]) * 2552) for block in range(blocks))
    long = {'SCREEN00.BIN': picture(1, 3), 'SCREEN01.BIN': picture(2, 40)}
    slot['BOXES'] = {'X7': {name: {'SHADESFZ.BIN': bytes(8192)}}, 'SNES': {name: {'PAGE001': long, 'PAGE006': {'SCREEN00.BIN': picture(3)}}}}
    slot['MANUALS'] = {'X7': {name: {'MANPAGES.BIN': bytes([1, 1]) + bytes(510), 'GAMEINFO.TXT': b'12\nTetris\nBlocks fall.\0'.ljust(512, b'\0')}},
                       'SNES': {name: {'PAGE011': {'SCREEN00.BIN': picture(4)}, 'PAGE200': {'SCREEN03.BIN': picture(5)}, 'PAGE202': {'SCREEN00.BIN': picture(6)}}}}
    other = gbc_art.file_name('Wario Land')[:8]
    slot['MANUALS']['X7'][other] = {'GAMEINFO.TXT': b'1\nWario Land\nTreasure.\0'.ljust(512, b'\0')}
    slot['MANUALS']['SNES'][other] = {'PAGE201': {'SCREEN00.BIN': picture(7)}}
    whole, done = snes_file.file()[0], []

    def starts(c):
        for n in range(4):
            block = yield from c.ask(0x7000 + n)
            assert block[128:5120] == whole[(8 + 10 * n) * 512 + 128:(18 + 10 * n) * 512], f'part {n} of the file'
        _same(link_sim.words((yield from c.expect(link_sim.SHELF, link_sim.LET_GO))), 'GB - Backups')

    def choose(c, line):                            # which one is lit, its help tells
        helps = {'View box art': "Shows the game's box", 'Read manual': "Shows the game's manual", 'About': "Shows the game's det"}
        yield from c.ask(0x7017)
        help_line = (yield from c.screen(('Game Menu', line)))[2]
        for _ in range(9):
            if help_line.startswith(helps[line]):
                break
            help_line = (yield from c.press(DOWN, 'Game Menu'))[2]
        else:
            raise AssertionError(f'{line} was never lit')
        yield from c.press(A)

    def pictures(c, kind, first, start, files):
        """files: (what is asked for, the picture that is there or None)"""
        block = yield from c.expect(0x701b)
        for _ in range(4):                          # it stays until the SNES has seen it
            yield
        _same([int.from_bytes(block[at:at + 2], 'little') for at in (6, 8, 10)], [kind, first, start])
        if not kind:
            for n, name in ((4, 'box.asm'), (5, 'box_zoom.asm')):
                block = yield from c.ask(0x7000 + n)
                assert block[128:5120] == whole[(8 + 10 * n) * 512 + 128:(18 + 10 * n) * 512], name
        for wanted, there in files:
            block = yield from c.ask(wanted)
            _same((f'{wanted:04x}', bytes(block[128:5120])), (f'{wanted:04x}', bytes([*there] * 2496) if there else bytes(4992)))
        c.pads = link_sim.LET_GO
        for _ in range(20):
            yield
        c.pads = link_sim.HELLO
        for _ in range(8):
            yield
        yield from starts(c)

    def script(c):
        for _ in range(8):
            yield
        yield from starts(c)
        yield from choose(c, 'View box art')
        yield from pictures(c, 0, 0, 0, [(0x5000, (1, 0)), (0x5801, (1, 1)), (0x5802, (1, 2)), (0x5001, (2, 0)), *((0x5c00 + n, (2, n)) for n in (1, 2, 9, 5, 39, 38, 4, 30, 17, 18, 1)), (0x5008, None), (0x5028, (3, 0)), (0x5000, (1, 0))])
        yield from choose(c, 'Read manual')
        yield from pictures(c, 1, 0, 0, [(0x3050, (4, 0)), (0x5000 + 199 * 8 + 3, (5, 0))])
        yield from choose(c, 'About')
        yield from c.screen(('Tetris', 'Blocks fall.', '1/3'))
        yield from c.press(RIGHT)
        yield from pictures(c, 3, 200, 0, [(0x5000 + 201 * 8, (6, 0))])
        yield from choose(c, 'About')
        yield from c.screen(('Tetris', 'Blocks fall.'))
        yield from c.press(B)
        yield from c.expect(link_sim.SHELF, link_sim.LET_GO)
        yield from c.ask(0x6001)                        # a game with its text as pictures: straight to those
        yield from choose(c, 'About')
        yield from pictures(c, 3, 200, 0, [(0x5000 + 200 * 8, (7, 0))])
        done.append(True)

    class Shown_(link_sim.Snes, ShownSgb):
        pass
    c = Shown_(ROM, Card(card), [], False)
    c.mem[0xc2b3] = 2
    c.run(MOUNT)
    c.sp = 0xdfff
    c.keys = [START, *[DOWN] * 11, see('SNES mode'), A]
    c.script = script(c)
    try:
        c.run(0xa000)
    except link_sim.Finished:
        pass
    assert done
    _same((c.wrong, dict(c.dropped)), ([], {}))
    assert 0xdfff - c.low < 1400, f'{0xdfff - c.low} bytes of stack'


def super_game_boy_messages(colour):
    """The OS's warnings and errors are in their usual order, at power on with anything in memory and after a shelf.
    And where the menu's memory can't be written, the shelf is as an original Game Boy has it."""
    import random
    usual = []
    go(tree(SHELF), [lambda c: usual.append(c.picture().tobytes())], False, sgb=True)

    class Asked(ShownSgb):
        def step(self, pc):
            if pc == 0x1f98:                        # what the cartridge says when the OS asks it for an SGB
                self.r['e'] = 1
            return super().step(pc)
    again = go(tree(SHELF), [], False, sgb=True)    # its code is changed already, as after the console's reset button
    for rom_now in (ROM, bytes(again.mem[:0x8000]) + ROM[0x8000:]):
        c = Asked(rom_now, Card(tree(SHELF)), [], False)
        noise = random.Random(1)
        for at in (*range(0xc000, 0xde00), *range(0xff80, 0xffff)):
            c.mem[at] = noise.randrange(256)
        for at in range(0xbfe0, 0xbff0):
            c.mem[at] = 0xff
        c.mem[0xd7d6], after = 0xff, []
        c.keys = [see(['WARNING', 'Settings reset', 'Press any key']), lettered, A,
                  see(['WARNING', 'Battery has run dry', 'Press any key']), lettered, A, see('Tetris'), lambda c: after.append(c.picture().tobytes())]
        c.sp = 0xdfff
        c.run(0x0a43)
        assert not c.keys, f'{len(c.keys)} buttons were never asked for'
        _same((c.mem[0xc2b3], after == usual), (2, True))
    c = again
    c.sp = 0xdfff
    c.run(SYM['take_down'])
    c.sp, c.keys = 0xdffe, [see(['ERROR:D4', 'disk write error']), lettered]
    c.mem[c.sp] = 0xd4
    c.run(0x1dfc)
    assert not c.keys

    class Fixed(ShownSgb):
        def write(self, a, v):
            if a >= 0x4000 or a < 0x100 or a in (0x1f0, 0x1f1, 0x1f2):
                super().write(a, v)
    whole, globals()['ShownSgb'] = ShownSgb, Fixed
    old, new = [], []
    try:
        c = go(tree(SHELF), [see('Tetris'), *menu('Appearance', False), RIGHT, see('Light'), B, B, RIGHT, see('Wario Land'), lambda c: old.append(c.picture().crop((0, 8, 160, 112)).tobytes())], False, sgb=True)
    finally:
        globals()['ShownSgb'] = whole
    go(tree(SHELF), [RIGHT, lambda c: new.append(c.picture().crop((0, 8, 160, 112)).tobytes())], False)
    assert old == new, 'not the shelf of an original Game Boy'
    _same(c.wrong, [])


def super_game_boy_kept(colour):
    """SGB2 lasts, beside the settings that share its place, and is only there for an SGB. No file: no border."""
    card = Card(tree(SHELF))
    c = go(card, [*menu('Appearance', False), DOWN, A, B, *[DOWN] * 6, A, see('Thin'), B, *menu('Color games', False), see('Color games     On'), B], False, sgb=True)
    _same((c.wrong, c.mem[SETTINGS]), ([], 0xa4))
    c = go(card, [see('Tetris'), border(1), START, *[DOWN] * 6, see('Thin'), B, UP, see('GBC')], False, sgb=True)
    _same((c.wrong, c.mem[SETTINGS]), ([], 0xa4))
    for colour, other in ((False, 'Pocket'), (True, 'Case')):       # the same card in the other two
        c = go(card, [*menu('Appearance', colour), see(other, 'Console'), B, B], colour)
        _same(c.mem[SETTINGS], 0xa4)
    bare = tree(SHELF)
    del bare['GBCSYS']['AMOLEOOS.BIN']
    c = go(bare, [see('Tetris'), RIGHT, see('Wario Land')], False, sgb=True)
    _same((c.commands, c.map), ([], None))

    class Fails(ShownSgb):                          # the card, once, as the console's tiles are read
        def step(self, pc):
            if pc == 0x28e1 and self.held and not self.mem[0xff40] & 0x80 and not getattr(self, 'failed', 0):
                self.failed = 1
                self.r['e'] = 1
                return self.pop()
            return super().step(pc)
    whole, globals()['ShownSgb'] = ShownSgb, Fails
    try:
        c = go(tree(SHELF), [see('Tetris'), RIGHT, see('Wario Land')], False, sgb=True)
    finally:
        globals()['ShownSgb'] = whole
    _same((c.failed, c.held, c.map, c.wrong), (1, None, None, []))


def help_pages(colour):
    go(tree(SHELF), [*menu('Help', colour), see('On the shelf'), A, see(['Settings', 'Help']), DOWN, A, see('slot. advance'), A,
                     see('About'), B, see('Tetris')], colour)


def everdrive(colour):
    """The OS's own switches are the bytes its Options page changes, kept on the card; the stock menu is there too."""
    card = Card(tree(SHELF))
    switches = lambda c: list(c.mem[0xc02d:0xc032])
    page = menu('EverDrive', colour)
    c = go(card, [*page, see(['EverDrive settings', 'Cheats         Off']), fits, A, see('Cheats          On'), DOWN, DOWN, DOWN, RIGHT,
                  see('Sys button      On'), fits, B, see(['Settings', 'EverDrive']), B, see('Tetris'),
                  *page, *[DOWN] * 5, see('Clock and tools'), A, see(['Main Menu', 'Recently Played']), A, see(['Cheats     : on', 'Sys Button : on', 'Swap A/B   : off']),
                  B, B, see('Tetris')], colour)
    _same(switches(c), [1, 0, 0, 1, 0])
    assert any(card.sectors[n][2:7] == bytes([1, 0, 0, 1, 0]) for n in c.writes), 'not on the card'


def stock_os(colour):
    """The way out leaves nothing of ours in the OS that matters, and our settings as they were."""
    kept = []

    def whole(c):
        parts = {**c.banks, c.mem[0xbd08]: c.mem[0xa000:0xbd00]}
        for at, length in restoring(STOCK, ROM, SYM):
            now = c.mem[at:at + length] if at < 0x8000 else parts[at // 0x2000][at % 0x2000:at % 0x2000 + length]
            assert now == STOCK[at:at + length], f'{at:05x} is still ours'
        _same(bytes(c.mem[SYM['shelf_limit']:SYM['shelf_limit'] + 2]), (0x10000 - OS_ENTRIES).to_bytes(2, 'little'))
        _same(c.mem[0xffff], 0)
        _same(bytes(c.mem[SETTINGS:SETTINGS + 16]), kept[0])
    keep = lambda c: kept.append(bytes(c.mem[SETTINGS:SETTINGS + 16]))
    # the made-up card has no settings the OS knows, and no clock: it says so, once each
    go(tree(SHELF), [*menu('Font', colour), keep, B, *menu('EverDrive', colour), UP, see('Exit to stock OS'), A, see('Settings reset'), A, see('Battery'), A,      # and it opens in the folder our shelf was
                     whole, see(['Page: 1 of 1', 'Tetris', 'Wario Land']), SELECT, see('Main Menu'), B, see('Zelda'), B, see(['Backups', 'Extras'], 'Zelda'), B, see(['GB', 'GBC']), B,
                     see(['Games', 'SYSTEM', 'GBCSYS']), DOWN, A, whole], colour)


def menu_file(colour):
    """Without its file, or with another build's, Start opens the stock menu instead."""
    for file in (None, MENU[:2] + b'\0\0' + MENU[4:], MENU[:700]):
        card = tree(SHELF)
        if file is None:
            del card['GBCSYS']['AMOLEOOS.BIN']
        else:
            card['GBCSYS']['AMOLEOOS.BIN'] = file
        go(card, [see('Tetris'), START, see('Main Menu'), B, see('Tetris'), RIGHT, see('Wario Land')], colour)


def fresh_card(colour):
    go(tree(SHELF, registry=False), [see('Tetris'), *menu('Font', colour), B, see('Tetris'), RIGHT, see('Wario Land')], colour)


def viewers(colour):
    """A game with a box and a manual has seven lines."""
    data = tree(SHELF)
    name = gbc_art.file_name('Tetris')[:8]
    data['SYSTEM']['SLOT']['BOXES'] = {'X7': {name: {f'SCREEN{i:02d}.BIN': bytes(8192) for i in range(3)}}}
    data['SYSTEM']['SLOT']['MANUALS'] = {'X7': {name: {'MANPAGES.BIN': bytes([1, 1]) + bytes(510)}}}
    go(data, [SELECT, lambda c: print('   ', [t for t in c.text() if t]), see(['Read manual', 'Favourite']), B, see('Tetris')], colour)


INFO = {'Title': 'Tetris', 'Year': '1989', 'Publisher': 'Nintendo', 'Developer': 'Bullet-Proof Software', 'Genre': 'Puzzle',
        'Players': '1-2', 'Multiplayer': 'Link cable',
        'about': 'Blocks of seven shapes fall into a narrow well. Turn them and slide them to fill a whole row, and it clears; '
                 'fill four rows with one long block for the most points. The well fills faster at each level.\n'
                 'Game A goes on for as long as you last. Game B asks for 25 rows, with rubble in the way to begin with. '
                 'Two players can race over a link cable, where clearing rows raises the other well.'}


def about_game(colour):
    """The text file's pages, turned both ways and round the ends, and the shelf the same afterwards."""
    pages = make_about.x7_file(INFO)
    many = len(pages) // 512
    assert many == 3, many
    name, looks = gbc_art.file_name('Tetris')[:8], []

    def page(n):
        def check(c):
            raw = c.mem[0xc145:0xc145 + 360]
            got = [bytes(b & 127 for b in raw[y * 20:y * 20 + 20]).decode().rstrip() for y in range(18)]
            want = pages[n * 512:n * 512 + 512].split(b'\0')[0].decode().split('\n')[1:]
            _same(got[:17], want + [''] * (17 - len(want)))
            _same(got[0].strip(), 'Tetris')
            _same(got[17], f' {n + 1}/{many} < > page B back')
            assert all(b & 128 for b in raw[:20] + raw[340:]) and not any(b & 128 for b in raw[20:340])
            if many > 1 and os.environ.get('SHOTS'):
                c.picture().save(f'{os.environ["SHOTS"]}/about-{"gbc" if colour else "gb"}-{n}.png')
        return check

    def look(c):
        looks.append(c.picture().tobytes())

    def eight(c):
        text = [t.strip() for t in c.text() if t.strip()]
        for words in ('View box art', 'Read manual', 'About this game', 'Favourite'):
            assert sum(words in t for t in text) == 1, (words, text)
        if os.environ.get('SHOTS'):
            c.picture().save(f'{os.environ["SHOTS"]}/about-{"gbc" if colour else "gb"}-menu.png')
    data = tree(SHELF)
    front = {'SCREENFZ.BIN' if colour else 'SHADESFZ.BIN': bytes(8192)}
    data['SYSTEM']['SLOT']['BOXES'] = {'X7': {name: front}}
    data['SYSTEM']['SLOT']['MANUALS'] = {'X7': {name: {'MANPAGES.BIN': bytes([1, 1]) + bytes(510), 'GAMEINFO.TXT': pages}}}
    # all eight lines, and the page from its own
    go(data, [look, SELECT, eight] + [DOWN] * 6 + [says(help_text.SELECT[7]), A, page(0), RIGHT, page(1), RIGHT, page(2), RIGHT, page(0), LEFT, page(2), UP, B,
              see('Tetris'), look, RIGHT, see('Wario Land'), SELECT, see('Favourite', 'About this'), B, LEFT, look] + [SELECT] + [DOWN] * 7 + [A, SELECT, see('Unfavourite'), B], colour)
    assert looks[0] == looks[1] == looks[2], 'the shelf looks different afterwards'
    # with nothing else, and one page: Left and Right do nothing
    pages, many = make_about.x7_file({'Title': 'Tetris', 'Year': '1989'}), 1
    data['SYSTEM']['SLOT']['BOXES'], data['SYSTEM']['SLOT']['MANUALS'] = {}, {'X7': {name: {'GAMEINFO.TXT': pages}}}
    go(data, [SELECT, see('About this game', 'manual', 'box art')] + [DOWN] * 4 + [A, page(0), RIGHT, page(0), LEFT, page(0), A, see('Tetris')], colour)
    # one written by hand: a line too long, Windows line ends, letters the font lacks and no 0
    hand = b'1\r\n' + b'x' * 30 + b'\r\ncaf\xc3\xa9\r\n'
    data['SYSTEM']['SLOT']['MANUALS']['X7'][name]['GAMEINFO.TXT'] = hand + b' ' * (512 - len(hand))
    go(data, [SELECT] + [DOWN] * 4 + [A, lambda c: _same([bytes(b & 127 for b in c.mem[0xc145 + y * 20:0xc145 + y * 20 + 20]).decode().rstrip() for y in range(3)], ['x' * 20, 'x' * 10, 'caf']), B, see('Tetris')], colour)


def about_pictures_end(colour):
    """The screenshots after the text: each is its file, they go round with the text, and the text and shelf come back whole."""
    pictures = [drawing(160, 144, n) for n in (1, 2)]
    pages = make_about.x7_file(INFO, len(pictures))
    texts = len(pages) // 512
    assert pages[:3] == b'%d2\n' % texts and texts == 3, pages[:3]
    name, looks, words = gbc_art.file_name('Tetris')[:8], {}, []
    folder = {'GAMEINFO.TXT': pages, **about_pictures.x7_files(pictures)}
    data = tree(SHELF)
    data['SYSTEM']['SLOT']['MANUALS'] = {'X7': {name: folder}}

    def text(n):
        def check(c):
            assert c.mem[0xd690] == 0, 'the ring turns over the text'
            _same(bytes(b & 127 for b in c.mem[0xc145 + 340:0xc145 + 360]).decode().rstrip(), f' {n + 1}/{texts + 2} < > page B back')
            now = c.picture().tobytes()
            _same(looks.setdefault(n, now) == now, True)
        return check

    def look(c):
        looks.setdefault('shelf', c.picture().tobytes())
        assert looks['shelf'] == c.picture().tobytes(), 'the shelf looks different afterwards'
    seen, step = [], Shown.step

    def watch(self, pc):
        if pc == SYM['wait_press'] and self.mem[0xbd08] == 8:
            page = self.mem[0xd5bc] - 200
            made = folder[f'PAGE{201 + page}{"C" if colour else "G"}.BIN']
            if colour:
                assert made[512:512 + 6144] == bytes(self.vram[1][:0x1000]) + bytes(self.vram[0][0x800:0x1000]), page
            else:
                assert made[:5760] == bytes(self.vram[0][:0xe80]) + bytes(self.vram[0][0x1000:0x1800]), page
            seen.append(page)
        return step(self, pc)
    Shown.step = watch
    opens = [SELECT] + [DOWN] * 4 + [A, text(0)]
    pad = lambda *keys: [0] + [n for key in keys for n in (0, PAD[key])] + [0]
    try:
        # through them all and round to the first page; back the other way to the text's last; and closed from a picture
        go(data, [look, *opens, RIGHT, text(1), RIGHT, text(2), RIGHT, text(0), LEFT, text(2), LEFT, text(1), RIGHT, text(2), RIGHT, see('Tetris'), look,
                  RIGHT, see('Wario Land'), LEFT, look], colour, pad(*'RRLLUB'), 60)
        _same(seen, [0, 1, 1, 0, 0, 0])
        # closed from the text after a picture
        seen.clear()
        go(data, [look, *opens, LEFT, text(0), B, see('Tetris'), look], colour, pad('R'), 60)
        _same(seen, [1])
        # a picture that is not there: the text's first page
        del folder[f'PAGE202{"C" if colour else "G"}.BIN']
        seen.clear()
        go(data, [look, *opens, LEFT, text(0), RIGHT, text(1), B, see('Tetris'), look], colour, pad(), 60)
        _same(seen, [])
    finally:
        Shown.step = step


def drawing(w, h, n):
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (w, h), (240, 236, 220))
    d = ImageDraw.Draw(im)
    for y in range(0, h, 40):
        for x in range(0, w, 90):
            d.rectangle((x + 4, y + 4, x + 60, y + 30), fill=((x * 3 + n * 70) % 255, y * 5 % 255, n * 110 % 255))
    return im


def view(files, colour, line, presses, name_of):
    """Open a viewer from the launch menu; at each of its waits, what is up must be the file's."""
    data = tree(SHELF)
    data['SYSTEM']['SLOT'].update({kind: {'X7': {gbc_art.file_name('Tetris')[:8]: made}} for kind, made in files.items()})
    seen, step = [], Shown.step

    def watch(self, pc):
        if pc == SYM['wait_press'] and self.mem[0xbd08] == 8:
            name, start = name_of(self)
            if name:
                made = {**files.get('BOXES', {}), **files.get('MANUALS', {})}[name]
                if colour:
                    part = made[start * 16 * 512:][:16 * 512]
                    same = part[512:512 + 6144] == bytes(self.vram[1][:0x1000]) + bytes(self.vram[0][0x800:0x1000])
                else:
                    part = made[start * 12 * 512:][:5760]
                    same = part == bytes(self.vram[0][:0xe80]) + bytes(self.vram[0][0x1000:0x1800])
                assert same, f'{name} at {start} is not what is up'
            seen.append((name, start))
        return step(self, pc)
    Shown.step = watch
    pad = [0]
    for key in presses:
        pad += [0, key]
    try:
        go(data, [SELECT] + [DOWN] * line + [A, see('Tetris'), RIGHT, see('Wario Land')], colour, pad + [0], 60)
    finally:
        Shown.step = step
    assert len(seen) == len(presses), f'{len(seen)} views for {len(presses)} buttons: {seen}'
    return seen


PAD = dict(R=0x10, L=0x20, U=0x40, D=0x80, A=1, B=2, r=0x14, l=0x24)


def manual(colour):
    pages = [drawing(720, 600, 1), drawing(720, 700, 2)]
    made, rows = {}, []
    for n, page in enumerate(pages, 1):
        files, count = make_x7_manual.page_files(page)
        rows.append(count)
        made.update({f'PAGE{n:03d}{mode}.BIN': data for mode, data in files.items()})
    made['MANPAGES.BIN'] = make_x7_manual.index_file(rows)

    def name_of(c):
        page, zoom, col, row = (c.mem[a] for a in (0xd5bc, 0xd431, 0xd432, 0xd433))
        return f'PAGE{page + 1:03d}{"C" if colour else "G"}.BIN', 1 + row * 3 + col if zoom else 0
    seen = view({'MANUALS': made}, colour, 4, [PAD[k] for k in 'RLARDrlBB'], name_of)
    assert ('PAGE002C.BIN' if colour else 'PAGE002G.BIN') in {name for name, _ in seen} and any(at for _, at in seen), seen


def boxes(made, code=None):
    """Tetris's box files, and the file that turns the box smoothly unless this is a `stepped` run."""
    code = (b'' if STEPPED else SPIN) if code is None else code
    # as many boxes, and files for one, as a real card has: the OS lists them all to open a file
    made = {**made, **{f'OTHER{n:03}.BIN': b'' for n in range(max(0, 240 - len(made)))}}
    others = {f'{n:08X}': {} for n in range(300)}
    return {'X7': {**others, gbc_art.file_name('Tetris')[:8]: made, **({'TURNCODE.BIN': code} if code else {})}}


def stepped(check):
    """The same check without that file."""
    def run(colour):
        global STEPPED
        STEPPED = True
        check(colour)
    run.__name__ = check.__name__ + '_stepped'
    return run


STEPPED = False


def box(colour):
    """The box turns and tilts, is drawn on the cart at every angle, and shows a face's picture only on A."""
    from PIL import Image, ImageChops
    sizes = dict(F=(280, 280), R=(48, 280), B=(280, 280), L=(48, 280), T=(280, 48), U=(280, 48))
    faces = {k: drawing(*size, n) for n, (k, size) in enumerate(sizes.items())}
    make, kind = (make_x7_box.encode, 'SCREEN') if colour else (make_x7_box.encode_grey, 'SHADES')
    want = {'FZ', 'RZ', 'BZ', 'LZ', 'TZ', 'UZ', 'FA', 'FB', 'FG'}
    made = {f'{kind}{name}.BIN': make(im)[0] for name, im in make_x7_box.screens(faces) if name in want}
    made.update({'TURNDATA.BIN': make_x7_box.turn_data(faces)} if colour else {'TURNGREY.BIN': make_x7_box.turn_grey(faces)})

    def tiles(data, palettes=None):             # 96 x 16, as the file has it
        im = Image.new('RGB', (96, 16))
        for y in range(16):
            for x in range(96):
                at = (y // 8 * 12 + x // 8) * 16 + y % 8 * 2
                v = data[at] >> 7 - x % 8 & 1 | (data[at + 1] >> 7 - x % 8 & 1) << 1
                if palettes:
                    c = int.from_bytes(palettes[y // 8 * 8 + v * 2:][:2], 'little')
                    im.putpixel((x, y), tuple((c >> n & 31) * 255 // 31 for n in (0, 5, 10)))
                else:
                    im.putpixel((x, y), (v * 85,) * 3)
        return im
    turn = made['TURNDATA.BIN' if colour else 'TURNGREY.BIN']
    first = 512 * 43 if colour else 0
    ends = [tiles(part, part[384:400] if colour else None) for part in (turn[first:first + 512], turn[first + 512:first + 1024])]
    seen, step, shown = [], Shown.step, {}

    def same(a, b, what):
        assert not ImageChops.difference(a, b).getbbox(), f'{what}, in {ImageChops.difference(a, b).getbbox()}'

    def arrived(c):
        face, angle, tilt, way, up, zoom, col, row = (c.mem[a] for a in (0xd430, 0xd5b0, 0xd5b6, 0xd5b7, 0xd5b8, 0xd431, 0xd432, 0xd433))
        now = c.picture()
        if up:
            letter = 'TU'[way] if tilt else 'FRBL'[face]
            name = f'{kind}{letter}{chr(65 + row * 5 + col) if zoom else "Z"}.BIN'
            part = made[name]
            if colour:
                right = part[512:512 + 6144] == bytes(c.vram[1][:0x1000]) + bytes(c.vram[0][0x800:0x1000])
            else:
                right = part[:5760] == bytes(c.vram[0][:0xe80]) + bytes(c.vram[0][0x1000:0x1800])
            assert right, f'{name} is not what is up'
            seen.append(name)
            return
        seen.append((face, angle, tilt, way))
        same(shown.setdefault(seen[-1], now), now, f'{seen[-1]} looks different this time')
        if tilt == 36:
            end = ends[way].rotate(180) if face == 2 else ends[way]
            same(now.crop((32, 64, 128, 80)), end, f'the {("top", "underside")[way]} from {face}')
            assert len(now.crop((0, 0, 160, 64)).getcolors()) == len(now.crop((0, 80, 160, 144)).getcolors()) == 1, 'something is up beside it'
        else:
            assert len(now.getcolors()) > 1, f'nothing is up at {seen[-1]}'

    class Pad(list):                            # one press each time the viewer waits; small letters are held
        now = held = 0

        def __bool__(self):
            return True

        def __getitem__(self, n):
            return self.now

        def pop(self, n=0):
            if self.held:
                self.held -= 1
            else:
                self.now = 0
    pad, presses, films = Pad(), list('AARDBBuAABdULuRdAB' + 'R' * 15 + 'uABddB'), []

    def watch(self, pc):
        if self.mem[0xbd08] == 8 and pc == SYM['wait_press']:
            self.pad, self.due = pad, 2
        if self.mem[0xbd08] == 8 and pc == SYM['pressed'] and getattr(self, 'due', 0):
            self.due -= 1
            if self.due:                        # a whole frame of it first
                return step(self, pc)
            arrived(self)
            if presses:
                key = presses.pop(0)
                pad.now, pad.held = PAD[key.upper()], 14 if key.islower() else 0
                if key in 'ud' and self.mem[0xd5b8] == 0:
                    self.film = []
                    films.append(self.film)
                else:
                    self.film = None
        return step(self, pc)
    Shown.step = watch
    data = tree(SHELF)
    data['SYSTEM']['SLOT']['BOXES'] = boxes(made)
    try:
        go(data, [SELECT] + [DOWN] * 4 + [A, see('Tetris'), RIGHT, see('Wario Land')], colour, [0], 0)
    finally:
        Shown.step = step
    assert not presses, f'{presses} were never pressed: {seen}'
    ends_seen = {(face, 0, 36, way) for face in (0, 2) for way in (0, 1)}
    missed = {f'{kind}{n}.BIN' for n in ('FZ', 'FA', 'FB', 'FG', 'TZ', 'UZ')} | ends_seen | {(1, 0, 0, 0)}
    missed -= {s if isinstance(s, str) else (*s[:3], s[3] * (s[2] > 0)) for s in seen}
    assert not missed, f'never came to {missed}: {seen}'
    for film in films:
        assert all(len(im.getcolors() or 'many') > 1 for im in film), 'the box blinked as it tilted'


def box_crossing(colour):
    """Up or Down while it is turned, and Left or Right while it is tilted: the face, then one step that way."""
    sizes = dict(F=(280, 280), R=(48, 280), B=(280, 280), L=(48, 280), T=(280, 48), U=(280, 48))
    faces = {k: drawing(*size, n) for n, (k, size) in enumerate(sizes.items())}
    kind, make = ('SCREEN', make_x7_box.encode) if colour else ('SHADES', make_x7_box.encode_grey)
    made = {f'{kind}FZ.BIN': make(drawing(160, 144, 0))[0]}
    made.update({'TURNDATA.BIN': make_x7_box.turn_data(faces)} if colour else {'TURNGREY.BIN': make_x7_box.turn_grey(faces)})
    # the button, then the side, its angle (0-6), the tilt (0-36) and which way it leans
    plan = [('R', 0, 1, 0, 0), ('U', 0, 0, 6, 0), ('L', 3, 6, 0, 0), ('D', 0, 0, 6, 1), ('L', 3, 6, 0, 1),
            *(('L', 3, n, 0, 1) for n in (5, 4, 3, 2, 1, 0)), ('U', 0, 0, 6, 0), ('L', 3, 6, 0, 0),    # from the spine
            *(('L', 3, n, 0, 0) for n in (5, 4, 3, 2, 1, 0)), ('L', 2, 6, 0, 0), ('L', 2, 5, 0, 0),
            ('D', 2, 0, 6, 1), ('L', 1, 6, 0, 1), ('U', 2, 0, 6, 0), ('R', 2, 1, 0, 0)]
    seen, step, presses = [], Shown.step, [p[0] for p in plan] + ['B']

    def watch(self, pc):
        if self.mem[0xbd08] == 8 and pc == SYM['wait_press']:
            self.pad, self.due = [0], True
        if self.mem[0xbd08] == 8 and pc == SYM['pressed'] and getattr(self, 'due', False):
            self.due, self.pad = False, [PAD[presses.pop(0)]] if presses else [0]
            seen.append(tuple(self.mem[a] for a in (0xd430, 0xd5b0, 0xd5b6, 0xd5b7)))
        return step(self, pc)
    Shown.step = watch
    data = tree(SHELF)
    data['SYSTEM']['SLOT']['BOXES'] = boxes(made)
    try:
        go(data, [SELECT] + [DOWN] * 4 + [A, see('Tetris'), RIGHT, see('Wario Land')], colour, [0], 0)
    finally:
        Shown.step = step
    assert seen[1:] == [p[1:] for p in plan], next((n, p, s) for n, (p, s) in enumerate(zip(plan, seen[1:])) if p[1:] != s)


def box_nearest(colour):
    """A at any angle or tilt opens the side that shows the most; there, only B goes back to the box."""
    sizes = dict(F=(280, 280), R=(48, 280), B=(280, 280), L=(48, 280), T=(280, 48), U=(280, 48))
    faces = {k: drawing(*size, n) for n, (k, size) in enumerate(sizes.items())}
    kind, make = ('SCREEN', make_x7_box.encode) if colour else ('SHADES', make_x7_box.encode_grey)
    made = {}
    for n, k in enumerate('FRBLTU'):
        art = drawing(160, 144, n)
        art.paste((0, 0, 0), (n * 24, 0, n * 24 + 24, 144))
        made[f'{kind}{k}Z.BIN'] = make(art)[0]
    files = {**made, **({'TURNDATA.BIN': make_x7_box.turn_data(faces)} if colour else {'TURNGREY.BIN': make_x7_box.turn_grey(faces)})}
    # buttons, then what is up: a picture, or the box by its side, angle and tilt
    plan = [('RRRRRA', 'F'), ('L', 'F'), ('R', 'F'), ('U', 'F'), ('D', 'F'), ('B', (0, 0, 0)), ('RRRRRRA', 'R'), ('U', 'R'), ('B', (1, 0, 0)),
            ('RA', 'R'), ('B', (1, 0, 0)), ('RRA', 'B'), ('B', (2, 0, 0)), ('UUUUUA', 'B'), ('B', (2, 0, 0)),
            ('DDDDDDA', 'U'), ('L', 'U'), ('B', (2, 0, 36)), ('RA', 'B'), ('B', (2, 0, 0)), ('RRRRRRA', 'L'), ('B', (3, 0, 0))]
    seen, step, presses = [], Shown.step, [k for keys, _ in plan for k in keys] + ['B']

    def watch(self, pc):
        if self.mem[0xbd08] == 8 and pc == SYM['wait_press']:
            self.pad, self.due = [0], True
        if self.mem[0xbd08] == 8 and pc == SYM['pressed'] and getattr(self, 'due', False):
            self.due, self.pad = False, [PAD[presses.pop(0)]] if presses else [0]
            now = tuple(self.mem[a] for a in (0xd430, 0xd5b0, 0xd5b6))
            if self.mem[0xd5b8]:
                tiles = (bytes(self.vram[1][:0x1000]) + bytes(self.vram[0][0x800:0x1000]) if colour else
                         bytes(self.vram[0][:0xe80]) + bytes(self.vram[0][0x1000:0x1800]))
                now = ''.join(n[6] for n, d in made.items() if (d[512:512 + 6144] if colour else d[:5760]) == tiles)
            seen.append(now)
        return step(self, pc)
    Shown.step = watch
    data = tree(SHELF)
    data['SYSTEM']['SLOT']['BOXES'] = boxes(files)
    try:
        go(data, [SELECT] + [DOWN] * 4 + [A, see('Tetris'), RIGHT, see('Wario Land')], colour, [0], 0)
    finally:
        Shown.step = step
    at = 0
    for n, (keys, want) in enumerate(plan):
        at += len(keys)
        assert seen[at] == want, f'{n}: after {keys} came {seen[at]}, not {want}'


def zooming(colour, plan):
    """The left side has no picture. `plan`: buttons, then the picture that is up, or None for the box. After it, B leaves,
    and the menu must not come back scrolled."""
    sizes = dict(F=(280, 280), R=(48, 280), B=(280, 280), L=(48, 280), T=(280, 48), U=(280, 48))
    faces = {k: drawing(*size, n) for n, (k, size) in enumerate(sizes.items())}
    faces['L'].info['missing'] = True
    kind, make = ('SCREEN', make_x7_box.encode) if colour else ('SHADES', make_x7_box.encode_grey)
    screens = dict(make_x7_box.screens(faces))
    _same(sorted(n for n in screens if n[0] in 'RLTU'), sorted(['RZ', 'RA', 'RF', 'RK', 'RP', 'RU', 'LZ'] + [f + c for f in 'TU' for c in 'ZABCDE']))
    made = {f'{kind}{n}.BIN': make(screens[n])[0] for n in {'FZ'} | {n for _, n in plan if n} | {n for n in screens if n[0] in {side[0] for _, side in plan if side} & set('RT')}}
    made.update({'TURNDATA.BIN': make_x7_box.turn_data(faces)} if colour else {'TURNGREY.BIN': make_x7_box.turn_grey(faces)})
    seen, step, done, presses, looks = [], Shown.step, Shown.frame_done, [k for keys, _ in plan for k in keys] + ['B'], []

    def watch(self, pc):
        if self.mem[0xbd08] == 8 and pc == SYM['wait_press']:
            self.pad, self.due = [0], True
        if self.mem[0xbd08] == 8 and pc == SYM['pressed'] and getattr(self, 'due', False):
            self.due, self.pad = False, [PAD[presses.pop(0)]] if presses else [0]
            name = None
            if self.mem[0xd5b8]:
                tilt, way, face, zoom, col, row = (self.mem[a] for a in (0xd5b6, 0xd5b7, 0xd430, 0xd431, 0xd432, 0xd433))
                name = ('TU'[way] if tilt else 'FRBL'[face]) + (chr(65 + row * 5 + col) if zoom else 'Z')
                part = made[f'{kind}{name}.BIN']
                right = (part[512:512 + 6144] == bytes(self.vram[1][:0x1000]) + bytes(self.vram[0][0x800:0x1000]) if colour else
                         part[:5760] == bytes(self.vram[0][:0xe80]) + bytes(self.vram[0][0x1000:0x1800]))
                assert right, f'{name} is not what is up'
            seen.append(name)
        if self.mem[0xbd08] == 8 and pc == SYM['view_exit']:
            self.left = True
        return step(self, pc)

    def frame(self):
        done(self)
        if getattr(self, 'left', False) and self.last[0]:       # the title's line, which the shelf never scrolls itself
            lcdc, scy, _, bgp, _, pal = self.last[0]
            assert lcdc & 8 or not scy or (not any(pal) if colour else bgp == 0xff), f'the menu is scrolled by {scy} on the way out'

    def look(c):
        c.left = False
        looks.append(c.picture().tobytes())
    Shown.step, Shown.frame_done = watch, frame
    data = tree(SHELF)
    data['SYSTEM']['SLOT']['BOXES'] = boxes(made)
    try:
        go(data, [look, SELECT] + [DOWN] * 4 + [A, see('Tetris'), look, RIGHT, see('Wario Land')], colour, [0], 0)
    finally:
        Shown.step, Shown.frame_done = step, done
    at = 0
    for n, (keys, want) in enumerate(plan):
        at += len(keys)
        assert seen[at] == want, f'{n}: after {keys} came {seen[at]}, not {want}'
    assert looks[0] == looks[1], 'the shelf looks different afterwards'


def box_zoom(colour):
    """A spine zooms over its one column, the back over its grid, and a side with no picture not at all."""
    zooming(colour, [('RRRRRRA', 'RZ'), ('A', 'RA'), ('R', 'RA'), ('D', 'RF'), ('DDD', 'RU'), ('D', 'RU'), ('A', 'RZ'), ('B', None),
                     ('RRA', 'BZ'), ('A', 'BA'), ('R', 'BB'), ('D', 'BG'), ('B', 'BZ'), ('B', None),
                     ('RRRRRRA', 'LZ'), ('A', 'LZ'), ('A', 'LZ'), ('B', None)])


def box_zoom_ends(colour):
    """The top and underside zoom over their one row; the viewer is left with the box tilted right over."""
    zooming(colour, [('DDDDDDA', 'UZ'), ('A', 'UA'), ('D', 'UA'), ('R', 'UB'), ('A', 'UZ'), ('B', None), ('RA', 'FZ'), ('A', 'FA'), ('D', 'FF'), ('BB', None),
                     ('UUUUUUA', 'TZ'), ('A', 'TA'), ('RRRR', 'TE'), ('R', 'TE'), ('U', 'TE'), ('B', 'TZ'), ('B', None)])


def box_pictures(colour):
    """Box files with nothing to turn, as older ones are: the arrows go from picture to picture."""
    kind, size = ('SCREEN', 8192) if colour else ('SHADES', 6144)
    make = make_x7_box.encode if colour else make_x7_box.encode_grey
    made = {}
    for n, k in enumerate('FRBLTU'):
        art = drawing(160, 144, n)
        art.paste((0, 0, 0), (n * 24, 0, n * 24 + 24, 144))     # so that no two have the same tiles
        made[f'{kind}{k}Z.BIN'] = make(art)[0]
    seen, step = [], Shown.step

    def watch(self, pc):
        if self.mem[0xbd08] == 8 and pc == SYM['wait_press']:
            self.pad, self.due = [0], True
        if self.mem[0xbd08] == 8 and pc == SYM['pressed'] and getattr(self, 'due', False):
            self.due, self.pad = False, [PAD[presses.pop(0)]] if presses else [0]
            tiles = (bytes(self.vram[1][:0x1000]) + bytes(self.vram[0][0x800:0x1000]) if colour else
                     bytes(self.vram[0][:0xe80]) + bytes(self.vram[0][0x1000:0x1800]))
            seen.extend(n[6] for n, d in made.items() if (d[512:512 + 6144] if colour else d[:5760]) == tiles)
        return step(self, pc)
    Shown.step = watch
    data = tree(SHELF)
    data['SYSTEM']['SLOT']['BOXES'] = boxes(made)
    presses = list('RRRRLUDDRB')
    try:
        go(data, [SELECT] + [DOWN] * 4 + [A, see('Tetris'), RIGHT, see('Wario Land')], colour, [0], 0)
    finally:
        Shown.step = step
    assert ''.join(seen) == 'FRBLFLTLUL', ''.join(seen)


HELD = [2] * 60 + [0]           # what the buttons read as while B is held for its second, and let go


def panel(c):
    """The letter list as it is on the screen: (letters in each column, the chosen one, its width)."""
    rows = [bytes(c.vram[0][0x1800 + y * 32:0x1805 + y * 32]) for y in range(18)]
    wide = next((x for x in range(5) if rows[0][x] != 0xa0), 5)
    cells = [(x, rows[y][x]) for x in range(wide) for y in range(18) if rows[y][x] != 0xa0]
    chosen = [chr(v) for _, v in cells if v < 128]
    return [''.join(chr(v & 127) for x, v in cells if x == at) for at in (1, 3)], ''.join(chosen), wide


def lists(columns, chosen):
    def check(c):
        got = panel(c)
        want = (list(columns) + [''])[:2], chosen, 3 if len(columns) == 1 else 5
        assert got == want, f'the list is {got}, not {want}'
        if c.colour:
            _same(bytes(c.vram[1][0x1800:0x1800 + want[2]]), bytes(want[2]))
    return check


def letter_list(colour):
    games = ['1942', 'Asterix', 'Astro Boy', 'Boxxle', 'Castlevania', 'Contra']
    data = tree({'GB': {'Backups': games, 'Extras': ['Zelda']}, 'GBC': {'Backups': ['Shantae']}})
    at = lambda name: see(name, *[g for g in games if g != name])
    first = {}

    def same(name):                             # the shelf is as it was before
        def check(c):
            at(name)(c)
            now = c.picture().tobytes()
            assert first.setdefault(name, now) == now, f'{name} is not drawn as it was'
        return check
    one = ['#ABC'],
    go(data, [same('1942'), B, lists(*one, '#'), B, same('1942'), B, DOWN, lists(*one, 'A'), LEFT, RIGHT, lists(*one, 'A'), A, same('Asterix'),
              RIGHT, same('Astro Boy'), B, lists(*one, 'A'), UP, UP, lists(*one, 'C'), A, same('Castlevania'),
              RIGHT, same('Contra'), B, lists(*one, 'C'), A, same('Castlevania'), B, DOWN, DOWN, DOWN, lists(*one, 'B'), A, same('Boxxle'),
              LEFT, same('Astro Boy'), DOWN, see('Zelda'), B, lists(['Z'], 'Z'), DOWN, lists(['Z'], 'Z'), A, see('Zelda'), UP, same('1942')], colour, HELD * 8)
    # a tap, or anything pressed with it, is no hold; nor is there a list among a game's versions
    c = go(data, [same('1942'), B, same('1942'), B, same('1942'), RIGHT, same('Asterix')], colour, [2] * 59 + [0] + [2] * 30 + [3] * 40)
    go(tree({'GB': {'Backups': games}}, {'Boxxle': ['Rev A']}), [*[RIGHT] * 3, see('Boxxle'), A, see('Original'), B, same('Boxxle'), B, lists(*one, 'B'), B, same('Boxxle')], colour, HELD)


def letter_columns(colour):
    names = ['7th Game'] + [f'{chr(65 + i)} Game' for i in range(26)]
    whole = '#ABCDEFGHIJKLM', 'NOPQRSTUVWXYZ'
    # it slides a column at a time, unless animation is switched off
    for still in (False, True):
        steps, keep = [], Shown.frame_done

        def film(self):
            keep(self)
            wide = panel(self)[2]
            if not steps or steps[-1] != wide:
                steps.append(wide)
        Shown.frame_done = film
        try:
            go(tree({'GB': {'Backups': names}}), [*([*menu('Animation', colour), B] if still else []), see('7th Game'), lambda c: steps.clear(), B, lists(whole, '#'), RIGHT, lists(whole, 'N'), LEFT, lists(whole, '#'), UP, lists(whole, 'Z'),
               LEFT, lists(whole, 'L'), DOWN, lists(whole, 'M'), RIGHT, lists(whole, 'Z'), DOWN, lists(whole, '#'), RIGHT, DOWN, lists(whole, 'O'), A, see('O Game')], colour, HELD)
        finally:
            Shown.frame_done = keep
        _same(steps, [0, 5, 0] if still else [0, 1, 2, 3, 4, 5, 4, 3, 2, 1, 0])


def letter_single(colour):
    """A shelf of one game."""
    go(tree({'GB': {'Backups': ['Tetris']}}), [B, lists(['T'], 'T'), A, see('Tetris')], colour, HELD)


def letters_missing(colour):
    """No file of ours on the card, or another build's: the shelf is only drawn again."""
    data = tree(SHELF)
    del data['GBCSYS']['AMOLEOOS.BIN']
    go(data, [RIGHT, see('Wario Land'), B, see('Wario Land'), RIGHT, see('Zelda')], colour, HELD)


def crowd(colour):
    """A shelf stops at 300 games: the first the card holds, sorted, with room to spare for the menus and letters."""
    name = lambda i: f'Game {chr(65 + i // 26)}{chr(65 + i % 26)}'
    games = [name(i) for i in (*range(309, 9, -1), *range(10))]
    data = tree({'GB': {'Backups': []}})
    data['Games']['GB']['Backups'] = {g: {g + '.gb': bytes(512)} for g in games}

    def counted(c):
        _same(c.mem[0xbc8c] | c.mem[0xbc8d] << 8, 300)
    go(data, [see(name(10)), counted, RIGHT, see(name(11)), LEFT, LEFT, see(name(309)), B, lists(['G'], 'G'), A, see(name(10)), LEFT, see(name(309)),
              SELECT, see('Select And Start'), B, see(name(309)), START, see('Settings'), B, see(name(309))], colour, HELD)


def limit(colour):
    """The same stop, at 5 so that it is quick: only for what the browser lists. A file is found past it."""
    global ROM
    whole, at = ROM, SYM['shelf_limit']
    _same(whole[at:at + 2], (0x10000 - SHELF_GAMES).to_bytes(2, 'little'))
    ROM = whole[:at] + (0x10000 - 5).to_bytes(2, 'little') + whole[at + 2:]
    games = ['Zelda', 'Boxxle', 'Tetris', 'Asterix', 'Mario', 'Contra', 'Alleyway']
    try:
        for n in (4, 5, 6, 7):
            data = tree({'GB': {'Backups': games[:n], 'Extras': ['Homebrew One']}}, {'Zelda': [f'Rev {c}' for c in 'ABCDEFG']})
            x7 = data['SYSTEM']['SLOT']['CARTS']['X7']
            data['SYSTEM']['SLOT']['CARTS']['X7'] = {**{f'Z{i}': {} for i in range(12)}, **x7}      # the art is past the twelfth
            shown = sorted(games[:min(n, 5)])
            keys = [lambda c, n=n: _same(c.mem[0xbc8c], min(n, 5))]
            for game in shown:
                keys += [see(game, *(g for g in games if g != game)), colours(CART, 3), RIGHT]
            go(data, [*keys, see(shown[0]), B, lists([''.join(g[0] for g in shown)], 'A'), UP, A, see('Zelda'), DOWN, see('Homebrew One')], colour, HELD)
        # the stock browser, once it is back, lists them all
        go(data, [*menu('EverDrive', colour), UP, see('Exit to stock OS'), A, see('Settings reset'), A, see('Battery'), A,
                  see(['Alleyway', 'Contra', 'Zelda']), lambda c: _same(bytes(c.mem[at:at + 2]), (0x10000 - OS_ENTRIES).to_bytes(2, 'little'))], colour)
    finally:
        ROM = whole


def sorting(colour):
    """A shelf comes out A to Z, and switching on reads it only once."""
    names = [f'{"ZQmKa"[i % 5]}ame {i * 37 % 60:02d}' for i in range(60)]
    class Counted(Shown):
        loads = 0

        def step(self, pc):
            if pc == SYM['count_sort'] and self.mem[0xbd08] == 4 and self.mem[0xbc86] == 3:
                self.loads += 1
            return super().step(pc)
    keys = []
    for name in sorted(names, key=str.upper)[:4]:
        keys += [see(name), RIGHT]
    c = Counted(ROM, Card(tree({'GB': {'Backups': names}})), [lambda c: _same(c.loads, 1), *keys], colour)
    assert c.run(MOUNT) and not c.r['e'], 'the card did not mount'
    c.sp = 0xdfff
    c.run(0xa000)
    assert not c.keys, f'{len(c.keys)} buttons were never asked for'


def cached(colour):
    """A Color keeps the last four art files in work RAM: a game just seen needs no art from the card."""
    games = [f'Game {i:02d}' for i in range(12)]
    card = tree({'GB': {'Backups': games}})
    files = {bytes.fromhex(name[:8]): data for folder in card['SYSTEM']['SLOT']['CARTS']['X7'].values() for name, data in folder.items()}
    at, held = [], []

    def look(c):
        at.append(len(c.reads))
        for slot in range(4):
            name = bytes(c.mem[0xffac + slot * 4:0xffb0 + slot * 4])
            data = files.get(name, files.get(name[::-1]))
            if data:
                kept = b''.join(c.wrams[2 + (n >> 3)][(n & 7) * 512:(n & 7) * 512 + 512] for n in range(slot * 12, slot * 12 + 11))
                assert kept[:len(data)] == data, f'the art kept in place {slot} is not the file'
                held.append(name)
    go(card, [look, RIGHT, look, LEFT, look, RIGHT, look], colour)
    if colour:
        assert len(set(held)) == 4, f'{len(set(held))} files kept'
        assert max(b - a for a, b in zip(at[1:], at[2:])) < 10, f'reads for each step: {[b - a for a, b in zip(at, at[1:])]}'
    else:
        assert not held, 'an original Game Boy has no memory for this'


class Spread(Card):
    """A card with several sectors to a cluster, as real ones have."""
    def __init__(self, tree, each):
        self.each = each
        super().__init__(tree)
        self.sectors[0] = self.sectors[0][:13] + bytes([each]) + self.sectors[0][14:]

    def alloc(self, data):
        size = 512 * self.each
        first = self.next
        parts = [data[i:i + size] for i in range(0, len(data), size)] or [b'']
        for i, part in enumerate(parts):
            self.fat[self.next] = self.next + 1 if i + 1 < len(parts) else 0x0fffffff
            self.put(self.next, part.ljust(size, b'\0'))
            self.next += 1
        return first

    def put(self, cluster, data):
        at = self.RESERVED + 2 * self.FATSZ + (cluster - 2) * self.each
        for i in range(0, len(data), 512):
            self.sectors[at + i // 512] = data[i:i + 512].ljust(512, b'\0')

    def directory(self, tree, parent):
        size = 64 + sum(32 * (2 + len(n) // 13) for n in tree)
        me = self.alloc(bytes(size))
        data = b''
        if me != 2:
            data += self.entry(b'.          ', 0x10, me, 0)
            data += self.entry(b'..         ', 0x10, parent if parent != 2 else 0, 0)
        for n, (name, value) in enumerate(tree.items(), 1):
            folder = isinstance(value, dict)
            data += self.names(name, n, 0x10 if folder else 0x20, self.directory(value, me) if folder else self.alloc(value), 0 if folder else len(value))
        self.put(me, data.ljust(size, b'\0'))
        return me


def art_files(colour):
    """Art is found by reading its folders: with one sector to a cluster or eight, in folders longer than one,
    past other files, and when it, its digit's folder or all of them are missing."""
    opened, bad = [], []

    class Opening(Shown):
        def step(self, pc):
            if self.mem[0xbd08] == 7 and pc == SYM['find_art_file']:
                opened.append(bytes(self.mem[0xffbc:0xffc0])[::-1])
            if self.mem[0xbd08] == 4 and pc == SYM['art_bad']:
                bad.append(bytes(self.mem[0xffbc:0xffc0])[::-1])
            return super().step(pc)

    def play(card, there):
        opened.clear(), bad.clear()
        names = list(there)
        c = Opening(ROM, card, [k for name in names for k in (see(name), RIGHT)][:-1], colour)
        assert c.run(MOUNT) and not c.r['e'], 'the card did not mount'
        c.sp = 0xdfff
        c.run(0xa000)
        assert not c.keys and not c.dropped, f'{len(c.keys)} buttons left, lost writes at {c.dropped}'
        for name, is_there in there.items():
            code = bytes.fromhex(gbc_art.file_name(name)[:8])
            assert code in opened, f'{name}: never looked for'
            _same((name, code not in bad), (name, is_there))
    games = [f'Game {i:03d}' for i in range(5)]
    first = [gbc_art.file_name(name) for name in games]
    for each in (1, 8):
        data = tree({'GB': {'Backups': games}})
        x7 = data['SYSTEM']['SLOT']['CARTS']['X7']
        for digit in x7:                                    # others before and after ours: 140 are over 8 sectors
            others = {f'{digit}{n:07X}.ART': b'' for n in range(each * 17 + 4)}
            x7[digit] = {**others, **x7[digit], f'{digit}FFFFFFF.ART': b''}
        del x7[first[3][0]][first[3]]
        play(Spread(data, each), {name: name != games[3] for name in games})
    data = tree({'GB': {'Backups': games}})
    del data['SYSTEM']['SLOT']['CARTS']['X7'][first[1][0]]
    play(Card(data), {name: file[0] != first[1][0] for name, file in zip(games, first)})
    data = tree({'GB': {'Backups': games[:2]}})
    del data['SYSTEM']['SLOT']['CARTS']
    play(Card(data), {name: False for name in games[:2]})


def shelf_back(colour):
    """A shelf come back to is not sorted again on Color, and it is still the right one: after versions, our menus,
    a shelf with as many games, and the box viewer, which uses the same memory."""
    one = [f'Game {i * 7 % 20:02d}' for i in range(20)]
    two = [f'Other {i * 7 % 20:02d}' for i in range(20)]
    card = Card(tree({'GB': {'Backups': one, 'Extras': two}}, versions={'Game 01': ['Alpha', 'Beta']}))
    sorts = []

    class Counted(Shown):
        def step(self, pc):
            if pc == SYM['order'] and self.mem[0xbd08] == 4 and self.mem[0xbc86] == 3:
                sorts.append(pc)
            return super().step(pc)

    def named(at):
        """The long name of the entry with this id."""
        out = b''                               # it is that of the first of its parts, which is the end of the name
        while True:
            e = card.sectors[at >> 4][(at & 15) * 32:(at & 15) * 32 + 32]
            assert e[11] == 0x0f, 'not a long name'
            out = e[1:11] + e[14:26] + e[28:32] + out
            at += 1
            if e[0] & 0x3f == 1:
                return out.decode('utf-16le').split('\0')[0]

    def shown(names, times):
        def check(c):
            _same([named(int.from_bytes(c.mem[at:at + 4], 'little')) for at in range(0xc6f3, 0xc6f3 + len(names) * 4, 4)], sorted(names))
            bits = c.mem[SYM['initials']:SYM['initials'] + 4]
            _same([chr(64 + n) for n in range(28) if bits[n >> 3] >> (n & 7) & 1], [names[0][0]])
            if colour:
                _same(len(sorts), times)
        return check
    keys = [see('Game 00'), shown(one, 1), RIGHT, see('Game 01'), A, see('Original'), B, see('Game 01'), shown(one, 1),
            SELECT, B, see('Game 01'), shown(one, 1), START, B, see('Game 01'), shown(one, 1),
            DOWN, see('Other 00'), shown(two, 2), UP, see('Game 00'), shown(one, 3),
            lambda c: c.write(0xfffd, 0), SELECT, B, see('Game 00'), shown(one, 4)]     # as the viewers leave it
    c = Counted(ROM, card, keys, colour)
    assert c.run(MOUNT) and not c.r['e'], 'the card did not mount'
    c.sp = 0xdfff
    c.run(0xa000)
    assert not c.keys, f'{len(c.keys)} buttons were never asked for'
    assert not c.dropped, f'lost writes at {c.dropped}'


def hurried(colour):
    """A button that is down stops the rest of a side game's art going to the cache, unless it is that way.
    What is kept of it then never passes for the whole file."""
    games = [f'Game {i:02d}' for i in range(12)]
    card = tree({'GB': {'Backups': games}})
    files = {bytes.fromhex(name[:8])[::-1]: data for folder in card['SYSTEM']['SLOT']['CARTS']['X7'].values() for name, data in folder.items()}
    for held, kept in ((0, True), (RIGHT, True), (LEFT, False), (DOWN, False), (B, False)):
        class Held(Shown):
            down = 0

            def read(self, a):
                if a == 0xff00 and self.down:
                    return 0xff ^ (self.down >> 4 if self.sel == 0x20 else self.down & 15)
                return super().read(a)

            def step(self, pc):                     # only while the art is read
                if pc == SYM['rest'] and self.mem[0xbd08] == 7:
                    self.down = held
                if pc == SYM['side_up']:
                    self.down = 0
                return super().step(pc)
        found = []

        def look(c):
            found.append({bytes(c.mem[at:at + 4]) for at in range(0xffac, 0xffbc, 4)} & set(files))
            for place in range(4):
                name = bytes(c.mem[0xffac + place * 4:0xffb0 + place * 4])
                if name in files:
                    whole = b''.join(c.wrams[2 + (n >> 3)][(n & 7) * 512:(n & 7) * 512 + 512] for n in range(place * 12, place * 12 + 11))
                    assert whole[:len(files[name])] == files[name], 'part of a file passes for all of it'
        c = Held(ROM, Card(card), [RIGHT, RIGHT, look, RIGHT, see('Game 03'), colours(CART, 3)], colour)
        assert c.run(MOUNT) and not c.r['e'], 'the card did not mount'
        c.sp = 0xdfff
        c.run(0xa000)
        assert not c.keys and not c.dropped, f'{len(c.keys)} buttons left, lost writes at {c.dropped}'
        coming = bytes.fromhex(gbc_art.file_name('Game 03')[:8])[::-1]
        _same((held, coming in found[0]), (held, kept and colour))


def ring(colour):
    """The ring's dots stay whole while it turns, and a wait of over 255 reads does not stop it."""
    dots = b''.join(bytes([b & low, b & high]) for low, high in ((255, 0), (0, 255), (255, 255))
                    for b in bytes.fromhex('00183c7e7e3c1800'))

    class Turning(Shown):
        turns = 0

        def step(self, pc):
            if pc == SYM['ring'] and self.mem[0xbd08] == 9:
                self.turns += 1
                _same(bytes(self.vram[1][0x7d0:0x800] if colour else self.vram[0][0x1b0:0x1e0]), dots)
                assert self.mem[0xd690], 'the ring stopped'
                if self.mem[0xd690] == 2:
                    self.mem[0xd690] = 250          # as if it had been turning for a long time
            return super().step(pc)
    c = Turning(ROM, Card(tree(SHELF)), [DOWN, RIGHT, UP], colour)
    assert c.run(MOUNT) and not c.r['e'], 'the card did not mount'
    c.sp = 0xdfff
    c.run(0xa000)
    assert c.turns > 20, f'only {c.turns} turns'


def box_ring(colour):
    """The ring turns while the box's files are read and on the way back to the shelf, and is gone at both ends."""
    sizes = dict(F=(280, 280), R=(48, 280), B=(280, 280), L=(48, 280), T=(280, 48), U=(280, 48))
    faces = {k: drawing(*size, n) for n, (k, size) in enumerate(sizes.items())}
    kind, make = ('SCREEN', make_x7_box.encode) if colour else ('SHADES', make_x7_box.encode_grey)
    made = {f'{kind}FZ.BIN': make(drawing(160, 144, 0))[0]}
    made.update({'TURNDATA.BIN': make_x7_box.turn_data(faces)} if colour else {'TURNGREY.BIN': make_x7_box.turn_grey(faces)})
    turns, lit, stage, looks, step, done = {'in': 0, 'out': 0}, {'in': 0, 'out': 0}, [None], [], Shown.step, Shown.frame_done
    dim = bytes.fromhex('0000ff7f94520821')

    def watch(self, pc):
        bank = self.mem[0xbd08]
        if bank == 8 and pc == SYM['load_turn']:
            stage[0] = 'in'
        if bank == 8 and pc == SYM['wait_press']:
            _same(self.mem[0xd690], 0)
            stage[0], self.pad = None, [0]
        if bank == 8 and pc == SYM['pressed']:
            self.pad = [PAD['B']]
        if bank == 8 and pc == SYM['view_exit']:
            stage[0], self.pad = 'out', [0]
        if bank == 9 and pc == SYM['ring'] and stage[0]:
            turns[stage[0]] += 1
        return step(self, pc)

    def frame(self):
        done(self)
        if stage[0] and self.last[60]:          # the menu's map, in the ring's colours
            lit[stage[0]] += not self.last[60][0] & 8 and self.last[60][5][16:24] == dim

    def look(c):
        stage[0] = None
        looks.append(c.picture().tobytes())
    Shown.step, Shown.frame_done = watch, frame
    data = tree(SHELF)
    data['SYSTEM']['SLOT']['BOXES'] = boxes(made)
    try:
        go(data, [look, SELECT] + [DOWN] * 4 + [A, look], colour, [0], 0)
    finally:
        Shown.step, Shown.frame_done = step, done
    assert turns['in'] > 20 and turns['out'] > 5, turns
    assert not colour or lit['in'] > 20 and lit['out'] > 5, lit
    assert looks[0] == looks[1], 'the shelf looks different afterwards'


def holding(colour):
    """Select held for a second opens a menu: the game on or off the favourites, and the list of them."""
    held = [4] * 60
    card = Card(tree(SHELF, {'Zelda': ['Rev A']}))
    adds, removes = see(['Favourites', 'Add to favourites', 'Go to Favourites'], 'Remove'), see(['Favourites', 'Remove favourite', 'Go to Favourites'], 'Add to')
    go(card, [see('Tetris'), SELECT, adds, B, see('Tetris'), SELECT, adds, DOWN, A, see('None yet'), B, see('Tetris'),
              RIGHT, SELECT, adds, A, see('Wario Land'), SELECT, removes, B, RIGHT, SELECT, adds, B, see('Zelda')], colour, held * 5)
    # it is on the card; and among a game's versions it is the game that is meant
    go(card, [SELECT, adds, DOWN, A, see(['Favourites', 'Wario Land'], 'Zelda'), A, see('Wario Land'), SELECT, removes, A, see('Wario Land'),
              RIGHT, A, see('Original'), SELECT, adds, A, B, see('Zelda'), SELECT, removes, DOWN, A, see('Zelda', 'Wario Land'), B, see('Zelda')], colour, held * 4)


def held_or_not(colour):
    """Let go sooner Select is a tap; and held with no game to add, or without the menu's file."""
    go(tree(SHELF), [SELECT, see(['Game Menu', 'Favourite'], 'Go to')], colour, [4] * 59 + [0])
    go(tree({'GB': {'Backups': []}}), [SELECT, see(['Favourites', 'Go to Favourites'], 'Add to'), A, see('None yet')], colour, [4] * 60)
    data = tree(SHELF)
    del data['GBCSYS']['AMOLEOOS.BIN']
    go(data, [SELECT, see('Tetris', 'Favourites')], colour, [4] * 60)        # the list is in that file too


def loading(colour):
    """The ring is clear of the words on the loading screen, also of a long name, and so on an SGB."""
    long = 'The Quite Extraordinarily Long Adventures of Somebody'
    for sgb in (False, True)[:1 if colour else 2]:
        for game in ('Wario Land', long):
            c = game_started(colour, sgb=sgb, first=(see(game[:12]), A), shelf={'GB': {'A': [game]}}, loading=True)
            _same(' '.join(line.strip() for line in c.text() if line.strip()), 'Loading... ' + game)
            assert c.run(0x09cc)
            screen = lambda: [bytes(c.vram[0][0x1800 + n * 32:][:20]) for n in range(18)]      # not the buffer: an SGB's differs
            before = screen()
            rows = [n for n, line in enumerate(c.text()) if line.strip()]
            c.mem[0xd690] = 1
            for _ in range(8):
                c.r['c'] = 1
                assert c.run(SYM['far9'])
            after = screen()
            ring = [n for n in range(18) if after[n] != before[n]]
            _same(ring, list(range(ring[0], ring[0] + 4)))
            assert rows[0] < ring[0] and ring[-1] < rows[1], f'words on {rows}, the ring on {ring}'


def starting(colour):
    """A starts the game: the cartridge goes, and the loading screen names it."""
    class Loaded(Exception):
        pass
    step = Shown.step
    seen, films = [], []

    def film(c):
        c.film = []
        films.append((c.picture(), c.film))

    def watch(self, pc):
        if pc == 0x09cc and any('Loading' in line for line in self.text()):
            seen.append([line for line in self.text() if line])
            if len(seen) > 1:
                raise Loaded
        return step(self, pc)
    Shown.step = watch
    try:
        go(tree(SHELF, None, {'Wario Land': ((2,), '3DS', ('link',))}), [RIGHT, film, A], colour)
    except Loaded:
        pass
    finally:
        Shown.step = step
    assert seen and 'Wario Land' in seen[-1], seen
    from PIL import ImageChops
    still, frames = films[0]
    down = 0
    for n, now in enumerate(frames):            # the same cartridge all the way down, into a console that stays put
        if len(now.crop((40, 8, 120, 104)).getcolors()) == 1 or down >= 90:      # the ring may be up by now
            break
        lower = next((d for d in range(down, 96) if not ImageChops.difference(now.crop((40, 8 + d, 120, min(104, 96 + d))), still.crop((40, 8, 120, min(96, 104 - d)))).getbbox()), None)
        assert lower is not None, f'frame {n}: not the cartridge, {down} lines down or more'
        assert not ImageChops.difference(now.crop((0, 120, 160, 144)), still.crop((0, 120, 160, 144))).getbbox(), f'frame {n}: the console changed'
        assert not lower or len(now.crop((40, 96 + lower, 120, 104)).getcolors() if lower < 8 else [1]) == 1, f'frame {n}: the icons are still there'
        down = lower
    assert down > 70, f'only went {down} lines down'


def rising(colour):
    """After switching on, the last game's cartridge comes up, and then its icons."""
    data = tree(SHELF, None, {'Wario Land': ((2,), '3DS', ('link',))}, registry=True)
    data['GBCSYS'].update({'favourites.bin': bytes(512), 'recentlist.bin': bytes(1024)})
    found = []

    def here(c):
        at = 0xc6f3 + c.mem[0xbc84] * 4
        found.append((bytes(c.mem[0xbca0:0xbcac]) + bytes(c.mem[at:at + 4]), c.picture()))
    go(Card(data), [RIGHT, see('Wario Land'), here], colour)
    data['GBCSYS']['recentlist.bin'] = (bytes(0xc8) + b'\x5a\xa5' + found[0][0]).ljust(1024, b'\0')
    frames, inside = [], Shown.step

    def step(self, pc):
        if self.mem[0xff86] and self.film is None:      # from when it is known to come up
            self.film = frames
        return inside(self, pc)
    Shown.step = step
    try:
        go(Card(data), [see('Wario Land'), lambda c: frames.append(c.picture())], colour)
    finally:
        Shown.step = inside
    still, cart = found[0][1], (40, 8, 120, 104)
    _same(frames[-1].crop(cart).tobytes(), still.crop(cart).tobytes())
    from PIL import ImageChops
    ups, blank = [], still.getpixel((36, 100))
    for now in frames:
        up = next((d for d in range(0, 96, 6) if not ImageChops.difference(now.crop((40, 8 + d, 120, min(104, 96 + d))), still.crop((40, 8, 120, min(96, 104 - d)))).getbbox()), None)
        if up is not None:
            ups.append(up)
            assert up not in range(1, 8) or set(now.crop((40, 96 + up, 120, 104)).getdata()) == {blank}, f'its icons are there {up} lines too soon'
    assert ups == sorted(ups, reverse=True) and len(set(ups)) > 12, f'it came up by way of {ups}'


def lettered(c):
    """Every letter of the OS's text is there, white on black below the heading on a Color, and nothing else is."""
    im = c.picture()
    paper, ink = ((0, 0, 0), (255, 255, 255)) if c.colour or c.mem[0xff47] == 0x23 else ((255, 255, 255), (0, 0, 0))
    for y in range(3, 18):
        for x in range(20):
            letter = chr(c.mem[0xc145 + y * 20 + x])
            found = {colour for _, colour in im.crop((x * 8, y * 8, x * 8 + 8, y * 8 + 8)).getcolors()}
            assert found == ({paper} if letter == ' ' else {paper, ink}), f'{letter!r} at {x}, {y} is {found}'
    heading = len(im.crop((0, 0, 160, 24)).getcolors())
    assert heading == 2, f'{heading} colours in the heading'


def messages(colour):
    """From power on, with anything in memory: the OS's warnings of no settings and a flat battery are
    whole, and then the shelf is as ever. A message after a shelf is whole too."""
    import random
    usual = []
    go(tree(SHELF), [lambda c: usual.append(c.picture())], colour)
    for seed in range(3):
        c = Shown(ROM, Card(tree(SHELF)), [], colour)
        noise = random.Random(seed)
        for at in (*range(0xc000, 0xde00), *range(0xff80, 0xffff)):
            c.mem[at] = noise.randrange(256)
        for at in range(0xbfe0, 0xbff0):        # what the clock's memory should hold is 0 to 15
            c.mem[at] = 0xff
        c.mem[0xd7d6] = 0xff
        after = []

        c.pad = []
        c.keys = [see(['WARNING', 'Settings reset', 'Press any key']), lettered, A,
                  see(['WARNING', 'Battery has run dry', 'Press any key']), lettered, A, see('Tetris'), lambda c: after.append(c.picture())]
        c.sp = 0xdfff
        c.run(0x0a43)
        assert not c.keys, f'{len(c.keys)} buttons were never asked for'
        _same(after[0].tobytes() == usual[0].tobytes(), True)
    c = go(tree(SHELF), [], colour)
    c.sp = 0xdfff
    c.run(SYM['take_down'])                     # as when a game is picked: the cartridge goes, and the ring is up
    c.sp, c.keys = 0xdffe, [see(['ERROR:D4', 'disk write error']), lettered]
    c.mem[c.sp] = 0xd4
    c.run(0x1dfc)
    assert not c.keys


def in_game(colour):
    """The cartridge's button opens the OS's menu over a game, which has the same wait and line picker as the shelf.
    Memory holds the game's data then, whatever that is: the menu must look and work as the stock one, and leave high memory alone."""
    import random
    marks = {0xffde: 0, 0xd500: 0x53, 0xd43c: 0x5a, FLASH + 2: 0, 0xffa7: 0, 0xfff2: 0}       # what our code looks at

    def play(image, seed):
        c, r = Console(image, Card({}), [], colour), random.Random(seed)
        full = r.choice((0, .1, .5, 1))
        for a in (*range(0xc000, 0xe000), *range(0xff80, 0xffff)):
            c.mem[a] = r.randrange(256) if r.random() < full else 0
        for a, v in marks.items():
            if r.random() < .5:
                c.mem[a] = v
        c.tick, c.mem[0xff40], c.mem[0x01f3], c.sp = 1, 0, int(colour), 0xdf00      # a game's own speed
        kept, looks, seen, pc = bytes(c.mem[0xff80:0xffff]), 0, [], 0x06a6          # the game has been put away
        while looks < 24:
            if pc == 0x1fdb:            # about to read the pad: Down, Down, Up
                looks += 1
                press, part = divmod(looks - 6, 6)
                c.pad = [(DOWN, DOWN, UP)[press] if 0 <= press < 3 and part < 2 else 0]
                if part == 5 and press >= 0:
                    seen.append((c.text(), c.picture().tobytes()))
            pc = c.step(pc)
            assert c.frames < 100, f'the menu hangs at {pc:04x}'
        assert bytes(c.mem[0xff80:0xffff]) == kept, "the game's high memory is written over"
        assert not c.mem[0xffff], 'interrupts are on'
        return seen
    stock = play(STOCK, 0)
    assert len(stock) == 3 and stock[0] != stock[1] != stock[2], 'the stock menu does not move'
    for seed in range(12):
        assert play(ROM, seed) == stock, f'not as the stock menu, with memory {seed}'
def back_to_menu(colour):
    """"Back to menu" over a game restarts the console, but the cartridge keeps its memory: the OS runs again as the
    game's launch left it. The shelf must be the one that switching on brings, settings and all."""
    import random

    def start(before, seed):
        seen, take = [], lambda c: seen.append((c.text(), c.picture().tobytes(), c.mem[0xc135], bytes(c.mem[0xc136:0xc139])))
        c, noise = Shown(ROM, Card(tree(SHELF)), [A, take, RIGHT, take, LEFT, take], colour), random.Random(seed)     # A: no settings of the OS's
        if before:
            c.mem[:0x8000], c.mem[0xa000:0xbd00], c.mem[0xbd08] = before.mem[:0x8000], before.mem[0xa000:0xbd00], before.mem[0xbd08]
            c.banks = {n: bytearray(b) for n, b in before.banks.items()}
            assert c.mem[0xbd08] == 4 and c.mem[0xbc8f] == 0, 'the browser was not left to go on'
            c.mem[0xbc86], c.mem[0xbc9a], c.mem[0x01f0] = 4, 4, 1       # in the game's folder, its launch menu gone, a game started
        for at in (*range(0xc000, 0xde00), *range(0xff80, 0xffff)):
            c.mem[at] = noise.randrange(256)
        c.mem[0xbfe0:0xbff0], c.mem[0xd7d6], c.pad, c.sp = bytes(range(16)), 0xff, [], 0xdfff
        c.run(0x0a43)
        assert not c.keys, f'{len(c.keys)} buttons were never asked for'
        return seen, c
    usual, c = start(None, 0)
    for seed in range(1, 4):
        seen, c = start(c, seed)
        for n, (was, now) in enumerate(zip(usual, seen)):
            _same(now[2:], was[2:])
            _same(now[0], was[0])
            assert now[1] == was[1], f'picture {n} is not the same'


def recent_games(colour):
    """The OS's list of recent games, which it reads and adds to at every launch. It is as it was, and our code beside it
    in part 8 is too: that is still there after "Back to menu", which doesn't load the OS again."""
    names = [f'Recent game {n:02}.gb' for n in range(14)]
    entries = [(name.encode() + bytes(1)).ljust(224, bytes([n + 1])) + (4096 + n).to_bytes(4, 'little') + bytes([n]) for n, name in enumerate(names)]
    at, size = patch_screen.RECENT, 11 * 229
    # what our code looks for in every frame of a wait, where the last two games are: line colours, a picture to show
    entries = [entry[:106] + b'\x53' + entry[107:139] + b'\x5a' + entry[140:] for entry in entries]
    assert at + 10 * 229 + 106 == 0xd500 and at + 9 * 229 + 139 == 0xd43c
    launched = []

    def part8(c, what, entry, keys):
        """As the ROM calls part 8: 1 the list on the screen, 2 a launched game to add."""
        kept, c.keys, settings, part = c.keys, keys, c.mem[SETTINGS], c.mem[0xbd08]
        assert settings, 'our code is not running'
        sp, regs = c.sp, dict(c.r)
        c.sp -= 300
        where = c.sp + 8
        c.mem[where:where + 229] = entry
        c.mem[where - 4:where - 1] = bytes([what]) + where.to_bytes(2, 'little')
        c.push(where - 4)
        c.sp -= 1
        c.mem[c.sp] = 8
        assert c.run(0x048f, 0xfff4), 'the list was not left'
        assert not c.keys, f'{len(c.keys)} buttons were never asked for'
        _same(c.mem[0xbd08], part)
        _same((c.mem[SETTINGS], c.mem[0xd500], c.mem[0xd43c]), (settings, 0, 0))
        error, c.keys, c.sp, c.r = c.r['e'], kept, sp, regs
        return error

    def code(c):
        parts = {**{n: c.image[n * 0x2000:n * 0x2000 + 0x1d00] for n in range(4, 10)}, **c.banks, c.mem[0xbd08]: c.mem[0xa000:0xbd00]}
        return [bytes(parts[n][:0x1c00]) for n in range(4, 10)]

    def step(self, pc):
        if pc == 0x1784 and self.mem[0xbd08] == 8:
            self.mem[at:0xd690] = b'\xff' * (0xd690 - at)      # a big folder of saves, listed before the game is read
            entry = self.word(self.sp + 2)
            launched.append((bytes(self.mem[entry:entry + 229]), self.mem[self.sp + 4], self.mem[SETTINGS]))
            self.r['e'] = 0
            return self.pop()
        if pc == 0x1959 and self.mem[0xbd08] == 8:              # and then it starts
            launched.append('started')
            self.r['e'] = 0
            return self.pop()
        return usual(self, pc)

    def check(c):
        before = code(c)
        for entry in entries:
            _same(part8(c, 2, entry, []), 0)
        want = entries[:2:-1]                                   # the last 11, newest first
        held = lambda c: _same((bytes(c.mem[at:at + size]), c.mem[SETTINGS]), (b''.join(want), 0))
        rows = lambda c: _same([line[:17] for line in c.text() if line.startswith('Recent game')][:11], [name[:17] for name in names[:2:-1]])
        _same(part8(c, 1, bytes(229), [held, rows, B]), 0)
        for down in (0, 2, 10):
            _same(part8(c, 1, bytes(229), [held, rows, *[DOWN] * down, held, A]), 0)
            _same(launched, [(want[down], 0, c.mem[SETTINGS]), 'started'])
            launched.clear()
        assert code(c) == before, 'parts whose code changed: ' + str([n for n, (a, b) in enumerate(zip(code(c), before), 4) if a != b])

    card = tree(SHELF)
    card['GBCSYS']['recentlist.bin'] = bytes(4096)
    for data in (card, tree(SHELF)):                            # and with no list yet
        pictures = []
        look = lambda c: pictures.append(c.picture().tobytes())
        usual, Shown.step = Shown.step, step
        try:
            go(data, [look, *menu('EverDrive', colour), *[DOWN] * 5, see('Clock and tools'), A, see(['Main Menu', 'Recently Played']), check, DOWN, A,
                      see(['Recently Played', 'Recent game 13']), B, see('Main Menu'), B, see('Tetris'), look, RIGHT, LEFT, look], colour)
        finally:
            Shown.step = usual
        assert pictures[0] == pictures[1] == pictures[2], 'the shelf is not the same'


SCENARIOS = [shelf, rising, color_games, color_versions, lines_switch, walk, split, dot, scrolling, favourites, many_favourites, tags, stores, settings, menu_rows, everdrive, stock_os, menu_file, pinned, themes, consoles, start_help_1, start_help_2, select_help_1, select_help_2, select_help_plain, in_game, help_comes_and_goes, help_pages, fresh_card, viewers, about_game, manual, box, box_crossing, box_nearest, box_zoom, box_zoom_ends, box_pictures, crowd, limit,
             sorting, cached, art_files, shelf_back, hurried, ring, box_ring, holding, held_or_not, loading, starting, letter_list, letter_columns, letter_single, letters_missing, messages, in_game, back_to_menu, recent_games, about_pictures_end]
# the longest, which go first so that nothing long is left running alone at the end
SLOW = 'crowd', 'start_help_2', 'box', 'box_stepped', 'letter_list', 'smooth_plain', 'smooth_faces', 'box_zoom', 'box_zoom_ends', 'box_nearest', 'box_nearest_stepped', 'start_help_1', 'together', 'box_crossing', 'box_crossing_stepped', 'consoles', 'manual', 'select_help_2', 'sorting'


def turning_box(presses, code, before=(), after=None):
    """Each of `presses` in the box viewer, as what the pad says at each look, on a Color: for each of
    the machine's waits (side, angle, picture, what was filmed on the way there)."""
    sizes = dict(F=(280, 280), R=(48, 280), B=(280, 280), L=(48, 280), T=(280, 48), U=(280, 48))
    faces = {k: drawing(*size, n) for n, (k, size) in enumerate(sizes.items())}
    made = {'TURNDATA.BIN': make_x7_box.turn_data(faces), 'TURNFLAT.BIN': make_x7_box.turn_data(faces, 16),
            'SCREENFZ.BIN': make_x7_box.encode(drawing(160, 144, 0))[0]}      # without a front there is no line for the viewer
    seen, step, presses = [], Shown.step, list(presses) + [[PAD['B']]]

    def watch(self, pc):
        if self.mem[0xbd08] == 8 and pc == SYM['wait_press']:
            self.pad, self.due = [0], 2
        if self.mem[0xbd08] == 8 and pc == SYM['pressed'] and getattr(self, 'due', 0):
            self.due -= 1
            if not self.due:
                film, self.film = self.film, []
                seen.append((self.mem[0xd430], self.mem[0xd5b0], self.picture(), film, self.mem[0xd5b4] == 0x40))
                self.pad = list(presses.pop(0)) if presses else [0]
        return step(self, pc)
    Shown.step = watch
    data = tree(SHELF)
    data['SYSTEM']['SLOT']['BOXES'] = boxes(made, code)
    try:
        left_tilted = lambda c: c.mem.__setitem__(0xd5b6, 36)       # or whatever was there at power on
        go(data, [*before, left_tilted, SELECT, *[DOWN] * 4, A, see('Tetris'), *(after or [RIGHT, see('Wario Land')])], True, [0], 0)
    finally:
        Shown.step = step
    assert not presses, f'{len(presses)} were never pressed'
    return seen


def smooth(colour):
    """The box turns through pictures between the angles, at a good rate, each whole; holding goes on."""
    from PIL import ImageChops
    R, L = [PAD['R']], [PAD['L']]
    seen = turning_box([R, R * 4, L, [12], R, L], SPIN)
    _same([(face, angle) for face, angle, *_ in seen], [(0, 0), (0, 1), (0, 5), (0, 4), (0, 4), (0, 5), (0, 4)])
    assert all(run for *_, run in seen), 'it is not the file that turns it'
    for n, steps in ((1, 1), (2, 4), (3, 1), (5, 1), (6, 1)):
        film, kinds = seen[n][3], []
        for im in film:
            if not kinds or ImageChops.difference(im, kinds[-1]).getbbox():
                kinds.append(im)
        _same(len(kinds), 1 + 2 * steps)        # so none was half drawn, or changed while it was up
        same = [not ImageChops.difference(im, kinds[-1]).getbbox() for im in film].index(True)
        assert same <= 2 * steps * 4 + 3, f'{same} frames for {2 * steps} pictures'
    for a, b in ((3, 1), (6, 4)):               # and the same angle looks the same both ways
        if seen[a][:2] == seen[b][:2]:
            assert not ImageChops.difference(seen[a][2], seen[b][2]).getbbox(), f'{seen[a][:2]} is not the same again'


def smooth_faces(colour, start=()):
    """Face on, the smooth turn's box is the stepped one's, but for a pixel's rounding."""
    from PIL import ImageChops, ImageStat
    R = [PAD['R']]
    runs = [turning_box([*start, R * 7, R * 7], SPIN), turning_box([*start, *[R] * 14], b'')]
    ends = [{face: im for face, angle, im, *_ in run[len(start):] if angle == 0} for run in runs]
    _same([sorted(e) for e in ends], [[0, 1, 2]] * 2)
    for face in ends[0]:
        off = sum(ImageStat.Stat(ImageChops.difference(ends[0][face], ends[1][face])).mean) / 3
        assert off < 6, f'side {face} is {off:.1f} off'


def smooth_plain(colour):
    """The same with the line colours switched off (Select + Start)."""
    smooth_faces(colour, [[12]])


def smooth_file(colour):
    """A file from another build is not run: the box turns in steps."""
    checks = [n + 1 for n in range(60) if SPIN[n] == 0xfe]      # the two halves of the sum it looks for
    for spoilt in checks[-2:]:
        code = bytearray(SPIN)
        code[spoilt] ^= 1
        seen = turning_box([[PAD['R']]], bytes(code))
        _same([(face, angle, run) for face, angle, _, _, run in seen], [(0, 0, False), (0, 1, False)])


def together(colour):
    """The art cache, the Start menu, the Pocket, the help line and the smooth turn share memory: after each, the
    shelf looks as it did, and what the cache holds is still the art."""
    from PIL import ImageChops
    files = {bytes.fromhex(name[:8]): data for folder in tree(SHELF)['SYSTEM']['SLOT']['CARTS']['X7'].values() for name, data in folder.items()}
    seen, held = {}, []

    def look(c):
        name, now = c.text()[14].strip(), c.picture()
        first = seen.setdefault(name, now)
        assert first.tobytes() == now.tobytes(), f'{name} changed, in {ImageChops.difference(first, now).getbbox()}'
        for slot in range(4):
            hashed = bytes(c.mem[0xffac + slot * 4:0xffb0 + slot * 4])
            data = files.get(hashed, files.get(hashed[::-1]))
            if data:
                kept = b''.join(c.wrams[2 + (n >> 3)][(n & 7) * 512:(n & 7) * 512 + 512] for n in range(slot * 12, slot * 12 + 11))
                assert kept[:len(data)] == data, f'the art kept in place {slot} is not the file'
                held.append(hashed)
    around = [RIGHT, look, LEFT, look]
    pocket = [*menu('Appearance', colour), DOWN, *[RIGHT] * 5, see('Case' + 'Pocket Black'.rjust(14)), B, B]
    before = [*pocket, look, *around, *menu('Favourites', colour), B, B, look, *around, SELECT, says(help_text.SELECT[0]), B, look]
    after = [look, *around, *menu('Help', colour), B, B, look, *menu('EverDrive', colour), B, B, look, *around, DOWN, see('Extras'), UP, see('Backups'), look]
    turned = turning_box([[PAD['R']], [PAD['R']] * 3, [PAD['L']]], SPIN, before, after)
    assert all(run for *_, run in turned), 'it is not the file that turns it'
    assert len(seen) == 2 and held, (sorted(seen), len(held))


box_stepped, box_crossing_stepped, box_nearest_stepped = map(stepped, (box, box_crossing, box_nearest))
COLOR_ONLY = [box_stepped, box_crossing_stepped, box_nearest_stepped, smooth, smooth_faces, smooth_plain, smooth_file, together]
GREY_ONLY = [super_game_boy_color_only, super_game_boy_snes, super_game_boy_snes_pictures, super_game_boy, super_game_boy_paper, super_game_boy_kept, super_game_boy_shelf, super_game_boy_moves, super_game_boy_colours, super_game_boy_starts, super_game_boy_messages]
SCENARIOS += GREY_ONLY
SCENARIOS += COLOR_ONLY         # an original Game Boy never uses the file


def one(job):
    name, colour = job
    began = time.time()
    out, sys.stdout = sys.stdout, io.StringIO()
    try:
        rom()
        globals()[name](colour)
        wrong = None
    except Exception as e:                      # a report, whatever went wrong
        wrong = f'{type(e).__name__}: {e}'
    said, sys.stdout = sys.stdout.getvalue(), out
    return name, colour, wrong, time.time() - began, '\n'.join(line for line in said.splitlines() if line.startswith('    '))


if __name__ == '__main__':
    jobs = [(s.__name__, colour) for s in SCENARIOS if not sys.argv[1:] or s.__name__ in sys.argv[1:] for colour in (True, False)
            if s not in (GREY_ONLY if colour else COLOR_ONLY)]
    failed = 0
    with ProcessPoolExecutor(min(len(jobs), max(1, (os.cpu_count() or 2) * 3 // 4))) as pool:
        running = {job: pool.submit(one, job) for job in sorted(jobs, key=lambda job: SLOW.index(job[0]) if job[0] in SLOW else len(SLOW))}
        for name, colour, wrong, took, said in (running[job].result() for job in jobs):
            failed += bool(wrong)
            print(f'{"WRONG" if wrong else "OK   "} {name}, {"Color" if colour else "original Game Boy"}, {took:.0f} s{": " + wrong if wrong else ""}')
            if said:
                print(said)
    sys.exit(f'{failed} of {len(jobs)} went wrong' if failed else 0)
