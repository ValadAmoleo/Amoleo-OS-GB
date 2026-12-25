"""Print one 8 KB overlay with calls through the OS jump table (0200) resolved.
Usage: annotate.py <chunk file offset hex> <trampoline addr hex> [from to]"""
import re
import sys

d = open('out/GBCOS.BIN', 'rb').read()
chunk, tramp = sys.argv[1], sys.argv[2]
lo = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0xa000
hi = int(sys.argv[4], 16) if len(sys.argv) > 4 else 0xc000
pending = None
for line in open('out/gbcos.asm'):
    if not line.startswith(chunk):
        continue
    head, hexbytes, text = line.rstrip().split(None, 2)
    pc = int(head.split(':')[1], 16)
    m = re.match(r'ld hl,\$00([0-9a-f]{2})$', text)
    if m:
        pending = int(m.group(1), 16)
    m = re.match(r'ld de,\$02([0-9a-f]{2})$', text)
    if m:
        pending = int(m.group(1), 16)
    if text == f'call ${tramp}' and pending is not None:
        target = d[0x200 + pending] | d[0x201 + pending] << 8
        text += f'   ; os+{pending:02x} -> {target:04x}'
        pending = None
    if lo <= pc < hi:
        print(f'{pc:04x} {text}')
