"""Tiny SM83 disassembler. Usage: sm83.py rom.bin > out.asm
Bank 0 at 0000, every later 16K bank shown at 4000. Lines: bank:addr bytes mnemonic"""
import sys

R = ['b', 'c', 'd', 'e', 'h', 'l', '[hl]', 'a']
RP = ['bc', 'de', 'hl', 'sp']
RP2 = ['bc', 'de', 'hl', 'af']
CC = ['nz', 'z', 'nc', 'c']
ALU = ['add', 'adc', 'sub', 'sbc', 'and', 'xor', 'or', 'cp']
ROT = ['rlc', 'rrc', 'rl', 'rr', 'sla', 'sra', 'swap', 'srl']
BAD = {0xD3, 0xDB, 0xDD, 0xE3, 0xE4, 0xEB, 0xEC, 0xED, 0xF4, 0xFC, 0xFD}


def decode(d, i, pc):
    op = d[i]
    n = d[i + 1] if i + 1 < len(d) else 0
    nn = n | ((d[i + 2] if i + 2 < len(d) else 0) << 8)
    x, y, z = op >> 6, (op >> 3) & 7, op & 7
    p, q = y >> 1, y & 1
    rel = (pc + 2 + (n - 256 if n > 127 else n)) & 0xFFFF
    if op in BAD:
        return 1, f'db ${op:02x}'
    if op == 0xCB:
        x, y, z = n >> 6, (n >> 3) & 7, n & 7
        if x == 0:
            return 2, f'{ROT[y]} {R[z]}'
        return 2, f'{["", "bit", "res", "set"][x]} {y},{R[z]}'
    if x == 1:
        return 1, 'halt' if op == 0x76 else f'ld {R[y]},{R[z]}'
    if x == 2:
        return 1, f'{ALU[y]} {R[z]}'
    if x == 0:
        if z == 0:
            if y == 0: return 1, 'nop'
            if y == 1: return 3, f'ld [${nn:04x}],sp'
            if y == 2: return 2, 'stop'
            if y == 3: return 2, f'jr ${rel:04x}'
            return 2, f'jr {CC[y - 4]},${rel:04x}'
        if z == 1:
            return (3, f'ld {RP[p]},${nn:04x}') if q == 0 else (1, f'add hl,{RP[p]}')
        if z == 2:
            m = ['[bc]', '[de]', '[hl+]', '[hl-]'][p]
            return 1, f'ld {m},a' if q == 0 else f'ld a,{m}'
        if z == 3:
            return 1, f'{"inc" if q == 0 else "dec"} {RP[p]}'
        if z == 4: return 1, f'inc {R[y]}'
        if z == 5: return 1, f'dec {R[y]}'
        if z == 6: return 2, f'ld {R[y]},${n:02x}'
        return 1, ['rlca', 'rrca', 'rla', 'rra', 'daa', 'cpl', 'scf', 'ccf'][y]
    if z == 0:
        if y < 4: return 1, f'ret {CC[y]}'
        if y == 4: return 2, f'ldh [$ff{n:02x}],a'
        if y == 5: return 2, f'add sp,${n:02x}'
        if y == 6: return 2, f'ldh a,[$ff{n:02x}]'
        return 2, f'ld hl,sp+${n:02x}'
    if z == 1:
        if q == 0: return 1, f'pop {RP2[p]}'
        return 1, ['ret', 'reti', 'jp hl', 'ld sp,hl'][p]
    if z == 2:
        if y < 4: return 3, f'jp {CC[y]},${nn:04x}'
        if y == 4: return 1, 'ldh [c],a'
        if y == 5: return 3, f'ld [${nn:04x}],a'
        if y == 6: return 1, 'ldh a,[c]'
        return 3, f'ld a,[${nn:04x}]'
    if z == 3:
        if y == 0: return 3, f'jp ${nn:04x}'
        return 1, 'di' if y == 6 else 'ei'
    if z == 4: return 3, f'call {CC[y]},${nn:04x}'
    if z == 5:
        return (1, f'push {RP2[p]}') if q == 0 else (3, f'call ${nn:04x}')
    if z == 6: return 2, f'{ALU[y]} ${n:02x}'
    return 1, f'rst ${y * 8:02x}'


if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    for seg,(off,size,base) in enumerate([(0,0x4000,0),(0x4000,0x4000,0x4000)]+[(o,0x2000,0xa000) for o in range(0x8000,len(d),0x2000)]):
        i=off
        while i<off+size:
            pc=base+i-off
            ln,text=decode(d,i,pc)
            print(f'{off:05x}:{pc:04x}  {d[i:i+ln].hex():<6}  {text}')
            i+=ln
