"""Run the X5's return-from-game path on a simulated GBA.

    python tools/test_x5_hook.py path/to/stock/GBAOS.GBA

Needs `pip install unicorn` and a build in work/x5 (tools/build_x5.py). The real
built code runs: return.s, the patcher, the stock menu's own launch call, the
handler inside a stand-in game and the front end reading the note. The cartridge,
the screen and the BIOS are only memory here, so this can't show how the real
EverDrive behaves. The stock menu is Krikzz's: it is read, never written.
"""
from pathlib import Path
import ctypes, hashlib, os, struct, sys, time
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_INTR, UC_HOOK_MEM_WRITE, UC_HOOK_MEM_READ
from unicorn.arm_const import *

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from x5_patch import STOCK_SHA256

stock = Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(stock).hexdigest() == STOCK_SHA256, 'not the supported stock menu'
work = root / 'work/x5'
front = (work / 'FRONTEND.BIN').read_bytes()


def symbols(path):
    """name -> (address, size) from a 32-bit little-endian ELF."""
    data = path.read_bytes()
    shoff, = struct.unpack_from('<I', data, 0x20)
    size, count = struct.unpack_from('<HH', data, 0x2e)
    sections = [struct.unpack_from('<10I', data, shoff + i * size) for i in range(count)]
    found = {}
    for s in sections:
        if s[1] != 2:
            continue
        names = sections[s[6]][4]
        for at in range(s[4], s[4] + s[5], 16):
            name, value, length = struct.unpack_from('<III', data, at)
            text = data[names + name:data.index(0, names + name)].decode()
            if text and not text.startswith('$'):
                found[text] = (value, length)
    return found


app, hook = symbols(work / 'slot-x5.elf'), symbols(work / 'hook.elf')
payload_length = hook['x5_payload_end'][0] - hook['x5_payload'][0]
BACKUP = 0x12C20
NOTE_AT, NOTE_RETURN, MAGIC = 0x08C61100, 0x09FB0000, 0x52354C53
SENTINEL = 0x03007000
STATE = 0x03001000                              # a stand-in for the stock menu's
checks = 0


def check(condition, what):
    global checks
    assert condition, what
    checks += 1
    if os.environ.get('X5_VERBOSE'):
        print('  ok', what, flush=True)


class Stop(Exception):
    pass


class GBA:
    def __init__(self):
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        u.ctl_set_cpu_model(UC_CPU_ARM_TI925T)          # ARMv4T, as the GBA's
        u.reg_write(UC_ARM_REG_CPSR, 0x1F)              # system mode, before any stack is set
        u.mem_map(0x00000000, 0x4000)
        u.mem_map(0x02000000, 0x40000)
        # internal RAM, and its mirror at the top of the 0x03 region
        self.iwram = (ctypes.c_ubyte * 0x8000)()
        u.mem_map_ptr(0x03000000, 0x8000, 7, self.iwram)
        u.mem_map_ptr(0x03FF8000, 0x8000, 7, self.iwram)
        u.mem_map(0x04000000, 0x1000)
        u.mem_map(0x05000000, 0x1000)
        u.mem_map(0x06000000, 0x18000)
        u.mem_map(0x08000000, 0x02000000)
        self.writes, self.swis, self.vcount = [], [], 0
        self.keys, self.seen = [], []           # key reads to come, and the screen at each
        u.hook_add(UC_HOOK_MEM_READ, self.keypad, begin=0x04000130, end=0x04000131)
        u.hook_add(UC_HOOK_MEM_WRITE, self.wrote, begin=0x04000000, end=0x04000FFF)
        u.hook_add(UC_HOOK_MEM_WRITE, self.wrote, begin=0x09FB0000, end=0x09FFFFFF)
        u.hook_add(UC_HOOK_MEM_READ, self.scanline, begin=0x04000006, end=0x04000007)
        u.hook_add(UC_HOOK_INTR, self.swi)

    def keypad(self, u, access, address, size, value, data):
        if self.keys:
            u.mem_write(0x04000130, struct.pack('<H', self.keys.pop(0)))
            self.seen.append(bytes(u.mem_read(0x06000000, 0x12C00)))

    def wrote(self, u, access, address, size, value, data):
        self.writes.append((address, size, value & ((1 << size * 8) - 1), u.reg_read(UC_ARM_REG_PC)))
        if address == 0x040000DC and size == 4 and value & 0x80000000:    # DMA3
            source, target = self.word(0x040000D4), self.word(0x040000D8)
            assert value & 0x04000000, 'only 32-bit copies are simulated'
            u.mem_write(target, bytes(u.mem_read(source, (value & 0xFFFF or 0x10000) * 4)))

    def scanline(self, u, access, address, size, value, data):
        self.vcount += 1
        u.mem_write(0x04000006, struct.pack('<H', 160 if self.vcount & 1 else 0))

    def swi(self, u, number, data):
        pc = u.reg_read(UC_ARM_REG_PC)
        thumb = u.reg_read(UC_ARM_REG_CPSR) & 0x20
        code = bytes(u.mem_read(pc - (2 if thumb else 4), 2 if thumb else 4))
        value = code[0] if thumb else struct.unpack('<I', code)[0] >> 16 & 255
        self.swis.append((value, u.reg_read(UC_ARM_REG_R0), pc))
        if value in (0x00, 0x26):       # a reset: nothing after it runs
            u.emu_stop()

    def word(self, at):
        return struct.unpack('<I', self.u.mem_read(at, 4))[0]

    def put(self, at, *words):
        self.u.mem_write(at, struct.pack(f'<{len(words)}I', *[w & 0xFFFFFFFF for w in words]))

    def run(self, at, until=SENTINEL, limit=0, seconds=60):
        thumb = at & 1
        self.u.reg_write(UC_ARM_REG_CPSR, 0x1F | (0x20 if thumb else 0))
        started = time.time()
        self.u.emu_start(at, until, timeout=seconds * 1_000_000, count=limit)
        assert time.time() - started < seconds, f'ran too long, at {self.u.reg_read(UC_ARM_REG_PC):#x}'


def note(path, platform=0, magic=MAGIC, key=4, menu=12):
    text = path.encode().ljust(256, b'\0')
    value = 2166136261
    colours = (0x0C84, 0x7BDE, 0x10A5)
    for part in [platform, key, menu, *colours, *text]:
        value = ((value ^ part) * 16777619) & 0xFFFFFFFF
    return struct.pack('<8I', magic, platform, value, key, menu, *colours) + text


def make_game(size, irq_words=(0x03007FFC, 0x03FFFFFC)):
    """A game that does what matters here: a branch over its header, then it
    stores its interrupt handler where the literal says and waits."""
    rom = bytearray(size)
    rom[0:4] = struct.pack('<I', 0xEA00002E)            # b 0x080000C0
    code = [0xE59F0010,     # ldr r0,=vector
            0xE59F1010,     # ldr r1,=handler
            0xE5801000,     # str r1,[r0]
            0xEAFFFFFE]     # b .
    struct.pack_into('<4I', rom, 0xC0, *code)
    struct.pack_into('<3I', rom, 0xD8, irq_words[0], 0x08000200, irq_words[1])
    struct.pack_into('<I', rom, 0x200, 0xEAFFFFFE)      # the handler
    struct.pack_into('<I', rom, 0x300, 0x03807FFC)      # nearly, but not the vector
    return rom


def launch(rom, the_note, emulator=0, game_size=None, call=None):
    """From the front end's way out to the stock menu's reset into the game."""
    gba = GBA()
    u = gba.u
    u.mem_write(0x08400000, front)
    ewram = bytearray(0x40000)
    ewram[:len(stock)] = stock[:0x40000]
    if call:
        ewram[0x27F6:0x27FA] = call
    u.mem_write(0x08C00000, bytes(ewram))
    iwram = bytearray(0x8000)
    stack = 0x7E00
    struct.pack_into('<9I', iwram, stack, *range(4, 12), SENTINEL)
    struct.pack_into('<I', iwram, 0x6C, STATE)          # the stock menu's state
    struct.pack_into('<H', iwram, 0x1C, 0x27)           # its copy of the cartridge config
    state = bytearray(0x200)
    struct.pack_into('<I', state, 0x148, len(rom) if game_size is None else game_size)
    state[0x15F] = emulator
    iwram[STATE - 0x03000000:STATE - 0x03000000 + len(state)] = state
    u.mem_write(0x08C40000, bytes(iwram))
    u.mem_write(0x08C60400, struct.pack('<8I', 0x03000000 + stack, 0, 0, 0, 0, 0, 0, 0))
    u.mem_write(NOTE_AT, the_note)

    u.reg_write(UC_ARM_REG_R0, 1)                       # X5_LAUNCH
    gba.run(app['SlotX5_Return'][0])
    check(u.reg_read(UC_ARM_REG_PC) == SENTINEL, 'return.s came back to the stub')
    gba.restored = bytes(u.mem_read(0x02000000, len(stock)))
    if call:
        return gba                                      # not a call that can be run
    u.mem_write(0x08000000, bytes(rom))                 # the stock menu loads the game
    u.reg_write(UC_ARM_REG_SP, 0x03007D00)
    u.reg_write(UC_ARM_REG_R0, 0)
    u.reg_write(UC_ARM_REG_R4, 0x0300003C)
    gba.swis.clear()
    gba.run(0x020027F6 | 1, until=0x020027FA, seconds=120)
    check(gba.swis and gba.swis[-1][0] == 0x26, 'the stock menu reached its own reset')
    return gba


def boot(gba):
    gba.u.reg_write(UC_ARM_REG_SP, 0x03007F00)
    gba.run(0x08000000, until=0, limit=200)


def interrupt(gba, keys=0x3FF, flags=1):
    """What the BIOS does: call the vector with r0 = 0x04000000. Returns where
    control ended up: the game's handler, or a reset."""
    u = gba.u
    u.mem_write(0x04000130, struct.pack('<H', keys))
    u.mem_write(0x04000200, struct.pack('<HH', 0x0001 | flags, flags))
    u.reg_write(UC_ARM_REG_R0, 0x04000000)
    u.reg_write(UC_ARM_REG_SP, 0x03007F00)
    gba.swis.clear()
    gba.run(gba.word(0x03FFFFFC), until=0x08000200)
    return u.reg_read(UC_ARM_REG_PC)


SELECT, START = 4, 8
held = lambda keys: 0x3FF & ~keys
PATH = '/GBA/Special/Drill Dozer.gba'

# --- a GBA game, all the way round ---------------------------------------
rom = make_game(0x400000)
gba = launch(rom, note(PATH))
patched = bytearray(stock)
patched[0x27F6:0x27FA] = struct.pack('<HH', 0xF01D, 0xFC03)
check(gba.restored[0x27F0:0x2800] == bytes(patched[0x27F0:0x2800]), 'the launch call now goes to the patcher')
blob = (work / 'hook.bin').read_bytes()
check(bytes(gba.u.mem_read(0x02020000, len(blob))) == blob, 'the patcher was copied in')
entry = gba.word(0x08000000)
at = 0x08000000 + 8 + ((entry & 0xFFFFFF) << 2)
check(entry >> 24 == 0xEA and at == 0x08400000, f'the entry branches past the game ({at:#x})')
check(gba.word(0x080000D8) == 0x03007FF4 and gba.word(0x080000E0) == 0x03007FF4, 'both vector literals moved')
check(gba.word(0x08000300) == 0x03807FFC, 'a near miss is left alone')
changed = bytes(gba.u.mem_read(0x08000004, len(rom) - 4))
words = struct.unpack(f'<{len(changed) // 4}I', changed)
check(sum(a != b for a, b in zip(words, struct.unpack(f'<{len(words)}I', rom[4:len(changed) + 4]))) == 2,
      'nothing else in the game changed')

boot(gba)
check(gba.word(0x03007FF4) == 0x08000200, "the game's handler went to 0x03007FF4")
check(at < gba.word(0x03FFFFFC) < at + payload_length, 'ours is the vector')

COUNT = 0x03007FE8
for _ in range(179):
    assert interrupt(gba, held(SELECT)) == 0x08000200
check(gba.word(COUNT) & 255 == 179, '179 frames of Select are counted')
check(interrupt(gba) == 0x08000200 and gba.word(COUNT) == 0, 'letting go starts again')
interrupt(gba, held(SELECT | 1))
check(gba.word(COUNT) & 255 == 1, 'another button held with it makes no difference')
interrupt(gba)
for _ in range(400):
    assert interrupt(gba, held(SELECT), flags=2) == 0x08000200
check(gba.word(COUNT) == 0, 'other interrupts do not count')
for _ in range(400):
    assert interrupt(gba, held(1)) == 0x08000200
check(gba.word(COUNT) == 0, 'other buttons do not count')

for _ in range(179):
    interrupt(gba, held(SELECT))
gba.writes.clear()
interrupt(gba, held(SELECT))
check([s[:2] for s in gba.swis][-2:] == [(0x01, 0xFC), (0x00, 0xFC)], f'clears and soft resets ({gba.swis})')
check(gba.swis[-1][2] < 0x02040000, 'the reset runs from console memory')
io = {}
for address, size, value, pc in gba.writes:
    io.setdefault(address, []).append(value)
check(all(io[a][-1] == 0 for a in (0x040000BA, 0x040000C6, 0x040000D2, 0x040000DE, 0x04000084, 0x04000208)),
      'DMA, sound and interrupts off')
check(io[0x04000054] == list(range(17)), 'fades to black in 16 steps')
check(io[0x09FC00B4] == [0xA5] and io[0x09FC0000] == [7, 0], "unlocks, writes, then hands back to the boot loader")
check(gba.u.mem_read(0x03007FFA, 1)[0] == 0, 'the soft reset goes to the cartridge')
left = bytes(gba.u.mem_read(NOTE_RETURN, 288))
check(left == note(PATH), 'the note is left behind, intact')


# --- the front end reads it ----------------------------------------------
def front_start(the_note):
    gba = GBA()
    gba.u.mem_write(0x08400000, front)
    gba.u.mem_write(NOTE_RETURN, the_note)
    elf = (work / 'slot-x5.elf').read_bytes()
    phoff, = struct.unpack_from('<I', elf, 0x1C)
    size, count = struct.unpack_from('<HH', elf, 0x2A)
    for i in range(count):                              # what crt0 would copy
        kind, offset, address, physical, length = struct.unpack_from('<5I', elf, phoff + i * size)
        if kind == 1 and address != physical and length:
            gba.u.mem_write(address, elf[offset:offset + length])
    gba.u.reg_write(UC_ARM_REG_SP, 0x03007F00)
    gba.run(app['main'][0] | 1, until=app['irqInit'][0] & ~1)
    check(gba.u.reg_read(UC_ARM_REG_PC) == app['irqInit'][0] & ~1, 'main got as far as its set-up')
    text = lambda name: bytes(gba.u.mem_read(*app[name])).split(b'\0')[0].decode()
    return (gba.word(app['slot_return_pending'][0]), gba.word(app['slot_return_platform'][0]),
            text('slot_return_filename'), text('slot_return_path'), gba.word(NOTE_RETURN))


got = front_start(left)
check(got == (1, 0, 'Drill Dozer.gba', PATH, 0), f'the shelf knows the game, and uses the note once ({got})')
check(front_start(bytes(288))[0] == 0, 'a cold start has nothing to eject')
check(front_start(left[:40] + b'X' + left[41:])[0] == 0, 'a damaged note is ignored')

# --- other shapes of game ------------------------------------------------
whole = make_game(0x2000000)
whole[0x400000:0x1C00000] = b'\x5A' * 0x1800000         # data, then padding
whole[0x1C00000:] = b'\xFF' * 0x400000
big = launch(whole, note(PATH))
entry = big.word(0x08000000)
at = 0x08000000 + 8 + ((entry & 0xFFFFFF) << 2)
check(0x09C00000 <= at <= 0x09FB0000 - payload_length - BACKUP, f'a 32 MB game: into its padding ({at:#x})')
boot(big)
check(big.word(0x03007FF4) == 0x08000200, 'and it still starts')

full = make_game(0x2000000)
full[0x400000:] = b'\x5A' * 0x1C00000
none = launch(full, note(PATH))
check(none.word(0x08000000) == 0xEA00002E, 'no room: left as it was')
check(none.word(0x080000D8) == 0x03007FFC, 'and its vector not moved either')

emulated = make_game(0x100000)
emu = launch(emulated, note('/GB/Tetris.gb', 1), emulator=1, game_size=0x8000)
entry = emu.word(0x08000000)
check(0x08000000 + 8 + ((entry & 0xFFFFFF) << 2) == 0x09F00000, 'an emulator: handler set high')
check(emu.word(0x080000D8) == 0x03007FF4, "and the emulator's vector moved")

# --- a different button --------------------------------------------------
R = 0x100
other_key = launch(make_game(0x400000), note(PATH, key=R))
boot(other_key)
for _ in range(400):
    assert interrupt(other_key, held(SELECT)) == 0x08000200
check(other_key.word(COUNT) == 0, 'R chosen: Select does nothing')
for _ in range(180):
    interrupt(other_key, held(R))
check([s[0] for s in other_key.swis][-2:] == [0x01, 0x00], 'and holding R returns')

# --- a game with in-game reset turned off, or no menu buttons -------------------
no_hold = launch(make_game(0x400000), note(PATH, key=0x30))
boot(no_hold)
for _ in range(400):
    assert interrupt(no_hold, held(4)) == 0x08000200
check(no_hold.word(COUNT) == 0, 'reset off: holding Select does nothing')
no_menu = launch(make_game(0x400000), note(PATH, menu=0))
boot(no_menu)
check(interrupt(no_menu, held(4 | 8)) == 0x08000200 and not no_menu.swis, 'menu off: the buttons reach the game')
for _ in range(180):
    interrupt(no_menu, held(4))
check([s[0] for s in no_menu.swis][-2:] == [0x01, 0x00], 'and reset still works')

# --- the in-game menu ----------------------------------------------------
CHORD, A, B, DOWN, NONE = held(SELECT | START), held(1), held(2), held(0x80), 0x3FF
SET = {0x00: 0x1140, 0x0C: 0x1234, 0x50: 0x003F, 0x80: 0xFF77, 0xBA: 0xA000, 0xC6: 0xB600,
       0xD2: 0x8000, 0xDE: 0x9000, 0x102: 0x0080, 0x106: 0x0081, 0x10A: 0x0082, 0x10E: 0x0083}
SCREEN = bytes((i * 7 + (i >> 8)) & 255 for i in range(0x12C00))


def opened(gba, script):
    u = gba.u
    u.mem_write(0x06000000, SCREEN)
    for offset, value in SET.items():
        u.mem_write(0x04000000 + offset, struct.pack('<H', value))
    gba.writes.clear()
    gba.seen.clear()
    gba.keys = list(script)
    return interrupt(gba, CHORD)


def reg_writes(gba, offset):
    return [v for a, s, v, pc in gba.writes if a == 0x04000000 + offset]


def untouched(gba):
    return all(struct.unpack('<H', gba.u.mem_read(0x04000000 + o, 2))[0] == v for o, v in SET.items())


menu = launch(make_game(0x400000), note(PATH))
boot(menu)
at = 0x08000000 + 8 + ((menu.word(0x08000000) & 0xFFFFFF) << 2)
offset = lambda name: hook[name][0] - hook['x5_payload'][0]
check(menu.word(at + offset('x5_payload_cfg')) == 0x22, "the game's configuration is noted")
check(menu.word(at + offset('x5_payload_backup')) == at + payload_length, 'the screen has somewhere to go')

result = opened(menu, [CHORD, CHORD, NONE, NONE, B, B, NONE])
check(result == 0x08000200 and not menu.swis, 'B resumes the game')
drawn = menu.seen[3]
(root / 'work/x5/menu.bin').write_bytes(drawn)
check(drawn != SCREEN, 'a menu was drawn')
check(bytes(menu.u.mem_read(0x06000000, 0x12C00)) == SCREEN, 'and the screen is back as it was')
check(untouched(menu), 'and so are the display, sound, DMA and timers')
check([v for a, s, v, pc in menu.writes if a == 0x09FC0000] == [0x27, 0x22],
      'cartridge memory is writable only while the screen is saved')
check(reg_writes(menu, 0xC6) == [0xB600], 'the DMA feeding the sound is left running')
check(reg_writes(menu, 0xD2) == [0, 0x8000] and reg_writes(menu, 0x102) == [0, 0x80],
      'other DMA and timers stop, then start again')
check(menu.word(COUNT) == 0, 'the hold count starts afresh')

result = opened(menu, [CHORD, NONE, DOWN, NONE, DOWN, NONE, A, A, NONE])
check(result == 0x08000200 and not menu.swis, 'down twice, A: Resume')
result = opened(menu, [CHORD, NONE, DOWN, NONE, A, NONE])
check([s[0] for s in menu.swis][-2:] == [0x01, 0x00], 'down, A: back to the shelf')
check(bytes(menu.u.mem_read(NOTE_RETURN, 288)) == note(PATH), 'with the note')

# memory that doesn't take the write: the game carries on, nothing changed
refused = launch(make_game(0x400000), note(PATH))
boot(refused)
refused.u.mmio_map(0x0C000000, 0x14000, lambda u, o, s, d: 0, None, lambda u, o, s, v, d: None, None)
refused.put(0x08400000 + offset('x5_payload_backup'), 0x0C000000)
result = opened(refused, [CHORD])
check(result == 0x08000200 and not refused.swis, 'unwritable: no menu')
check(bytes(refused.u.mem_read(0x06000000, 0x12C00)) == SCREEN and untouched(refused)
      and not reg_writes(refused, 0), 'and nothing of the game touched')

# room for the handler but not the screen: hold-to-return only
tight = make_game(0x2000000)
tight[0x400000:] = b'\x5A' * 0x1C00000
tight[0x1C00000:0x1C02000] = bytes(0x2000)
small = launch(tight, note(PATH))
boot(small)
opened(small, [CHORD])
check(small.word(0x08000000) != 0xEA00002E and bytes(small.u.mem_read(0x06000000, 0x12C00)) == SCREEN,
      'no room for the screen: hooked, without a menu')

# --- when nothing should be touched --------------------------------------
off = launch(make_game(0x400000), bytes(288))
check(off.word(0x08000000) == 0xEA00002E and off.word(0x080000D8) == 0x03007FFC, 'In-game reset off: untouched')
plain = launch(make_game(0x400000, (0, 0)), note(PATH))
check(plain.word(0x08000000) == 0xEA00002E, 'no vector literal: untouched')
other = launch(make_game(0x400000), note(PATH), call=b'\x00\xf0\x00\xf8')
check(other.restored[0x27F6:0x27FA] == b'\x00\xf0\x00\xf8', 'an unknown launch call is not rewritten')

print(f'x5 hook: {checks} checks passed')
