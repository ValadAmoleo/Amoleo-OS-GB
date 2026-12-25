"""Where the EverDrive GBA Mini / X5 loader goes in the stock menu.

Shared by build_x5.py, which patches a local copy, and build_patcher.py, which
publishes the same bytes for the web patcher. None of this is Krikzz's code.
"""
import struct

# The stock menu this patch was written against.
STOCK_SHA256 = 'c6a8494d7c13e9fef4f96a09958d27eec1a63ccdef836e6e09b9399af30b8b39'
STUB, LIMIT, CALL, BROWSER = 0x847c, 0x8780, 0x439a, 0x30ec


def branch(at, to):
    """A Thumb bl from one file offset to another."""
    offset = to - (at + 4)
    return struct.pack('<HH', 0xf000 | ((offset >> 12) & 0x7ff), 0xf800 | ((offset >> 1) & 0x7ff))


def runs(stub):
    """(offset, bytes) to write into the stock menu."""
    if STUB + len(stub) > LIMIT:
        raise ValueError('stub does not fit')
    return [(CALL, branch(CALL, STUB)), (STUB, stub)]
