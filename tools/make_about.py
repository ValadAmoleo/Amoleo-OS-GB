#!/usr/bin/env python3
"""Makes the files behind "About this game": year, publisher, genre, players, a description and screenshots.

    python tools/make_about.py --card E:/ --cache D:/aboutcache                 # GBA cartridges
    python tools/make_about.py --card E:/ --cache D:/aboutcache --target x7     # EverDrive GB X7
    python tools/make_about.py --card E:/ --text D:/mytext --only "Tetris"      # only your own words

The facts and descriptions come from the LaunchBox Games Database (Metadata.zip, about 110 MB,
downloaded once to --cache), and how Game Boy games are played together from Wikipedia's list of
them. A game is matched by its title. They are not part of this repository: they are for your own
card. --text is a folder of your own files, <game>.txt, laid out as the ones this makes; what they
say replaces what the database says, a line at a time, and a title is the one to look up:

    Title: Tetris
    Year: 1989
    Publisher: Nintendo
    Genre: Puzzle
    Players: 1-2
    Multiplayer: Link cable, a cartridge each

    The description, after an empty line.

Screenshots come from the same database, up to three a game: the title screen and two of the game.
They are kept in --cache too. --pictures is a folder of your own, <game>/*.png or .jpg, shown in name
order instead of those. See about_pictures.py.

GBA cartridges read SYSTEM/SLOT/ABOUT/<GBA|GB|GBC>/<game>.txt and wrap it themselves, so it can be
edited on the card. The GB X7 reads SYSTEM/SLOT/MANUALS/X7/<hash>/GAMEINFO.TXT, which has 512 bytes for
each page, already laid out in lines of 20. Its SNES mode has pictures of the pages instead (x7_snes_view.py), in MANUALS/SNES.
Copyright 2026. GPL-3.0-or-later.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import subprocess
import sys
import textwrap
import unicodedata
import xml.etree.ElementTree as ElementTree
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import about_pictures
import gbc_art
import x7_snes_view
from make_box_art import carts, fetch, key_of

SOURCE = "https://gamesdb.launchbox-app.com/Metadata.zip"
TOGETHER = "https://en.wikipedia.org/w/index.php?title=List_of_multiplayer_Game_Boy_games&action=raw"
PLATFORMS = {"Nintendo Game Boy": "GB", "Nintendo Game Boy Color": "GBC", "Nintendo Game Boy Advance": "GBA"}
FIELDS = "Title", "Year", "Publisher", "Developer", "Genre", "Players", "Co-op", "Multiplayer"
LENGTH, MAX_FILE = 600, 4000            # of a description, and what the GBA menus read
X7_WIDTH, X7_ROWS, X7_PAGES = 20, 15, 9
PLAIN = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2026": "...",
                       "\u2022": "-", "\u25cf": "-", "\u00b7": "-", "\u00d7": "x", "\u00a0": " ", "\u00df": "ss", "\u00e6": "ae", "\u00c6": "AE", "\u0153": "oe",
                       "\u00f8": "o", "\u00d8": "O", "\u00bd": "1/2", "\u2212": "-", "\u00b4": "'", "`": "'"})


def ascii_text(text: str) -> str:
    """The menus' fonts have ASCII only. What has no likeness in it is left out."""
    text = unicodedata.normalize("NFKD", text.translate(PLAIN))
    return "".join(c for c in text if c == "\n" or " " <= c <= "~")


def shorten(text: str, length: int) -> str:
    """Whole sentences up to length; a first sentence longer than that is cut at a word."""
    paragraphs = [re.sub(r"\s+", " ", ascii_text(p)).strip() for p in re.split(r"\r?\n\s*\r?\n|\r?\n(?=\s*[-*])", text)]
    text = "\n".join(p for p in paragraphs if p)
    if len(text) <= length:
        return text
    # a full stop ends a sentence unless it is after an initial or a short title
    ends = [m.end() for m in re.finditer(r"(?<!\bMr)(?<!\bDr)(?<!\bMrs)(?<!\bvs)(?<!\bSt)(?<!\b[A-Z])[.!?][\"')]*(?=\s|$)", text[:length + 1])
            if m.end() <= length]
    if ends and ends[-1] >= length // 4:
        return text[:ends[-1]]
    return text[:length - 3].rsplit(None, 1)[0].rstrip(",;:-") + "..."


# ------------------------------------------------------------------ the database

def read_database(archive: Path) -> list[dict]:
    """The three handhelds' games. The whole file is half a gigabyte, so it is read as a stream."""
    games, names, pictures = [], {}, {}
    with zipfile.ZipFile(archive) as z, z.open("Metadata.xml") as handle:
        events = ElementTree.iterparse(handle, events=("start", "end"))
        _, root = next(events)
        for event, element in events:
            if event == "start" or element.tag not in ("Game", "GameAlternateName", "GameImage"):
                continue
            found = {child.tag: child.text for child in element}
            if element.tag == "GameAlternateName":
                names.setdefault(found.get("DatabaseID"), []).append(found.get("AlternateName") or "")
            elif element.tag == "GameImage":
                kind = (found.get("Type") or "").removeprefix("Screenshot - ")
                if kind in ("Game Title", "Gameplay") and found.get("FileName"):
                    pictures.setdefault(found.get("DatabaseID"), []).append([kind, found.get("Region") or "", found["FileName"]])
            elif found.get("Platform") in PLATFORMS:
                games.append(found)
            root.clear()
    keep = "Name", "ReleaseDate", "ReleaseYear", "Overview", "MaxPlayers", "Cooperative", "ReleaseType", "Genres", "Developer", "Publisher"
    return [{**{k: g[k] for k in keep if g.get(k)}, "System": PLATFORMS[g["Platform"]],
             "Others": names.get(g.get("DatabaseID"), []), "Pictures": pictures.get(g.get("DatabaseID"), [])} for g in games]


class Database:
    def __init__(self, cache: Path):
        archive, small = cache / "launchbox" / "Metadata.zip", cache / "launchbox" / "handhelds-2.json"
        if not archive.is_file():
            print("downloading the LaunchBox Games Database, about 110 MB", file=sys.stderr)
        if not fetch(SOURCE, archive):
            raise OSError(f"could not download {SOURCE}")
        if not small.is_file() or small.stat().st_mtime < archive.stat().st_mtime:
            small.write_text(json.dumps(read_database(archive)), encoding="utf-8")
        self.load(json.loads(small.read_text(encoding="utf-8")))
        wiki = cache / "wikipedia" / "multiplayer-game-boy.txt"
        self.ways = read_together(wiki.read_text(encoding="utf-8")) if fetch(TOGETHER, wiki) else {}

    def load(self, games: list[dict]):
        self.names, self.others, self.starts = {}, {}, {}
        for game in sorted(games, key=lambda g: g.get("ReleaseType") != "Released"):
            system, key = game["System"], key_of(game["Name"])
            self.names.setdefault((system, key), game)
            for other in game["Others"]:
                if key_of(other):
                    self.others.setdefault((system, key_of(other)), game)
            # "Metroid II" for "Metroid II: Return of Samus", "Pokemon Ruby" for "Pokemon Ruby Version"
            for end in () if game.get("ReleaseType") == "ROM Hack" else re.finditer(r"\s*(?::| - |\bVersion$)", game["Name"]):
                self.starts.setdefault((system, key_of(game["Name"][:end.start()])), {}).setdefault(key, game)

    def find(self, system: str, title: str):
        """(game, []), or (game, [its name]) when only its start matched, or (None, [names it could be])."""
        key = key_of(title)
        if not key:
            return None, []
        for near in {"GB": ("GB", "GBC"), "GBC": ("GBC", "GB")}.get(system, (system,)):
            game = self.names.get((near, key)) or self.others.get((near, key))
            if game:
                return game, []
        found = list(self.starts.get((system, key), {}).values())
        return found[0] if len(found) == 1 else None, [game["Name"] for game in found]


def read_together(text: str) -> dict[str, set[str]]:
    """{title key: ways to play together} from the wiki text: link, four (the adapter), super, same."""
    out, way = {}, None
    for line in text.splitlines():
        if line.startswith("==") and not line.startswith("==="):
            way = next((w for word, w in (("Two-player", "link"), ("Four-player", "four"), ("same Game Boy", "same")) if word in line), None)
        if not way or not line.startswith("*"):
            continue
        line = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", line[1:])
        here = "super" if "only with the use of Super Game Boy" in line else way
        title, _, rest = line.partition("(")
        named = [title] + re.findall(r"''+(.+?)''+", rest)         # its other name, in brackets
        for name in named:
            key = key_of(name.replace("''", "").strip(" :"))
            if key:
                out.setdefault(key, set()).add(here)
    return out


def together(about: dict[str, str], ways: set[str]):
    """Adds how a game is played together, and more players if that takes more."""
    said = [words for way, words in (("same", "Sharing one Game Boy"), ("link", "Link cable"),
                                     ("four", "Four Player Adapter for up to 4"), ("super", "Super Game Boy for up to 4")) if way in ways]
    if not said:
        return
    about["Multiplayer"] = "; ".join(said)
    most = 4 if ways & {"four", "super"} else 2
    if int(about.get("Players", "1").split("-")[-1]) < most:
        about["Players"] = f"1-{most}"


def facts(game: dict) -> dict[str, str]:
    out = {"Title": game["Name"], "Year": (game.get("ReleaseDate") or game.get("ReleaseYear") or "")[:4],
           "Publisher": game.get("Publisher", ""), "Developer": game.get("Developer", ""),
           "Genre": game.get("Genres", "").replace(";", ","), "about": game.get("Overview", "")}
    most = game.get("MaxPlayers", "")
    if most.isdigit() and int(most) > 0:
        out["Players"] = "1" if int(most) == 1 else f"1-{int(most)}"
        if int(most) > 1 and game.get("Cooperative") == "true":     # false may only mean nobody said
            out["Co-op"] = "Yes"
    return out


# ------------------------------------------------------------------ the files

def parse(text: str) -> dict[str, str]:
    """A file as this makes them, or one written by hand."""
    out, lines = {}, text.replace("\r", "").lstrip("\ufeff\n").split("\n")
    known = {name.casefold(): name for name in FIELDS}
    while lines and lines[0].strip():
        name, colon, value = lines[0].partition(":")
        if not colon or name.strip().casefold() not in known:
            break                           # the description, with no empty line before it
        out[known[name.strip().casefold()]] = value.strip()
        lines.pop(0)
    about = "\n".join(lines).strip()
    return {**out, "about": about} if about else out


def tidy(about: dict[str, str], length: int) -> dict[str, str]:
    out = {name: re.sub(r"\s+", " ", ascii_text(about.get(name, ""))).strip() for name in FIELDS}
    out = {name: value for name, value in out.items() if value}
    text = shorten(about.get("about", ""), length)
    return {**out, "about": text} if text else out


def slot_file(about: dict[str, str]) -> bytes:
    head = "".join(f"{name}: {about[name]}\n" for name in FIELDS if name in about)
    return (head + "\n" + about.get("about", "") + "\n").encode("ascii")[:MAX_FILE]


def x7_lines(about: dict[str, str]) -> list[list[str]]:
    """What must stay together, as lines of 20: each fact, then each paragraph's lines one by one."""
    out = []
    for name in FIELDS[1:]:
        if name in about:
            whole = f"{name}: {about[name]}"
            if len(whole) <= X7_WIDTH:
                out.append([whole])
            else:
                out.append([f"{name}:"] + textwrap.wrap(about[name], X7_WIDTH - 1, initial_indent=" ", subsequent_indent=" ")[:4])
    if out and "about" in about:
        out.append([""])
    for paragraph in about.get("about", "").split("\n"):
        out += [[line] for line in textwrap.wrap(paragraph, X7_WIDTH)]
    return out


def x7_file(about: dict[str, str], pictures: int = 0) -> bytes:
    """512 bytes a page: how many pages there are and, if there are any, pictures, a digit each;
    then the title, the page's lines, and spaces after a 0. At most 9 with the pictures."""
    pages, page = [], []
    for block in x7_lines(about):
        if len(page) + len(block) > X7_ROWS:
            pages.append(page)
            page = []
        if page or block != [""]:
            page += block
    if page or not pages:
        pages.append(page)
    pages = pages[:X7_PAGES - pictures]
    head = f"{len(pages)}{pictures or ''}\n".encode("ascii")
    title = about.get("Title", "About this game")[:X7_WIDTH].strip().center(X7_WIDTH).rstrip()
    out = b""
    for page in pages:
        text = "\n".join([title, ""] + page).encode("ascii")
        out += (head + text + b"\0").ljust(512, b" ")
    return out


def plain(name: str) -> str:
    return re.sub(r"\s*\[[^\]]*\]", "", name).strip()


def linked(folder: Path) -> bool:
    return any(folder.glob("[[]Link Cable Supported*.txt"))


def fetched(cache: Path, games: list[dict]) -> dict[str, Path]:
    """{file name: where it is} for the screenshots of these games worth looking at."""
    names = {name for game in games for kind in about_pictures.wanted(game.get("Pictures", [])) for name in kind if re.fullmatch(r"[\w.-]+", name)}
    where = {name: cache / "launchbox" / "pictures" / name for name in sorted(names)}
    new = [name for name, path in where.items() if not path.is_file()]
    if new:
        print(f"downloading {len(new)} screenshots", file=sys.stderr)
        where[new[0]].parent.mkdir(parents=True, exist_ok=True)
    for start in range(0, len(new), 100):
        some = [name for name in new[start:start + 100]]
        lines = [f'url = "{about_pictures.HOST}{name}"\noutput = "{(where[name].parent / name).as_posix()}.part"' for name in some]
        done = subprocess.run(["curl", "-sfL", "-m", "120", "--parallel", "--parallel-max", "6", "-w", "%{exitcode} %{url}\\n", "-K", "-"],
                              input="\n".join(lines), capture_output=True, encoding="utf-8")
        whole = {line[2:].rsplit("/", 1)[-1] for line in done.stdout.splitlines() if line.startswith("0 ")}
        for name in some:
            part = where[name].with_name(name + ".part")
            if name in whole and part.is_file():
                part.replace(where[name])
            part.unlink(missing_ok=True)
        print(f"{min(start + 100, len(new))} of {len(new)}", file=sys.stderr)
    return {name: path for name, path in where.items() if path.is_file()}


def picture_files(jobs: list[tuple]) -> list[dict[str, bytes]]:
    if len(jobs) < 8:
        return [about_pictures.made(job) for job in jobs]
    with ProcessPoolExecutor(min(8, max(1, (os.cpu_count() or 2) // 2))) as pool:
        return list(pool.map(about_pictures.made, jobs, chunksize=4))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--card", type=Path, required=True, help="card root holding Games/")
    parser.add_argument("--cache", type=Path, help="where the database is kept; without it only --text is used")
    parser.add_argument("--text", type=Path, help="folder of your own <game>.txt files")
    parser.add_argument("--only", action="append", help="game name without extension or [tags]")
    parser.add_argument("--output", type=Path, help="write under this root instead of the card")
    parser.add_argument("--target", choices=("slot", "x7"), default="slot", help="GBA cartridges, or the EverDrive GB X7")
    parser.add_argument("--length", type=int, default=LENGTH, help=f"longest description, in letters ({LENGTH})")
    parser.add_argument("--screenshots", type=int, default=3, help="most a game has, 0 to 5 (3)")
    parser.add_argument("--pictures", type=Path, help="folder of your own screenshots, <game>/*.png or .jpg")
    args = parser.parse_args()
    if not 0 <= args.screenshots <= about_pictures.MOST:
        parser.error(f"--screenshots is 0 to {about_pictures.MOST}")
    if not args.cache and not args.text:
        parser.error("give --cache, --text or both")
    if not 40 <= args.length <= 3000:
        parser.error("--length is 40 to 3000")
    shots = {p.name.casefold(): sorted(q for q in p.iterdir() if q.suffix.lower() in (".png", ".jpg", ".jpeg"))
             for p in args.pictures.iterdir() if p.is_dir()} if args.pictures else {}
    own = {p.stem.casefold(): p for p in args.text.glob("*.txt")} if args.text else {}
    wanted = {name.casefold() for name in args.only or ()}
    games = [(system, rom) for system, rom in carts(args.card) if args.target == "slot" or system != "GBA"]
    if wanted:
        games = [(s, rom) for s, rom in games if {rom.stem.casefold(), plain(rom.stem).casefold()} & wanted]
    if not games:
        parser.error("no such games on the card")
    base = Database(args.cache) if args.cache else None
    root, ready, missing, notes = (args.output or args.card) / "SYSTEM" / "SLOT", [], [], {}
    for system, rom in games:
        title, about = plain(rom.stem), {}
        mine = {}                               # your own words win, the whole name's most of all
        for name in (title, rom.stem):
            if name.casefold() in own:
                mine.update(parse(own[name.casefold()].read_text(encoding="utf-8")))
        found, maybe = None, []
        for name in dict.fromkeys((mine.get("Title", title), re.sub(r"\s*\([^)]*\)$", "", title))):   # "(Beta)" too
            if base and not found:
                found, maybe = base.find(system, name)
        if found:
            about = facts(found)
        own_folder = rom.parent.name.casefold() == rom.stem.casefold()
        if maybe:
            notes[title] = f"{title}: " + ("taken to be " if found else "not used, as it could be ") + " or ".join(map(ascii_text, maybe))
        ways = set(base.ways.get(key_of(title), ())) if base and system == "GB" else set()
        if own_folder and linked(rom.parent):
            ways.add("link")
        together(about, ways)
        about.update(mine)
        about = tidy(about, args.length)
        mine = shots.get(rom.stem.casefold()) or shots.get(title.casefold()) or []
        if not set(about) - {"Title"} and not mine:
            missing.append(f"{system}/{title}")
            continue
        folder = rom.parent.name if own_folder else rom.stem
        ready.append((system, rom.stem, folder, {**about, "Title": ascii_text(title)}, found or {}, mine))
    x7, jobs = args.target == "x7", []
    where = fetched(args.cache, [game for *_, game, mine in ready if not mine]) if args.cache and args.screenshots else {}
    for system, _, _, _, game, mine in ready:
        titles, plays = ([where[name] for name in kind if name in where] for kind in about_pictures.wanted(game.get("Pictures", [])))
        jobs.append((titles, plays, mine, system, args.screenshots, game.get("System") == "GB", x7))
    alike = list(dict.fromkeys(tuple(map(tuple, job[:3])) + job[3:] for job in jobs))      # a game's versions share theirs
    files = dict(zip(alike, picture_files(alike)))
    pictured = 0
    for (system, stem, folder, about, _, _), job in zip(ready, jobs):
        pictures = files[tuple(map(tuple, job[:3])) + job[3:]]
        pictured += bool(pictures)
        if x7:
            out = root / "MANUALS" / "X7" / gbc_art.file_name(folder)[:8]
            for old in out.glob("PAGE20[1-9]?.BIN") if out.is_dir() else ():
                if old.name not in pictures:
                    old.unlink()
            snes = root / "MANUALS" / "SNES" / out.name           # SNES mode's: each in a folder of its own
            shots = {name: data for name, data in pictures.items() if "/" in name}
            pictures = {name: data for name, data in pictures.items() if "/" not in name}
            shown, pages = len(shots), x7_snes_view.text_pages(about["Title"], [(name, about[name]) for name in FIELDS[1:] if name in about],
                                                                   about.get("about", "").split("\n") if "about" in about else [], len(shots))
            for n, page in enumerate(pages):
                pictures[f"PAGE{x7_snes_view.SHOTS + n}/SCREEN00.BIN"] = x7_snes_view.encode(page, len(pages) + shown, themed=x7_snes_view.THEMED)[0]
            pictures.update(x7_snes_view.numbered(shots, x7_snes_view.SHOTS + len(pages), len(pages) + shown))
            for old in snes.glob("PAGE2??/SCREEN00.BIN") if snes.is_dir() else ():
                if f"{old.parent.name}/{old.name}" not in pictures:
                    old.unlink()
            pictures = {(snes if "/" in name else out) / name: data for name, data in pictures.items()}
            pictures[out / "GAMEINFO.TXT"] = x7_file(about, shown)
        else:
            out = root / "ABOUT" / system
            if not pictures:
                (out / (stem + ".pic")).unlink(missing_ok=True)
            pictures = {out / (stem + name): data for name, data in pictures.items()}
            pictures[out / (stem + ".txt")] = slot_file(about)
        out.mkdir(parents=True, exist_ok=True)
        for path, data in pictures.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    print(f"{len(ready)} of {len(games)} games, {pictured} with screenshots")
    for note in notes.values():
        print(note)
    if missing:
        print("nothing known about: " + ", ".join(sorted(set(missing))) + "\nA file of your own in --text with a Title: line says which game one is.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
