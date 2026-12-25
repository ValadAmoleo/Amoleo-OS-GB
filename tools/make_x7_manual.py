#!/usr/bin/env python3
"""Make the screens the X7 menu patch's manual viewer shows.

    python make_x7_manual.py --pages DIR --title "Tetris DX" --roms J:/Games --output OUT

DIR holds one picture per page (.png or .jpg), read in name order. Every game folder under
--roms whose name, without [tags], is --title gets its own copy, named by the djb2 hash of
the folder name as the cartridge art is:

    OUT/SYSTEM/SLOT/MANUALS/X7/<hash>/PAGE<page><mode>.BIN

page is 001 to 200. mode is C (Color, with line colours), S (Color, line colours off) or
G (original Game Boy). Each file holds a page's screens one after another, in the box
viewer's layout (see make_x7_box.py): first the whole page, then the zoomed screens, a
grid of 3 columns, row by row. C screens are 16 sectors, S 13 and G 12. MANPAGES.BIN in the
same folder is one sector: the number of pages, then each page's number of zoomed rows.
SNES mode's are in MANUALS/SNES/<hash>/ (see x7_snes_view.py).
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path

from PIL import Image

import gbc_art
import x7_snes_view
from make_x7_box import SCREEN_H, SCREEN_W, encode, encode_grey, encode_plain

READING_WIDTH, COLUMNS, MAX_ROWS, MAX_PAGES = 360, 3, 5, 200
ROW_STEP = 108          # zoomed screens overlap by at least 36 lines


def screens(page: Image.Image) -> list[Image.Image]:
    """The whole page, then the zoomed grid row by row, each 160 x 144."""
    page = page.convert("RGB")
    scale = min(SCREEN_W / page.width, SCREEN_H / page.height)
    small = page.resize((max(1, round(page.width * scale)), max(1, round(page.height * scale))),
                        Image.Resampling.LANCZOS)
    whole = Image.new("RGB", (SCREEN_W, SCREEN_H))
    whole.paste(small, ((SCREEN_W - small.width) // 2, (SCREEN_H - small.height) // 2))

    width = READING_WIDTH
    height = round(page.height * width / page.width)
    tallest = SCREEN_H + (MAX_ROWS - 1) * ROW_STEP
    if height > tallest:                     # a very tall page reads a little smaller
        width, height = round(width * tallest / height), tallest
    large = Image.new("RGB", (READING_WIDTH, max(SCREEN_H, height)))
    large.paste(page.resize((width, height), Image.Resampling.LANCZOS),
                ((READING_WIDTH - width) // 2, (large.height - height) // 2))
    rows = 1 + max(0, large.height - SCREEN_H + ROW_STEP - 1) // ROW_STEP
    out = [whole]
    for row in range(rows):
        y = row * (large.height - SCREEN_H) // max(1, rows - 1)
        for column in range(COLUMNS):
            x = column * (READING_WIDTH - SCREEN_W) // (COLUMNS - 1)
            out.append(large.crop((x, y, x + SCREEN_W, y + SCREEN_H)))
    return out


def page_files(page: Image.Image) -> tuple[dict[str, bytes], int]:
    """{mode: file} for one page, and its number of zoomed rows."""
    views = screens(page)
    files = {
        "C": b"".join(encode(view)[0] for view in views),
        "S": b"".join(encode_plain(view) for view in views),
        "G": b"".join(encode_grey(view)[0] for view in views),
    }
    return files, (len(views) - 1) // COLUMNS


def index_file(rows: list[int]) -> bytes:
    return bytes([len(rows), *rows]).ljust(512, b"\0")


def write(pages, folders: list[Path]) -> int:
    """Write the manual to each folder; pages is an iterable of pictures. SNES mode's goes to SNES in place of X7."""
    snes = [folder.parents[1] / "SNES" / folder.name for folder in folders]
    rows: list[int] = []
    pages = list(pages)[:MAX_PAGES]
    for number, page in enumerate(pages, 1):
        files, count = page_files(page)
        rows.append(count)
        for folder in folders:
            folder.mkdir(parents=True, exist_ok=True)
            for mode, data in files.items():
                (folder / f"PAGE{number:03d}{mode}.BIN").write_bytes(data)
        page = page.convert("RGB")
        x7_snes_view.write(snes, x7_snes_view.page_files(number, len(pages), x7_snes_view.whole(page), x7_snes_view.large(page, True)))
    if not rows:
        raise ValueError("no pages")
    for folder in folders:
        (folder / "MANPAGES.BIN").write_bytes(index_file(rows))
    return len(rows)


def folder_for(output: Path, game: str) -> Path:
    return output / "SYSTEM/SLOT/MANUALS/X7" / gbc_art.file_name(game)[:8]


def natural(path: Path):
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", path.name.casefold())]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pages", type=Path, required=True)
    parser.add_argument("--title", required=True, help="the game folder's name without [tags]")
    parser.add_argument("--roms", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pictures = sorted((p for p in args.pages.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")),
                      key=natural)
    games = sorted({p.parent.name for p in args.roms.rglob("*")
                    if p.suffix.lower() in (".gb", ".gbc")
                    and re.sub(r"\s*\[[^\]]*\]", "", p.parent.name).strip() == args.title
                    and p.stem == p.parent.name})
    if not games:
        sys.exit(f"no game folder called {args.title} under {args.roms}")
    if not pictures:
        sys.exit(f"no pages in {args.pages}")
    count = write((Image.open(p) for p in pictures), [folder_for(args.output, game) for game in games])
    print(f"{args.title}: {count} pages for {len(games)} folders")


if __name__ == "__main__":
    main()
