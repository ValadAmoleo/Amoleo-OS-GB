"""A very small SM83 assembler: the inverse of sm83.decode, plus labels.

Source is one instruction per line, `;` comments, `name:` labels. Operands may be
numbers ($hex or decimal) or label expressions such as `buf+4`. `db "text",0` and
`dw label,$1234` work. Jumps are made `jr`, or `jp` when that is too far."""
import re

from sm83 import decode


def _templates():
    """'ld hl,#' -> (opcode bytes, operand kind)"""
    table = {}
    for op in range(256):
        if op == 0xcb:
            for sub in range(256):
                table[decode(bytes([0xcb, sub]), 0, 0)[1]] = (bytes([0xcb, sub]), None)
            continue
        length, text = decode(bytes([op, 0x5a, 0xa5]), 0, 0x1000)
        if text.startswith('db '):
            continue
        if length == 3:
            table[text.replace('$a55a', '#')] = (bytes([op]), 'word')
        elif text.startswith('jr'):
            table[text.replace('$105c', '#')] = (bytes([op]), 'rel')
        elif text.startswith('ldh') and '$ff5a' in text:
            table[text.replace('$ff5a', '#')] = (bytes([op]), 'high')
        elif length == 2 and '$5a' in text:
            table[text.replace('$5a', '#')] = (bytes([op]), 'byte')
        else:
            table.setdefault(text, (bytes([op]), None))
    return table


TABLE = _templates()


def _value(expr, labels):
    total = 0
    for sign, term in re.findall(r'([+-]?)\s*([^+-]+)', expr):
        term = term.strip()
        if term.startswith('$'):
            n = int(term[1:], 16)
        elif term.isdigit():
            n = int(term)
        else:
            n = labels[term] if labels is not None else 0
        total += -n if sign == '-' else n
    return total


def _match(line):
    if line in TABLE:
        return (*TABLE[line], None)
    for text, (opcode, kind) in TABLE.items():
        if '#' not in text:
            continue
        head, tail = text.split('#')
        if line.startswith(head) and line.endswith(tail) and len(line) > len(head) + len(tail):
            expr = line[len(head):len(line) - len(tail)]
            if ',' in expr or '[' in expr or expr in ('a', 'b', 'c', 'd', 'e', 'h', 'l', 'hl', 'de', 'bc', 'sp') or expr.startswith('sp+'):
                continue
            return opcode, kind, expr
    raise ValueError(f'cannot assemble: {line}')


def assemble(source, origin, symbols=None):
    """Return (code, labels). symbols are outside addresses and constants."""
    lines = [line.split(';')[0].strip() for line in source.splitlines()]
    labels = None
    known = dict(symbols or {})
    far = set()                              # lines whose jr has to be a jp
    settled = False
    while not settled:                       # the first pass finds the labels
        settled = labels is not None
        code, found = bytearray(), dict(known)
        for number, line in enumerate(lines):
            if not line:
                continue
            if line.endswith(':'):
                found[line[:-1]] = origin + len(code)
                continue
            if line.startswith('db '):
                for part in re.findall(r'"[^"]*"|[^,]+', line[3:]):
                    part = part.strip()
                    if part.startswith('"'):
                        code += part[1:-1].encode('ascii')
                    elif part:
                        code.append(_value(part, labels) & 0xff)
                continue
            if line.startswith('dw '):
                for part in line[3:].split(','):
                    code += (_value(part.strip(), labels) & 0xffff).to_bytes(2, 'little')
                continue
            jump = re.match(r'j[pr] ((?:n?[zc],)?[a-z_]\w*(?:[+-]\d+)?)$', line)
            if jump and jump[1] != 'hl':
                line = ('jp ' if number in far else 'jr ') + jump[1]
            opcode, kind, expr = _match(line)
            code += opcode
            if kind is None:
                continue
            value = _value(expr, labels)
            if kind == 'word':
                code += (value & 0xffff).to_bytes(2, 'little')
            elif kind == 'rel':
                offset = value - (origin + len(code) + 1) if labels is not None else 0
                if not -128 <= offset <= 127:
                    far.add(number)
                    settled = False
                code.append(offset & 0xff)
            elif kind == 'high':
                code.append(value & 0xff)
            else:
                code.append(value & 0xff)
        settled = settled and labels == found
        labels = found
    return bytes(code), labels
