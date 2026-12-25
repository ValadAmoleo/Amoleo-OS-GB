"""Build the patched X7 menu: out/GBCOS.BIN (stock v1.06) -> out/GBCOS-screen.BIN, and
out/AMOLEOOS.BIN, which goes beside it on the card (as GBCOS.BIN) in GBCSYS.

Run from a folder outside the repo. screen.asm goes in two places in the file
browser overlay: over the stock row-drawing loop, and in the blank space after it."""
import hashlib
import re
import sys
from pathlib import Path

import help_text
import sgb_art
import sgb_screen
import snes_part
from asm import assemble

sys.path.append(str(Path(__file__).parent / 'snes'))
import snes_file                     # noqa: E402

STOCK = 'c61824768584b01f7fabe290eccc5dd9e10d78c49cc948a9addba1fb86204635'
CHUNK = 0x8000                          # browser overlay, runs at A000
ROUTES = 0xbbfe                         # in parts 6 to 9: the address of the list of routines there
BANK8, BANK8_END = 0xa768, ROUTES       # blank in part 8 of the file, which also runs at A000
BANK8_AT = 8 * 0x2000 + BANK8 - 0xa000
LOOP, LOOP_END = 0xa6f8, 0xa871         # the stock row loop we replace
SPARE, SPARE_END = 0xb95d, 0xbc00       # blank in the file; variables start at BC00
KEYWAIT = 0xa0a0                        # `call $b81d` that waits for a button
ATTRS = 110
PENDING = 0xbc9a                        # a shelf change in progress
ENTER = 0xabbd                          # where A on a folder enters it
WIPES = 0xb765, 0xb7b8                  # `call $b6fd`, a blank screen, entering and leaving folders
SELECT = 0xa2e2
START = 0xa2ca                          # what Start runs
PICK = 0xaed5                           # the launch menu's `call $b81d` to pick a line
BACK = 0xa2b7                           # B: `call $b7ae`, up one folder
ROM, ROM_END = 0x73e1, 0x7d00           # blank in the OS's own ROM, mapped at all times
# more blank ends of parts, for the menu, looks and icons; the last number is memory each
# needs after its code (the favourites, the loading screen's title)
TAILS = 6, 7, 9                         # and from BC20, past the stock code's own variables there
# part 8's own variables end at BC19 and part 5's before BC40
LATER = (8, 0xbc20, 0xbd00), (5, 0xbb95, ROUTES), (5, 0xbc40, 0xbd00), (8, 0x6c69, 0x6d4c), (8, 0x3c40, 0x3d1c), (8, 0x6e6b, 0x6f48), (8, 0x6d8c, 0x6dca), (8, 0x2e9c, 0x2efa), (4, 0xb81e, 0xb8b5), (5, 0xba83, 0xbad3), (9, 0x05a0, 0x05b5), (8, 0x70fb, 0x7161), (5, 0x7038, 0x70fb), (5, 0xba56, 0xba83), (5, 0xbb13, 0xbb51), (5, 0x6f48, 0x6f8b), (4, 0x5729, 0x57a9), (8, 0x6e0e, 0x6e35), (8, 0x20c6, 0x20ef)
# those of parts 4 and 9 and the first of part 5 past the variables hold stock library routines that nothing calls: their SHA-256
UNUSED = {0xb81e: '1227a8dc587beb32fdc99eecfcfe19ecd9cad29b12ebb46e1c908f7e68a23a10', 0xba83: '4a85b5fcecc55d71d52a0da11ed519005baddba11d2b241c0668a3b635d8d755', 0x05a0: '7dacc216aa2fb05a51241202517d1f00b23dabed55e2e83da5b43ca70da052fc'}
# and so do these, routines too; the help line's words fill what its code leaves
UNUSED.update({
    0x7038: '33d80ba9525c89c47ee990f351ea98ee5db65e6aae818becb99b7954bdaf030e', 0x70fb: '617dfb5d1d1ec4877e4e8523decb0fd8caf4239bc2f8902d61b9949fd4b34c61', 0xba56: 'b7959be79cba3e00aa19d34e6ae6bf215362ad55b70dc779cc0efb8e2889857c',
    0x5729: '41c2214149a1d9b89948d4c3c0716e196dbfc22ee1b7594fa0f9a042147184f4', 0x6e0e: '62ee0fed13ea5a18f9c5f15113f5a70cb008ab1392edf74b0b3b55ca19094746',
    0xbb13: 'd51c88780845d7408990eda71acdc87aea1f2dded48308e2b450edf017adc24e', 0x6f48: 'c26edb6db6b626e7eb46c3bda8740daa3405fec248cb68c239014d7292c094ac',
    0x20c6: '79b393dcdbb3cb3e9c8cb64b4a3dd06ffa218c5f8a9638282dedda9e65b75de8',
})
# addresses in part 4 that other parts only hand on: it is mapped by the time they are used
FOR_PART_4 = 'picked', 'title_text', 'help_text', 'help_pairs'
HELP_ROOM = (4, 0xa8b6, 0xa9ba), (4, 0xb8db, 0xb91c)
HELP_UNUSED = (
    '4ca07f9643e31b46c065854f3d4fa451eab6d7f47b702c3b4b20b7d9ca1a2cb0',
    '8d949290873cc05634eeb35ee691c1533658bb715d23256d4de5915c55e8c799',
)
IN_GAME = 0x06ac                        # `jp $0a88`, the menu over a game, once the game is put away
PICKER = 0x6991                         # the stock line picker draws, `call $09cc`, and waits, `call $1fb5`
EXTRA = {6: (0xb30a, 512), 7: (0xb49d, 58), 9: (0xb663, 0)}
# where our settings are kept, and flags in high memory, which the OS does not use
FIXED = {'static': 0xc138}
FIXED.update(title=0xd5b3, help=0xd5b5, rows=0xd5b6, key=0xd5b7, now_at=0xd5b8)      # menu.asm's own
MENU, MENU_SIZE = 0xce00, 1536           # where the programs in the card's own file run, and room for each
# letters.asm's working memory, behind its code: the name being read is at d200, 233 bytes
LETTERS = {'shown': 0xd152, 'panel': 0xd1a6, 'under': 0xd2f0, 'under_attrs': 0xd34a}
MENU_PATH = 'GBCSYS/AMOLEOOS.BIN'
# spin.asm, in work RAM: its parts, where each runs and where its room ends. The first is read to D200
# and reads the rest to C800-CFFF. `go` and `ends` are at the start of the last.
SPIN = ('piece_start', 0xd200, 0xd400), ('piece_tables', 0xc8c0, 0xc900), ('piece_load', 0xc900, 0xca80), ('piece_turn', 0xca80, 0xd000)
FIXED.update(spin_go=0xca80, spin_ends=0xca83, offsets=0xca00, offsets_low=0x00, offsets_high=0xca, kinds=0xc9c0, kinds_low=0xc0, kinds_high=0xc9)
SPIN_PATH = 'SYSTEM/SLOT/BOXES/X7/TURNCODE.BIN'
WHERE = {}                              # label: (part, where in the file); `build` fills it in for `sgb_screen`
PART8 = set()                           # what is in part 8: `build` fills it in for `spin`
SNES = Path(__file__).parent / 'snes'
SNES_AT = 30                            # the sector its part starts at in the menu's file
SNES_RAM = {'head': 0xd370, 'head_words': 0xd378, 'words_end': 0xb6, 'link_now': 0xd3f8, 'button': 0xd3fa, 'part_was': 0xd3fb, 'sectors_on': 0xd3fc, 'view_path': 0xd330}
SNES_VIEW = SNES_AT + 12 + 3 + 42       # view_part.asm, behind its file: a part starts a multiple of 3 sectors in
SNES_PART = SNES_AT + 12                # and the one that goes on from it, behind the SNES's program
LAUNCH = 0xabc7                         # A on a file: `ld hl,$bc03`, then the launch menu


def off(address):
    return address if address < 0x8000 else CHUNK + address - 0xa000

SHELF_GAMES = 300                       # the most entries the browser reads of a folder
OS_ENTRIES = 1000                       # and the OS, of any other: 4 bytes each from c6f3
LISTING, LISTING_END = 0x344f, 0x347f   # the end of its loop that lists a folder
# Four stock routines pop their arguments and then move the stack back down over them. With
# the line interrupt on, that would lose the address they return to: these read in place.
UNSAFE = {
    0x05b5: ('e1e1d1010dbde8fa3eff021bfa0cbde68020f90a223e00bb20eeba20ebc9', """
    ld hl,sp+5              ; from the card: de bytes to hl
    ld d,[hl]
    dec hl
    ld e,[hl]
    dec hl
    ld a,[hl-]
    ld l,[hl]
    ld h,a
    ld bc,$bd0d
get_byte:
    ld a,$ff
    ld [bc],a
    dec de
get_wait:
    ld a,[$bd0c]
    and $80
    jr nz,get_wait
    ld a,[bc]
    ld [hl+],a
    ld a,d
    or e
    jr nz,get_byte
    ret
"""),
    0x05d3: ('e1e1d1010cbde8fa2aea0dbd0ae68020fb1d20f4c9', """
    ld hl,sp+4              ; to the card: e bytes from hl
    ld e,[hl]
    dec hl
    ld a,[hl-]
    ld l,[hl]
    ld h,a
put_byte:
    ld a,[hl+]
    ld [$bd0d],a
put_wait:
    ld a,[$bd0c]
    rla
    jr c,put_wait
    dec e
    jr nz,put_byte
    ret
"""),
    0x09ef: ('e1e1c1d1e8f82a02031b3e00bb20f7ba20f4c9', """
    ld hl,sp+7              ; copy de bytes from hl to bc
    ld d,[hl]
    dec hl
    ld e,[hl]
    dec hl
    ld b,[hl]
    dec hl
    ld c,[hl]
    dec hl
    ld a,[hl-]
    ld l,[hl]
    ld h,a
    jp copy_bytes
"""),
    0x0a02: ('e1e1c1e8ffd1e8f979221b3e00bb20f8ba20f5c9', """
    ld hl,sp+6              ; fill de bytes at hl with c
    ld a,[hl-]
    ld d,a
    ld a,[hl-]
    ld e,a
    ld a,[hl-]
    ld c,a
    ld a,[hl-]
    ld l,[hl]
    ld h,a
fill:
    ld a,c
    ld [hl+],a
    dec de
    ld a,d
    or e
    jr nz,fill
    ret
"""),
}
# The OS keeps the list of recent games in part 8 while it reads or adds to it, at every launch: 4 KB at AC00,
# where our code is. A power cycle put that right and Back to menu didn't. So it goes to work RAM, past the longest
# shelf (CBA3) and short of the card's state (D693). 11 games of 229 bytes are 5 sectors; the file stays at 8.
RECENT = 0xcba4
UNSAFE.update({
    0x10035: ('2100ac', f'    ld hl,${RECENT:04x}'),
    0x10067: ('cd7ba0', '    call recent_shown'),
    0x10078: ('e805c9', '    jp recent_over'),
    0x1014d: ('210800', '    ld hl,5                 ; sectors to show'),
    0x10560: ('210010', '    ld hl,$0a00             ; a new list: bytes to clear'),
    0x10670: ('210700', '    ld hl,5                 ; sectors to move up by a game'),
    # A on one: the launch opens the last game's save first, which can list a big folder over the list, so it
    # gets a copy on the stack, where opening the file had its entry
    0x10374: ('2116bc2a5e21f5003922732b5e23561a2b22131a770600cb21cb102100bc094d4459501a4f131a47aff533c521f800392a666fcd67a7e8037b', """
    ld b,0
    sla c
    ld hl,$bc00
    add hl,bc
    ld c,[hl]
    inc hl
    ld b,[hl]
    ld hl,229
    push hl
    ld hl,sp+3
    push hl
    push bc
    call $09ef
    add sp,6
    ld a,[$bc1a]            ; the launch saves the settings
    ld [$c135],a
    ld a,[$c030]            ; one of these has no choice of its own for in-game features
    ldh [$ec],a
    ld hl,sp+1
    xor a
    push af
    inc sp
    push hl
    call $1784
    add sp,3
    jp $a3ac
"""),
})

# The stock routine for a message that waits for a button, with its number on the stack, takes
# twice the room it needs.
MESSAGE, MESSAGE_END = 0x1dfc, 0x1e30
MESSAGES = """
message:
    ld c,17
    call far6
    ld hl,sp+2              ; what part 6 is asked: 2, two bytes it does not read, where the number is
    push hl
    add sp,-3
    ld hl,sp+0
    ld [hl],2
    push hl
    ld a,6
    push af
    inc sp
    call $048f
    add sp,8
    ld c,18
    jp far6
starting_message:
    ld hl,sp+2
    ld a,[hl]
    push af
    inc sp
    call message
    inc sp
    call start_screen       ; the ring turns again
    jp $09cc
"""


def build(stock: bytes):
    assert hashlib.sha256(stock).hexdigest() == STOCK, 'not the stock v1.06 menu'
    source = (Path(__file__).parent / 'screen.asm').read_text(encoding='utf-8')
    parts = re.split(r'^piece\d+:$', source, flags=re.M)
    # where each piece goes and where that space ends: the row loop, the blank space, and
    # the two page up/down routines that shelves replace, and blank space after the variables
    places = [(LOOP, LOOP_END), (SPARE, SPARE_END), (0xa1a6, 0xa20b), (0xa212, 0xa297), (0xbcc0, 0xbd00), (ROM, ROM_END), (0x0150, 0x01f0), (0x0067, 0x0100), (0x0048, 0x0066), (0xa0e2, 0xa13b), (0xa145, 0xa191), (0xa56a, 0xa613), (BANK8, BANK8_END - 57)]
    places += [(start, ROUTES - after) for start, after in EXTRA.values()]
    places += [(0xbc20, 0xbd00)] * len(TAILS)
    places += [(start, end) for _, start, end in LATER]
    symbols = {name: LOOP for name in re.findall(r'^(\w+):', source, flags=re.M)}
    symbols.update(FIXED)
    symbols.update(favs_end_high=0, favs_end_low=0)
    pairs, words, _ = help_text.pack()
    symbols.update(help_pairs=HELP_ROOM[0][1], help_text=HELP_ROOM[0][1] + len(pairs))
    # The pieces call into each other, so assemble until the addresses settle.
    before = None
    while symbols != before:
        before = dict(symbols)
        code = []
        for part, (origin, limit) in zip(parts, places):
            blob, labels = assemble(part, origin, symbols)
            symbols.update(labels)
            code.append((origin, blob, limit))
        end = symbols['favs'] + 512
        symbols.update(favs_end_high=end >> 8, favs_end_low=end & 0xff)

    # these parts take part 4's place, so their code can only call ROM and itself
    number_of = [4] * 12 + [8, *EXTRA, *TAILS, *(number for number, _, _ in LATER)]
    for n, part in enumerate(parts[12:], 12):
        own = {name for other, number in zip(parts, number_of) if number == number_of[n] for name in re.findall(r'^(\w+):', other, flags=re.M)}
        for target in re.findall(r'^\s+(?:call|jp|jr)\s+(?:n?[zc],)?([a-z_]\w*)', part, flags=re.M):
            assert target in own or target in ('hl', 'c', 'z', 'nc', 'nz') or symbols[target] < 0x8000 or 0xc000 <= symbols[target] < 0xe000, f'{target} is not mapped when it is called'
        for target in re.findall(r'^\s+ld\s+(?:hl|de|bc),([a-z_]\w*)|^\s+ld\s+(?:a,)?\[([a-z_]\w*)', part, flags=re.M):
            target = target[0] or target[1]
            assert target in own or target in ('hl', 'de', 'bc', 'sp', *FOR_PART_4) or not 0xa000 <= symbols[target] < 0xc000, f'{target} is not mapped where it is used'
    # and ROM code, only itself or part 4 (which is mapped for it)
    names = [set(re.findall(r'^(\w+):', part, flags=re.M)) for part in parts]
    for n, part in enumerate(parts[:12]):
        for target in re.findall(r'^\s+(?:call|jp|jr)\s+(?:n?[zc],)?([a-z_]\w*)', part, flags=re.M):
            assert not any(target in outside for outside, number in zip(names[12:], number_of[12:]) if number != 4), f'{target} is not mapped when it is called'
    WHERE.clear()
    for own, number, (origin, _, _) in zip(names, number_of, code):
        base = 0 if origin < 0x8000 else number * 0x2000 - 0xa000
        WHERE.update({name: (4 if origin < 0x8000 else number, symbols[name] + base) for name in own})
    PART8.clear()
    PART8.update(*(own for own, number in zip(names, number_of) if number == 8))
    d = bytearray(stock)
    fits = all(origin + len(blob) + (ATTRS if n == 2 else 0) <= limit for n, (origin, blob, limit) in enumerate(code, 1))
    assert set(d[off(SPARE):off(SPARE_END)]) == {0xff}, 'spare area is not blank'
    assert d[off(0xa1a3):off(0xa1a6)] == bytes.fromhex('ca0ba2')       # around page down
    assert d[off(0xa20f):off(0xa212)] == bytes.fromhex('ca97a2')       # around page up
    for n, (origin, blob, limit) in enumerate(code, 1):
        # attrs is the last thing in the art code: its 110 bytes must stay free after it
        need = len(blob) + (ATTRS if n == 2 else 0)
        print(f'piece {n}: {need} of {limit - origin} bytes at {origin:04x}', '' if origin + need <= limit else ' TOO BIG')
        at = BANK8_AT if origin == BANK8 else off(origin)
        if n > 13:
            number = number_of[n - 1]
            at = off(origin) if origin < 0x8000 else number * 0x2000 + origin - 0xa000
            there = stock[at:at + limit - origin]
            assert (origin < 0x8000 and origin not in UNUSED) or set(there) == {0xff} or hashlib.sha256(there).hexdigest() == UNUSED.get(origin), f'part {number} is not free there'
        d[at:at + len(blob)] = blob
        if n == 14:
            assert symbols['favs'] == origin + len(blob), 'the favourites would be kept over code'
            d[at + len(blob):at + len(blob) + 512] = bytes(512)            # no favourites yet
    assert fits, 'some pieces are too big'
    # the help line's words: after the pairs, then wherever there is room in part 4 and the ROM
    room = []
    for (number, start, end), known in zip(HELP_ROOM, HELP_UNUSED):
        at = off(start)
        assert hashlib.sha256(stock[at:at + end - start]).hexdigest() == known, f'{start:04x} is not the routine that nothing calls'
        room.append((start, end - start))
    d[off(HELP_ROOM[0][1]):off(symbols['help_text'])] = pairs
    room[0] = symbols['help_text'], HELP_ROOM[0][2] - symbols['help_text']
    room += [(origin + len(blob), limit - origin - len(blob)) for origin, blob, limit in code if origin == 0x7038]
    spread = help_text.spread(words, room)
    for start, part in spread:
        d[off(start):off(start) + len(part)] = part
    print(f'help: {len(pairs) + sum(len(part) for _, part in spread)} of {len(pairs) + sum(size for _, size in room)} bytes')
    assert d[PICKER:PICKER + 6] == bytes.fromhex('cdcc09cdb51f')
    d[PICKER:PICKER + 6] = bytes.fromhex('fa35c1cd') + symbols['help_wait'].to_bytes(2, 'little')     # ld a,[$c135]
    for a, b in ((ROM, ROM_END), (0x0067, 0x0100), (0x0150, 0x01f0), (0x0048, 0x0066)):
        assert set(stock[a:b]) == {0xff}, 'the ROM space is not blank'
    assert set(stock[BANK8_AT:BANK8_AT + BANK8_END - BANK8]) == {0xff}, 'part 8 is not blank there'
    for number, name in ((5, 'part5'), (8, 'bank8'), (6, 'part6'), (7, 'part7'), (9, 'part9')):
        at = number * 0x2000 + ROUTES - 0xa000
        d[at:at + 2] = symbols[name].to_bytes(2, 'little')
    for address, (old, new) in UNSAFE.items():
        assert d[address:address + len(old) // 2].hex() == old
        blob, _ = assemble(new, address, symbols)
        assert len(blob) <= len(old) // 2, f'{address:04x} is {len(blob)} of {len(old) // 2} bytes'
        d[address:address + len(blob)] = blob
    # the OS clears its variables at C000 at power on: ours too, which end at C144. They are read from
    # the card after it may have shown a message
    assert d[0x0d51:0x0d57] == bytes.fromhex('1100c0212b00')   # ld de,$c000; ld hl,43
    d[0x0d55:0x0d57] = (0xc145 - 0xc000).to_bytes(2, 'little')
    # its messages, and the start screen again after the two that start up goes on from
    assert hashlib.sha256(stock[MESSAGE:MESSAGE_END]).hexdigest() == 'b864b8ff3bb41a62a271d9a35c2d4acde7c091b1e15a7f835a1fe4a979dcdf6f', 'not the message routine'
    blob, labels = assemble(MESSAGES, MESSAGE, symbols)
    assert len(blob) <= MESSAGE_END - MESSAGE, f'the message routine is {len(blob)} of {MESSAGE_END - MESSAGE} bytes'
    d[MESSAGE:MESSAGE + len(blob)] = blob
    for address in (0x0dad, 0x0e28):
        assert d[address:address + 3] == b'\xcd' + MESSAGE.to_bytes(2, 'little')
        d[address + 1:address + 3] = labels['starting_message'].to_bytes(2, 'little')
    symbols['shelf_limit'] = limit_shelves(d)
    # the wait for a button gets the colours rewritten in its pause
    assert d[0x1fd8:0x1fdb] == bytes.fromhex('cdc109')
    d[0x1fd8:0x1fdb] = bytes([0xcd]) + symbols['wait_frame'].to_bytes(2, 'little')
    # the menu over a game says so first: it has the same wait and line picker
    assert d[IN_GAME:IN_GAME + 3] == bytes.fromhex('c3880a')
    d[IN_GAME + 1:IN_GAME + 3] = symbols['in_game'].to_bytes(2, 'little')
    d[off(PENDING)] = 5                     # just switched on
    d[off(PENDING) + 1] = 0                 # no system change under way
    d[0x9cb4] = 0                           # bcb4: no neighbours on screen
    # the spinner: turned by every sector read, and the start screen before the card starts
    assert d[0x28e1:0x28e5] == bytes.fromhex('e8fc0600')       # add sp,-4; ld b,0
    d[0x28e1:0x28e5] = bytes([0xc3]) + symbols['on_read'].to_bytes(2, 'little') + bytes(1)
    assert d[0x0d7d:0x0d80] == bytes.fromhex('cd5726')         # call the card's start
    d[0x0d7d:0x0d80] = bytes([0xcd]) + symbols['power_on'].to_bytes(2, 'little')
    assert d[off(0x1a92):off(0x1a92) + 3] == bytes.fromhex('fa30c0')    # the in-game menu: a game may have its own choice
    d[off(0x1a92):off(0x1a92) + 3] = bytes.fromhex('f0ec00')             # ldh a,[$ffec]
    assert d[off(LAUNCH):off(LAUNCH) + 3] == bytes.fromhex('2103bc')
    d[off(LAUNCH):off(LAUNCH) + 3] = bytes([0xcd]) + symbols['stash'].to_bytes(2, 'little')
    for address in WIPES:
        assert d[off(address):off(address) + 3] == bytes.fromhex('cdfdb6')
        d[off(address) + 1:off(address) + 3] = symbols['wiped'].to_bytes(2, 'little')
    assert d[off(ENTER):off(ENTER) + 3] == bytes.fromhex('cd5ab7')     # call enter folder
    d[off(ENTER):off(ENTER) + 3] = bytes([0xcd]) + symbols['enter_a'].to_bytes(2, 'little')
    assert d[off(PICK):off(PICK) + 3] == bytes.fromhex('cd1db8')
    d[off(PICK):off(PICK) + 3] = bytes([0xcd]) + symbols['game_menu'].to_bytes(2, 'little')
    assert d[off(BACK):off(BACK) + 3] == bytes.fromhex('cdaeb7')
    d[off(BACK):off(BACK) + 3] = bytes([0xcd]) + symbols['back_out'].to_bytes(2, 'little')
    assert d[off(SELECT):off(SELECT) + 3] == bytes.fromhex('211200')    # Select: main menu
    d[off(SELECT):off(SELECT) + 3] = bytes([0xc3]) + symbols['select'].to_bytes(2, 'little')

    assert d[off(KEYWAIT):off(KEYWAIT) + 3] == bytes.fromhex('cd1db8')
    d[off(KEYWAIT):off(KEYWAIT) + 3] = bytes([0xcd]) + symbols['keys'].to_bytes(2, 'little')

    # Left/Right step one game, Up/Down jump a page (they swap bit tests)
    for address, old, new in ((0xa0da, 'cb76', 'cb6e'), (0xa13d, 'cb7e', 'cb66'),
                              (0xa1a1, 'cb66', 'cb7e'), (0xa20d, 'cb6e', 'cb76')):
        assert d[off(address):off(address) + 2].hex() == old
        d[off(address):off(address) + 2] = bytes.fromhex(new)

    # sort each folder by name once it has been counted
    assert d[off(0xa43d):off(0xa43d) + 3] == bytes.fromhex('cd1db8')
    d[off(0xa43d):off(0xa43d) + 3] = bytes([0xcd]) + symbols['count_sort'].to_bytes(2, 'little')

    # Left/Right go along the whole list, not round one page of it
    for address, name in ((0xa0df, 'step_left'), (0xa142, 'step_right')):
        assert d[off(address)] == 0xf8 and d[off(address) + 1] == 0x05      # ld hl,sp+5
        d[off(address):off(address) + 3] = bytes([0xc3]) + symbols[name].to_bytes(2, 'little')

    # Start opens our menu, in place of running the last game (still in Recently Played)
    assert d[off(START):off(START) + 2].hex() == '0303'
    d[off(START):off(START) + 6] = bytes([0xc3]) + symbols['start_key'].to_bytes(2, 'little') + bytes(3)

    # the loading screens name the game
    for address, name in ((0x17bf, 'loading'), (0x196d, 'loading_again')):
        assert d[address:address + 3] == bytes.fromhex('cd5b17')
        d[address + 1:address + 3] = symbols[name].to_bytes(2, 'little')

    for old, new in ((b'SELECT-main menu', b'SELECT-versions'), (b'START-run last game', b'START-main menu')):
        at = d.find(old + b'\0')
        assert at >= 0 and d.find(old, at + 1) < 0
        d[at:at + len(old)] = new.ljust(len(old), b'\0')

    head = d.find(b'Page: \0', CHUNK)
    assert head == off(0xa894)
    d[head:head + 9] = b'AmoleoOS\0'       # runs into the "0" and " of " that follow it
    assert d[off(0xa567):off(0xa56a)] == bytes.fromhex('2103bc')
    d[off(0xa567):off(0xa56a)] = bytes([0xc3, 0x13, 0xa6])      # and print no page numbers
    menu, leaving, letters, about, held, sgb, shelf, game, snes, _ = programs(symbols, bytes(d))
    mark = hashlib.sha256(menu + leaving + letters + about + held + sgb + sgb_art.parts()[2] + shelf + game + snes).digest()[:4]
    at = 6 * 0x2000 + symbols['menu_mark'] - 0xa000
    d[at:at + 4] = mark
    return bytes(d), symbols


def programs(symbols, patched):
    """menu.asm, leave.asm, letters.asm, about.asm, held.asm, sgb.asm, sgb_shelf.asm, sgb_game.asm and snes/part.asm with its file, without the build's mark, and where leave.asm's records go."""
    blobs, records = [], 0
    there, back = snes_part.changes(patched, symbols, WHERE.__getitem__, SNES_PART + 3)
    border = {'CONSOLE_AT': 0x8000 + sgb_art.ROW * 64 + sgb_art.FIRST * 2, 'CONSOLE_BYTES': sgb_art.WIDTH}
    for name in ('menu.asm', 'leave.asm', 'letters.asm', 'about.asm', 'held.asm', 'sgb.asm', 'sgb_shelf.asm', 'sgb_game.asm'):
        source = (Path(__file__).parent / name).read_text(encoding='utf-8')
        known = {**symbols, 'VIEW_SECTORS': SNES_VIEW + 3, **(LETTERS if name == 'letters.asm' else border if name == 'sgb.asm' else {})}
        if name == 'sgb.asm':               # the consoles' colours and map follow the code
            known['console_colours'] = MENU + len(assemble(source, MENU, {**known, 'console_colours': 0, 'console_map': 0})[0])
            known['console_map'] = known['console_colours'] + 64
        if name == 'sgb_shelf.asm':
            known['changes'] = MENU + len(assemble(source, MENU, {**known, 'changes': 0})[0])
        blob, labels = (sgb_screen.game_part(source, MENU, known), {}) if name == 'sgb_game.asm' else assemble(source, MENU, known)
        if name == 'sgb.asm':
            blob += sgb_art.parts()[0] + sgb_art.parts()[1]
        if name == 'sgb_shelf.asm':
            for part, at, new in back + sgb_screen.changes(patched, symbols, WHERE.__getitem__):
                assert not 0xbd00 <= at + len(new) < 0xc000, f'{at:04x} cannot be written: the cartridge is there'
                blob += bytes([part]) + at.to_bytes(2, 'little') + bytes([len(new)]) + new
            blob += b'\0'                   # no part is 0
        if name == 'leave.asm':
            records = labels['records']
        own = set(re.findall(r'^(\w+):', source, flags=re.M))
        for target in re.findall(r'^\s+(?:call|jp|jr)\s+(?:n?[zc],)?([a-z_]\w*)', source, flags=re.M):
            assert target in own or target in ('c', 'z', 'nc', 'nz', 'help_placed', 'help_off') or name == 'letters.asm' and target in ('get', 'at_index') or name in ('sgb.asm', 'about.asm') and target == 'run_part' or target == 'sgb_send' or name == 'held.asm' and target in ('mirror_in', 'put_away', 'raw_open', 'os4', 'bring_back', 'row_add') or symbols[target] < 0x8000, f'{name}: {target} is not mapped'
        blobs.append(blob + help_text.pack()[2] if name == 'menu.asm' else blob)
    blobs.append(snes_blob(symbols, there))
    assert MENU + len(blobs[2]) <= LETTERS['shown'], 'letters.asm is too big'
    assert MENU + len(blobs[3]) <= 0xd200, 'about.asm is too big'            # where it reads a page to
    assert MENU + len(blobs[4]) <= 0xd200, 'held.asm is too big'             # where the favourites are written from
    assert len(blobs[5]) <= MENU_SIZE, 'sgb.asm is too big'
    assert len(blobs[6]) <= MENU_SIZE, f'sgb_shelf.asm is too big: {len(blobs[6])}'
    assert len(blobs[7]) <= MENU_SIZE, f'sgb_game.asm is too big: {len(blobs[7])}'
    return *blobs, records - MENU


def snes_blob(symbols, there):
    """snes/part_start.asm, the SNES's program, snes/part.asm and the rest of its file, from SNES_AT on."""
    file, labels = snes_file.file()
    known = {**symbols, **SNES_RAM, 'PART_SECTORS': SNES_PART + 3, 'VIEW_SECTORS': SNES_VIEW + 3, 'snes_nmi': labels['nmi'] & 0xffff}
    codes = []
    for names in (('part_start.asm', 'link_start.asm', 'link_both.asm'), ('part.asm', 'link.asm', 'link_both.asm'), ('view_part.asm', 'link.asm', 'link_both.asm')):
        source = '\n'.join((SNES / name).read_text(encoding='utf-8') for name in names)
        if not codes:
            known['changes'] = MENU + len(assemble(source, MENU, {**known, 'changes': 0})[0])
        own = set(re.findall(r'^(\w+):', source, flags=re.M))
        for target in re.findall(r'^\s+(?:call|jp|jr)\s+(?:n?[zc],)?([a-z_]\w*)', source, flags=re.M):
            assert target in own or target in ('c', 'z', 'nc', 'nz') or symbols[target] < 0x8000 or target in ('run_part', 'fav_find'), f'{names[0]}: {target} is not mapped'
        code = assemble(source, MENU, known)[0]
        if not codes:
            for part, at, new in there:
                code += bytes([part]) + at.to_bytes(2, 'little') + bytes([len(new)]) + new
            code += b'\0'
        assert MENU + len(code) <= SNES_RAM['view_path' if names[0] == 'view_part.asm' else 'head'], f'{names[0]} is too big: {len(code)}'
        codes.append(code.ljust(MENU_SIZE, b'\0'))
    program = file[:snes_file.PROGRAM].ljust((SNES_PART - SNES_AT - 3) * 512, b'\0')
    rest, box = file[snes_file.PROGRAM:-2 * snes_file.BLOCK], file[-2 * snes_file.BLOCK:]       # view_part.asm goes on to box.asm and box_zoom.asm
    return codes[0] + program + codes[1] + rest.ljust((SNES_VIEW - SNES_PART - 3) * 512, b'\0') + codes[2] + box


def limit_shelves(d):
    """The browser reads no more than SHELF_GAMES entries of a folder. The end of the OS's loop that
    lists one, which stops at 1000, stops there instead when A000-BFFF called: the browser. Opening
    a file lists each folder on its path with the same loop, and those must still be found."""
    assert hashlib.sha256(d[LISTING:LISTING_END]).hexdigest() == '58a68cf94db6c2d5fe6c2f30f7e07622f173e8d449bd69ba4c6b8d61c97343e8', 'not the loop that lists a folder'
    blob, labels = assemble(f"""
    jr nz,counted           ; its long name gave the id already
    ld hl,sp+$12            ; the id, to its place in the list
    ld a,[hl+]
    ld [bc],a
    inc bc
    ld a,[hl+]
    ld [bc],a
    inc bc
    ld a,[hl+]
    ld [bc],a
    inc bc
    ld a,[hl]
    ld [bc],a
counted:
    ld hl,sp+$02            ; no long name under way
    ld [hl],0
    ld hl,$c2f0             ; one more
    ld e,[hl]
    inc hl
    ld d,[hl]
    inc de
    ld [hl],d
    dec hl
    ld [hl],e
    ld hl,sp+$1b            ; who called
    bit 7,[hl]
    ld hl,{0x10000 - OS_ENTRIES}
    jr z,full
    ld hl,{0x10000 - SHELF_GAMES}
full:
    add hl,de
    ld a,l                  ; 0 then
    jp c,$3385              ; as much as there may be: done, with e = a
    """, LISTING)
    assert len(blob) <= LISTING_END - LISTING, f'the listing loop is {len(blob)} of {LISTING_END - LISTING} bytes'
    d[LISTING:LISTING_END] = blob.ljust(LISTING_END - LISTING, b'\0')
    return labels['full'] - 2               # where SHELF_GAMES is in it


def restoring(stock, patched, symbols):
    """[(offset, length)] of the stock bytes that turn the running OS back into the stock one.
    Blank space we filled can stay, and so can code that is as good as what was there."""
    ours = [(a, a + len(old) // 2) for a, (old, _) in UNSAFE.items()]
    ours.append((LISTING, LISTING_END))     # with the stock limit put back: see `companion`
    ours += [(a, end) if a < 0x8000 else (number * 0x2000 + a - 0xa000, number * 0x2000 + end - 0xa000) for number, a, end in (*LATER, *HELP_ROOM[1:])]
    # the first of HELP_ROOM has no caller only in our patch: the stock browser's long names use it
    found = []
    for at in range(len(stock)):
        if stock[at] in (patched[at], 0xff) or any(a <= at < end for a, end in ours):
            continue
        if found and at - sum(found[-1]) < 5 and at // 0x2000 == found[-1][0] // 0x2000 and at + 1 - found[-1][0] < 256:
            found[-1] = found[-1][0], at + 1 - found[-1][0]
        else:
            found.append((at, 1))
    return found


def companion(stock, patched, symbols):
    """The card's own file, GBCSYS/AMOLEOOS.BIN, with the stock bytes in it left blank, and
    where they come from: (bytes, [(offset in it, offset in the stock file, length)])."""
    menu, leaving, letters, about, held, sgb, shelf, game, snes, records = programs(symbols, patched)
    out, copies = bytearray(leaving), []

    def record(at, length):
        assert at < 0x8000 or at % 0x2000 + length <= 0x1d00, f'{at:05x} cannot be written: the cartridge is there'
        part, address = (4, at) if at < 0x8000 else (at // 0x2000, 0xa000 + at % 0x2000)
        out.extend((part, *address.to_bytes(2, 'little'), length))
    assert len(leaving) == records and stock[0x60d] == patched[0x60d] == 0xff
    for at, length in restoring(stock, patched, symbols):
        record(at, length)
        copies.append((MENU_SIZE + len(out), at, length))
        out.extend(bytes(length))
    assert symbols['shelf_limit'] < 0x8000  # last, so leave.asm ends with part 4 mapped
    record(symbols['shelf_limit'], 2)       # the stock browser lists up to 1000
    out.extend((0x10000 - OS_ENTRIES).to_bytes(2, 'little'))
    out.append(0)                           # no part is 0
    print(f'menu: {len(menu)} of {MENU_SIZE} bytes, stock OS: {len(out)} of {MENU_SIZE}, letters: {len(letters)} of {LETTERS["shown"] - MENU}, about: {len(about)} of {0xd200 - MENU}, held: {len(held)} of {0xd200 - MENU}, sgb: {len(sgb)}, {len(shelf)} and {len(game)} of {MENU_SIZE}')
    assert len(menu) <= MENU_SIZE and len(out) <= MENU_SIZE, 'the menu file is too big'
    whole = bytearray(menu.ljust(MENU_SIZE, b'\0') + bytes(out).ljust(MENU_SIZE, b'\0') + letters.ljust(MENU_SIZE, b'\0') + about.ljust(MENU_SIZE, b'\0') + held.ljust(MENU_SIZE, b'\0') + sgb.ljust(MENU_SIZE, b'\0'))
    at = 6 * 0x2000 + symbols['menu_mark'] - 0xa000
    for start in range(0, len(whole), MENU_SIZE):
        whole[start:start + 4] = patched[at:at + 4]
    tiles = sgb_art.parts()[2]              # what sgb.asm goes on to read; a part starts a multiple of 3 sectors in
    assert len(tiles) == 4 * 512
    whole += tiles.ljust(MENU_SIZE * 2, b'\0') + patched[at:at + 4] + shelf[4:].ljust(MENU_SIZE - 4, b'\0') + patched[at:at + 4] + game[4:].ljust(MENU_SIZE - 4, b'\0')
    assert len(whole) == SNES_AT * 512
    snes = bytearray(snes)
    for start in (0, (SNES_PART - SNES_AT) * 512, (SNES_VIEW - SNES_AT) * 512):
        snes[start:start + 4] = patched[at:at + 4]
    whole += snes
    return bytes(whole), copies


def filled(blank, copies, stock):
    whole = bytearray(blank)
    for to, at, length in copies:
        whole[to:to + length] = stock[at:at + length]
    return bytes(whole)


def spin(patched: bytes, symbols):
    """TURNCODE.BIN, the smooth turning for this build and no other (see spin.asm)."""
    source = (Path(__file__).parent / 'spin.asm').read_text(encoding='utf-8')
    low = high = 0
    for byte in patched[BANK8_AT:8 * 0x2000 + 0x1b00]:      # as piece_start works it out on the cart
        carry, low = divmod(low + byte, 256)
        high = high + carry & 255
        high = (high << 1 | high >> 7) & 255
    known = {**symbols, 'menu_sum_low': low, 'menu_sum_high': high}
    pieces = [source[source.index(f'\n{name}:') + 1:] for name, _, _ in SPIN]
    pieces = [text[:text.index(f'\n{SPIN[n + 1][0]}:')] if n + 1 < len(SPIN) else text for n, text in enumerate(pieces)]
    everything = set(re.findall(r'^(\w+):', source, flags=re.M))
    tables = assemble(pieces[1], SPIN[1][1], known)[1]
    known.update({name: tables[name] for name in re.findall(r'^(\w+):', pieces[1], flags=re.M)})
    out = bytearray(512 + 2048)             # the first sector, then C800-CFFF
    for (name, start, end), text in zip(SPIN, pieces):
        blob, labels = assemble(text, start, known)
        own = set(re.findall(r'^(\w+):', text, flags=re.M))
        for word in re.findall(r'[a-z_]\w+', re.sub(r';.*|^\w+:', '', text, flags=re.M)):
            assert word in own or word not in everything or word in known, f'{name}: {word} is in another part'
        for target in re.findall(r'^\s+(?:call|jp|jr)\s+(?:n?[zc],)?([a-z_]\w*)', text, flags=re.M):
            assert target in own or target in ('c', 'z', 'nc', 'nz') or symbols[target] < 0x8000 or target in PART8, f'spin.asm: {target} is not mapped'
        assert name != 'piece_turn' or labels['ends'] == symbols['spin_ends'], '`ends` is not where screen.asm calls it'
        print(f'{name}: {len(blob)} of {end - start} bytes at {start:04x}')
        assert len(blob) <= end - start, f'{name} is too big'
        at = 0 if start == 0xd200 else 512 + start - 0xc800
        out[at:at + len(blob)] = blob
    return bytes(out)


if __name__ == '__main__':
    stock = Path('out/GBCOS.BIN').read_bytes()
    patched, symbols = build(stock)
    Path('out/GBCOS-screen.BIN').write_bytes(patched)
    Path('out/AMOLEOOS.BIN').write_bytes(filled(*companion(stock, patched, symbols), stock))
    Path('out/TURNCODE.BIN').write_bytes(spin(patched, symbols))
