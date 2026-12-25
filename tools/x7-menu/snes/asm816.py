"""A small 65816 assembler, for the SNES side of the GB X7 menu on a Super Game Boy.

One instruction a line, `;` comments, `name:` labels, `name = value`, db, dw, dl, ds and "text" in db.
A branch that is too far is made long. An address is 16 bits unless the mnemonic says otherwise: `lda.b` direct page, `lda.l` long; jsl and jml are long.
An immediate is as wide as the register is there: rep and sep are followed down the page, and `.a8 .a16 .i8 .i16`
say it where the code is come to from elsewhere. `org address`: what follows runs there; its place in the bytes is the label `<n>` for the n'th."""
import re

IMPLIED = dict(brk=0, php=8, asl=0x0a, phd=0x0b, clc=0x18, inc=0x1a, tcs=0x1b, plp=0x28, rol=0x2a, pld=0x2b, sec=0x38, dec=0x3a, tsc=0x3b,
               rti=0x40, pha=0x48, lsr=0x4a, phk=0x4b, cli=0x58, phy=0x5a, tcd=0x5b, rts=0x60, pla=0x68, ror=0x6a, rtl=0x6b, sei=0x78,
               ply=0x7a, tdc=0x7b, dey=0x88, txa=0x8a, phb=0x8b, tya=0x98, txs=0x9a, txy=0x9b, tay=0xa8, tax=0xaa, plb=0xab, clv=0xb8,
               tsx=0xba, tyx=0xbb, iny=0xc8, dex=0xca, wai=0xcb, cld=0xd8, phx=0xda, stp=0xdb, inx=0xe8, nop=0xea, sed=0xf8, plx=0xfa,
               xba=0xeb, xce=0xfb)
BRANCH = dict(bpl=0x10, bmi=0x30, bvc=0x50, bvs=0x70, bra=0x80, bcc=0x90, bcs=0xb0, bne=0xd0, beq=0xf0)
GROUP = dict(ora=0, eor=0x40, adc=0x60, sta=0x80, lda=0xa0, cmp=0xc0, sbc=0xe0)
GROUP['and'] = 0x20
# by the width of the address, then by what is around it
MAIN = {1: {'': 5, ',x': 0x15, '()': 0x12, '(),y': 0x11, '(,x)': 1, '[]': 7, '[],y': 0x17, ',s': 3, '(,s),y': 0x13},
        2: {'': 0x0d, ',x': 0x1d, ',y': 0x19}, 3: {'': 0x0f, ',x': 0x1f}}
OTHER = {
    'bit': {1: {'': 0x24, ',x': 0x34}, 2: {'': 0x2c, ',x': 0x3c}}, 'stz': {1: {'': 0x64, ',x': 0x74}, 2: {'': 0x9c, ',x': 0x9e}},
    'tsb': {1: {'': 4}, 2: {'': 0x0c}}, 'trb': {1: {'': 0x14}, 2: {'': 0x1c}},
    'ldx': {1: {'': 0xa6, ',y': 0xb6}, 2: {'': 0xae, ',y': 0xbe}}, 'ldy': {1: {'': 0xa4, ',x': 0xb4}, 2: {'': 0xac, ',x': 0xbc}},
    'stx': {1: {'': 0x86, ',y': 0x96}, 2: {'': 0x8e}}, 'sty': {1: {'': 0x84, ',x': 0x94}, 2: {'': 0x8c}},
    'cpx': {1: {'': 0xe4}, 2: {'': 0xec}}, 'cpy': {1: {'': 0xc4}, 2: {'': 0xcc}},
    'jmp': {2: {'': 0x4c, '()': 0x6c, '(,x)': 0x7c}, 3: {'': 0x5c}}, 'jsr': {2: {'': 0x20, '(,x)': 0xfc}, 3: {'': 0x22}},
    'pea': {2: {'': 0xf4}},
}
for name, base in dict(asl=0, rol=0x20, lsr=0x40, ror=0x60, dec=0xc0, inc=0xe0).items():
    OTHER[name] = {1: {'': base + 6, ',x': base + 0x16}, 2: {'': base + 0x0e, ',x': base + 0x1e}}
IMMEDIATE = dict(bit=(0x89, 'a'), ldx=(0xa2, 'i'), ldy=(0xa0, 'i'), cpx=(0xe0, 'i'), cpy=(0xc0, 'i'))


def value(text, labels):
    total = 0
    if text[0] in '<>^':
        return value(text[1:], labels) >> ' <>^'.index(text[0]) * 8 - 8 & 0xff
    for sign, term in re.findall(r'([+-]?)\s*([^+-]+)', text):
        n = 1
        for part in term.split('*'):
            part = part.strip()
            n *= int(part[1:], 16) if part[0] == '$' else int(part) if part.isdigit() else labels[part] if labels else 0
        total += -n if sign == '-' else n
    return total


def one(name, rest, at, wide, labels, far_ones=None, number=0):
    size = None
    if '.' in name:
        name, size = name[:-2], {'b': 1, 'w': 2, 'l': 3}[name[-1]]
    if name in ('jml', 'jsl'):
        name, size = 'jmp' if name == 'jml' else 'jsr', 3
    if not rest or rest == 'a':
        return bytes([IMPLIED[name]])
    if name in BRANCH:
        far = value(rest, labels) - at - 2 if labels else 0
        if number in far_ones or not -128 <= far <= 127:       # then round a long one
            far_ones.add(number)
            jump = b'\x82' + ((far - 1 if name == 'bra' else far - 3) & 0xffff).to_bytes(2, 'little')
            return jump if name == 'bra' else bytes([BRANCH[name] ^ 0x20, 3]) + jump
        return bytes([BRANCH[name], far & 0xff])
    if name == 'brl':
        return b'\x82' + (value(rest, labels) - at - 3 & 0xffff).to_bytes(2, 'little')
    if name in ('rep', 'sep'):
        n = value(rest[1:], labels)
        for bit, which in ((0x20, 'a'), (0x10, 'i')):
            if n & bit:
                wide[which] = 2 if name == 'rep' else 1
        return bytes([0xc2 if name == 'rep' else 0xe2, n])
    if name in ('mvn', 'mvp'):
        source, to = (value(part, labels) for part in rest.split(','))
        return bytes([0x54 if name == 'mvn' else 0x44, to, source])
    if rest[0] == '#':
        code, which = IMMEDIATE.get(name) or (GROUP[name] + 9, 'a')
        n = value(rest[1:], labels)
        assert not labels or -(1 << wide[which] * 8 - 1) <= n < 1 << wide[which] * 8, f'{name} {rest} does not fit'
        return bytes([code]) + (n & (1 << wide[which] * 8) - 1).to_bytes(wide[which], 'little')
    shape = re.fullmatch(r'([(\[]?)([^(\[,)\]]+)((?:,[xys])?[)\]]?(?:,[xys])?)', rest.replace(' ', ''))
    assert shape, f'{name} {rest}'
    around = shape[1] + shape[3]
    size = size or (1 if ',s' in around or around[:1] in ('(', '[') and name not in ('jmp', 'jsr') else 2)
    table = MAIN if name in GROUP else OTHER[name]
    assert around in table.get(size, ()), f'{name} {rest}: no such instruction'
    return bytes([table[size][around] + GROUP.get(name, 0)]) + (value(shape[2], labels) & (1 << size * 8) - 1).to_bytes(size, 'little')


def assemble(source, origin, symbols=None):
    """(bytes, labels)"""
    labels, far = None, set()
    for _ in range(12):
        code, found, wide, base, parts = bytearray(), dict(symbols or {}), {'a': 1, 'i': 2}, origin, 0
        for number, line in enumerate(source.splitlines(), 1):
            line = line.split(';')[0].strip()
            try:
                if not line:
                    continue
                if line[:4] == 'org ':
                    parts += 1
                    found[f'<{parts}>'], base = len(code), value(line[4:], None) - len(code)
                elif line[0] == '.':
                    wide[line[1]] = int(line[2:]) // 8
                elif line.endswith(':'):
                    assert line[:-1] not in found, f'{line} twice'
                    found[line[:-1]] = base + len(code)
                elif ' = ' in line:
                    name, text = line.split(' = ')
                    found[name.strip()] = value(text.strip(), {**(labels or {}), **found})
                elif line[:3] in ('db ', 'dw ', 'dl ', 'ds '):
                    if line[1] == 's':
                        code += bytes(value(line[3:].strip(), found))
                        continue
                    for part in re.findall(r'"[^"]*"|[^,]+', line[3:]):
                        part, size = part.strip(), ' bwl'.index(line[1])
                        code += part[1:-1].encode() if part[0] == '"' else (value(part, labels) & (1 << size * 8) - 1).to_bytes(size, 'little')
                else:
                    name, _, rest = line.partition(' ')
                    code += one(name, rest.strip(), base + len(code), wide, labels, far, number)
            except Exception as wrong:
                raise ValueError(f'line {number}: {line}: {wrong!r}') from wrong
        if found == labels:
            return bytes(code), labels
        labels = found
    raise ValueError('labels do not settle')
