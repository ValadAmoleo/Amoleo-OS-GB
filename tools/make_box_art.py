#!/usr/bin/env python3
"""Makes SYSTEM/SLOT/BOXES/<system>/<game>.box files for "View box art".

Art is the LaunchBox Games Database's Box - Front, Back and Spine scans, found
through the index at https://github.com/Denarmo/launchbox-covers. A game is
matched by its exact title only; a face with no scan is left out (the viewer
draws it plain). Nothing is stretched from one face onto another, and the art is
not part of this repository: it is downloaded to --cache for your own card.

    python tools/make_box_art.py --card E:/ --cache D:/boxcache --only "Super Mario Advance"
    python tools/make_box_art.py --card E:/ --cache D:/boxcache            # every game
"""
import argparse
import json
import re
import struct
import subprocess
import sys
import unicodedata
from pathlib import Path

from PIL import Image

INDEX = "https://raw.githubusercontent.com/Denarmo/launchbox-covers/main/data/"
IMAGES = "https://images.launchbox-app.com/"
PLATFORMS = {
    "GBA": "nintendo-game-boy-advance",
    "GB": "nintendo-game-boy",
    "GBC": "nintendo-game-boy-color",
}
EXTENSIONS = {"GBA": (".gba", ".agb"), "GB": (".gb",), "GBC": (".gbc",)}
MAX_WIDTH, MAX_HEIGHT, MAX_DEPTH, COLOURS = 192, 192, 64, 112
TOP_COLOURS = 80
FACE_FILES = {"front": "front", "back": "back", "left": "spine", "right": "right", "top": "top", "bottom": "bottom"}
MAX_FILE = 0x1A000  # what the viewer can hold in memory
# Game code's last letter (GBA) to LaunchBox's region name.
REGIONS = {"E": "North America", "P": "Europe", "J": "Japan"}


def fetch(url: str, target: Path) -> bool:
    """curl, because the image host refuses Python's default user agent."""
    if target.is_file() and target.stat().st_size:
        return True
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(target.suffix + ".part")
    done = subprocess.run(["curl", "-sfL", "-m", "120", "-o", str(part), url]).returncode == 0
    if done:
        part.replace(target)
    else:
        part.unlink(missing_ok=True)
    return done


def key_of(title: str) -> str:
    """The index's title key."""
    text = unicodedata.normalize("NFKD", title.lower())
    text = "".join(c for c in text if not unicodedata.combining(c)).replace("&", " and ")
    text = re.sub(r"^the ", "", text.strip())
    text = re.sub(r", the\b", "", text)
    return re.sub(r"[^a-z0-9]", "", text)


def region_order(rom: Path, system: str) -> list[str]:
    own = None
    if system == "GBA":
        with rom.open("rb") as handle:
            own = REGIONS.get(handle.read(0xB0)[0xAF:0xB0].decode("ascii", "replace"))
    order = [own, "Europe", "World", "North America", "Japan", ""]
    return [r for i, r in enumerate(order) if r is not None and r not in order[:i]]


def pick(entries: list, regions: list[str]):
    for region in regions:
        for found, name in entries:
            if found == region:
                return region, name
    return (entries[0][0], entries[0][1]) if entries else (None, None)


def carts(card: Path):
    """The cart ROMs on a card: flat, or Games/<system>/<shelf>/<game>/<game>.<ext>."""
    for system, extensions in EXTENSIONS.items():
        base = card / "Games" / system
        if not base.is_dir():
            continue
        for rom in sorted(base.rglob("*")):
            if rom.suffix.lower() not in extensions or not rom.is_file() or rom.name.startswith("."):
                continue
            depth = len(rom.relative_to(base).parts)
            # deeper files are other versions of a cart, which share its box
            if depth == 1 or (depth == 3 and rom.stem.casefold() == rom.parent.name.casefold()):
                yield system, rom


class Index:
    def __init__(self, cache: Path):
        self.cache = cache / "index"
        self.buckets: dict = {}

    def bucket(self, kind: str, system: str, letter: str) -> dict:
        name = f"{kind}/{PLATFORMS[system]}/{letter}.json"
        if name not in self.buckets:
            target = self.cache / name
            ok = fetch(INDEX + name, target)
            self.buckets[name] = json.loads(target.read_text(encoding="utf-8")) if ok else {}
        return self.buckets[name]

    def faces(self, system: str, title: str, regions: list[str]):
        """Returns ({face: (region, file)}, id, name) or None."""
        key = key_of(title)
        if not key:
            return None
        letter = "0" if key[0].isdigit() else key[0]
        games = self.bucket("covers", system, letter).get(key)
        if not games:
            return None
        ident, name, fronts = games[0]
        others = self.bucket("faces", system, letter).get(str(ident), {})
        chosen = {}
        for face, entries in (("front", fronts), ("back", others.get("back", [])),
                              ("spine", others.get("spine", []))):
            region, image = pick(entries, regions)
            if image:
                chosen[face] = (region, image)
        return chosen, ident, name


def texels(image: Image.Image, size: tuple[int, int], first_index: int, colours: int) -> tuple[bytes, bytes]:
    """(palette, column-major indices) for one face."""
    width, height = size
    small = image.convert("RGB").resize(size, Image.LANCZOS)
    paletted = small.quantize(colours, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    raw = (paletted.getpalette() or [])[: colours * 3]
    raw += [0] * (colours * 3 - len(raw))
    palette = b"".join(struct.pack("<H", raw[i] >> 3 | (raw[i + 1] >> 3) << 5 | (raw[i + 2] >> 3) << 10)
                       for i in range(0, colours * 3, 3))
    pixels = paletted.load()
    data = bytes(first_index + pixels[x, y] for x in range(width) for y in range(height))
    return palette, data + (b"\0" if len(data) & 1 else b"")


BIG_SIDE = 480  # the close-up's longest side, at which back-cover text reads
BACKGROUND = 3 | 3 << 5 | 4 << 10


def build_big(images: dict, box: bytes) -> bytes:
    """The flat close-up faces, sized to match the box just built."""
    width, height, depth = box[4], box[5], box[6]
    sizes = [("front", width, height), ("right", depth, height), ("back", width, height),
             ("spine", depth, height), ("top", width, depth), ("bottom", width, depth)]
    head = bytearray(b"SBD1" + bytes(508))
    body = bytearray()
    for face, (name, across, down) in enumerate(sizes):
        image = images.get(name)
        if not image:
            continue
        scale = BIG_SIDE / max(width, height)
        scale = min(scale, max(image.size) / max(across, down))  # never enlarge a small scan
        w = min(BIG_SIDE, max(4, round(across * scale / 4) * 4))
        h = min(BIG_SIDE, max(2, round(down * scale / 2) * 2))
        small = image.convert("RGB").resize((w, h), Image.LANCZOS)
        paletted = small.quantize(255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        raw = (paletted.getpalette() or [])[: 255 * 3]
        raw += [0] * (255 * 3 - len(raw))
        palette = struct.pack("<H", BACKGROUND) + b"".join(
            struct.pack("<H", raw[i] >> 3 | (raw[i + 1] >> 3) << 5 | (raw[i + 2] >> 3) << 10)
            for i in range(0, 255 * 3, 3))
        head[4] |= 1 << face
        struct.pack_into("<HHI", head, 8 + face * 8, w, h, 512 + len(body))
        body += palette + bytes(p + 1 for p in paletted.tobytes())
        body += bytes(-len(body) % 512)
    return bytes(head + body)


def place_spine(images: dict) -> None:
    """A landscape box has its spine along the top, so the database's scan of
    one lies flat; a portrait one belongs on the left side."""
    spine = images.get("spine")
    if spine and spine.width > spine.height:
        del images["spine"]
        images.setdefault("top", spine)


def build(images: dict, tallest: int = MAX_HEIGHT) -> bytes:
    """images: {"front", and optionally "back", "spine" (left side), "right", "top", "bottom"}."""
    front = images["front"]
    ratio = front.width / front.height
    width, height = round(tallest * ratio), tallest
    if width > MAX_WIDTH:
        width, height = MAX_WIDTH, round(MAX_WIDTH / ratio)
    place_spine(images)
    spine = images.get("spine")
    top = images.get("top")
    if spine:
        depth = round(height * spine.width / spine.height)
    elif top:
        depth = round(width * top.height / top.width)
    else:  # a GBA box is 125 x 125 x 23 mm, whichever way round it sits
        depth = round(max(width, height) * 23 / 125)
    depth = max(4, min(MAX_DEPTH, depth))
    # An end needs a third run of the palette, so every face gets fewer colours.
    colours = TOP_COLOURS if images.get("top") or images.get("bottom") else COLOURS
    side = 16 + colours
    # face order in the file: front, right side, back, left side, top, bottom
    faces = [(front, (width, height), 16), (images.get("right"), (depth, height), side),
             (images.get("back"), (width, height), 16), (spine, (depth, height), side),
             (images.get("top"), (width, depth), 16 + 2 * colours),
             (images.get("bottom"), (width, depth), 16 + 2 * colours)]
    mask = sum(1 << i for i, (image, _, _) in enumerate(faces) if image)
    out = bytearray(b"SBX1" + bytes((width, height, depth, mask, colours)) + bytes(7))
    for image, size, first in faces:
        if image:
            palette, data = texels(image, size, first, colours)
            out += palette + data
    return bytes(out) if len(out) <= MAX_FILE else build(images, tallest - 8)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--card", type=Path, required=True, help="card root holding Games/")
    parser.add_argument("--cache", type=Path, required=True, help="where downloads are kept")
    parser.add_argument("--output", type=Path, help="write under this root instead of the card")
    parser.add_argument("--only", action="append", default=[], help="cart file name without extension")
    parser.add_argument("--faces", type=Path, help="your own scans for the --only games: a folder with "
                        "any of front, back, left, right, top, bottom (.png or .jpg)")
    parser.add_argument("--system", action="append", choices=sorted(PLATFORMS), help="only this system")
    parser.add_argument("--aliases", type=Path, help="JSON of {your title: the database's title}, for games "
                        "the database names differently")
    parser.add_argument("--skip-existing", action="store_true", help="leave games that already have a box")
    parser.add_argument("--dry", action="store_true", help="report matches; download no images, write nothing")
    args = parser.parse_args()
    if args.faces and not args.only:
        parser.error("--faces needs --only, so one box's scans never go to another game")
    index = Index(args.cache)
    wanted = {name.casefold() for name in args.only}
    aliases = json.loads(args.aliases.read_text(encoding="utf-8")) if args.aliases else {}
    aliases = {key_of(mine): theirs for mine, theirs in aliases.items()}
    counts = {"written": 0, "no match": 0, "no front": 0, "failed": 0}
    for system, rom in carts(args.card):
        stem = rom.stem
        if wanted and stem.casefold() not in wanted:
            continue
        if args.system and system not in args.system:
            continue
        out = (args.output or args.card) / "SYSTEM" / "SLOT" / "BOXES" / system / (stem + ".box")
        if args.skip_existing and out.is_file() and out.with_suffix(".big").is_file():
            continue
        title = re.sub(r"\s*\[[^\]]*\]", "", stem)
        title = aliases.get(key_of(title), title)
        own = {}
        if args.faces:  # your scans win over the database, face by face
            own = {key: path for name, key in FACE_FILES.items()
                   for path in (args.faces / f"{name}.png", args.faces / f"{name}.jpg") if path.is_file()}
        found = index.faces(system, title, region_order(rom, system))
        if not found and "front" in own:
            found = {}, 0, "no database entry"
        if not found:
            counts["no match"] += 1
            print(f"no match   {system} {stem}")
            continue
        chosen, ident, name = found
        if "front" not in chosen and "front" not in own:
            counts["no front"] += 1
            print(f"no front   {system} {stem}")
            continue
        summary = ", ".join([f"{face} {region or 'unknown region'}" for face, (region, _) in chosen.items() if face not in own]
                            + [f"{face} from {path.name}" for face, path in own.items()])
        print(f"{'would make' if args.dry else 'make'}  {system} {stem}  <- {name} (#{ident}): {summary}")
        if args.dry:
            continue
        images = {}
        for face, (_, image) in chosen.items():
            if face in own:
                continue
            target = args.cache / "images" / image
            if fetch(IMAGES + image, target):
                images[face] = Image.open(target)
        images.update((face, Image.open(path)) for face, path in own.items())
        if "front" not in images:
            counts["failed"] += 1
            print(f"download failed  {system} {stem}")
            continue
        try:
            box = build(images)
            big = build_big(images, box)
        except OSError as error:  # a truncated or odd image must not end the run
            counts["failed"] += 1
            print(f"bad image  {system} {stem}: {error}")
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        out.with_suffix(".big").write_bytes(big)
        out.write_bytes(box)
        counts["written"] += 1
    print(counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
