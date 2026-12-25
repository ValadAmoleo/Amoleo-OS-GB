#!/usr/bin/env python3
"""Makes SYSTEM/SLOT/MANUALS/<system>/<game>.man from scans of a booklet.

Give a folder of page images, named so that they sort in reading order. A scan
much wider than it is tall is taken to be two facing pages and split down the
middle. The scans are your own business: none are part of this repository.

    python tools/make_manual.py --card E:/ --pages D:/scans/manual --only "Super Mario Advance"
"""
import argparse
import re
import struct
import sys
from pathlib import Path

from PIL import Image

from make_box_art import carts

PAGE_WIDTH, MAX_SIDE, MAX_PAGES = 360, 480, 200  # 360 wide: body text just reads
BACKGROUND = 3 | 3 << 5 | 4 << 10
SPREAD = 2.0  # wider than this many heights is two pages


def pages_of(folder: Path):
    def order(path: Path):
        return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path.name.casefold())]

    for path in sorted(folder.iterdir(), key=order):
        if path.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        image = Image.open(path).convert("RGB")
        if image.width > image.height * SPREAD:
            yield image.crop((0, 0, image.width // 2, image.height))
            yield image.crop((image.width // 2, 0, image.width, image.height))
        else:
            yield image


def block(image: Image.Image, width: int, height: int = MAX_SIDE) -> tuple[int, int, bytes]:
    """(width, height, palette and texels). Colour 0 surrounds a small page."""
    scale = min(width / image.width, height / image.height, 1)
    w = max(4, round(image.width * scale / 4) * 4)
    h = min(height, max(2, round(image.height * scale / 2) * 2))
    paletted = image.resize((w, h), Image.LANCZOS).quantize(255, method=Image.Quantize.MEDIANCUT,
                                                            dither=Image.Dither.NONE)
    raw = (paletted.getpalette() or [])[: 255 * 3]
    raw += [0] * (255 * 3 - len(raw))
    palette = struct.pack("<H", BACKGROUND) + b"".join(
        struct.pack("<H", raw[i] >> 3 | (raw[i + 1] >> 3) << 5 | (raw[i + 2] >> 3) << 10)
        for i in range(0, 255 * 3, 3))
    return w, h, palette + bytes(p + 1 for p in paletted.tobytes())


def build(images: list, width: int = PAGE_WIDTH) -> bytes:
    if not 0 < len(images) <= MAX_PAGES:
        raise ValueError(f"a manual has 1 to {MAX_PAGES} pages, not {len(images)}")
    start = (8 + 16 * len(images) + 511) // 512 * 512
    table, body = bytearray(), bytearray()
    for image in images:
        for w, h, data in (block(image, 240, 160), block(image, width)):  # whole, then to read
            table += struct.pack("<HHI", w, h, start + len(body))
            body += data
            body += bytes(-len(body) % 512)
    head = b"SBM2" + struct.pack("<HH", len(images), 0) + table
    return bytes(head + bytes(start - len(head)) + body)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--card", type=Path, required=True, help="card root holding Games/")
    parser.add_argument("--pages", type=Path, required=True, help="folder of this manual's page images")
    parser.add_argument("--only", action="append", required=True, help="cart file name without extension")
    parser.add_argument("--output", type=Path, help="write under this root instead of the card")
    parser.add_argument("--width", type=int, default=PAGE_WIDTH, help="page width in pixels, 240 to 480")
    args = parser.parse_args()
    if not 240 <= args.width <= MAX_SIDE:
        parser.error("--width is 240 to 480")
    wanted = {name.casefold() for name in args.only}
    found = [(system, rom) for system, rom in carts(args.card) if rom.stem.casefold() in wanted]
    if not found:
        parser.error("none of the --only games is on the card")
    manual = build(list(pages_of(args.pages)), args.width)
    for system, rom in found:
        out = (args.output or args.card) / "SYSTEM" / "SLOT" / "MANUALS" / system / (rom.stem + ".man")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(manual)
        print(f"wrote {out} ({struct.unpack_from('<H', manual, 4)[0]} pages, {len(manual) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
