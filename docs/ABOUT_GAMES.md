# About this game

A row in a game's options, shown only for games that have the file: the year, publisher, developer, genre, how many can play and how, a short description, and up to three screenshots. **Left** and **Right** turn the pages, with the screenshots after the text; **B** closes it.

## Making the files

    python tools/make_about.py --card E:/ --cache D:/aboutcache                  # GBA cartridges
    python tools/make_about.py --card E:/ --cache D:/aboutcache --target x7      # EverDrive GB X7

| Option | What it does |
| --- | --- |
| `--cache` | Where the databases are kept. The first run downloads about 110 MB |
| `--text` | A folder of your own files, which win over the databases |
| `--screenshots` | The most a game has, 0 to 5. 3 unless you say otherwise |
| `--pictures` | A folder of your own screenshots, which are used instead |
| `--only "Game"` | Just that game. Can be given again |
| `--output` | Write to another folder, to copy to the card yourself |
| `--length` | The longest description, in letters. 600 unless you say otherwise |

At the end it lists the games it knows nothing about, and those it had to guess or leave out because the title fits more than one.

Facts, descriptions and screenshots come from the [LaunchBox Games Database](https://gamesdb.launchbox-app.com/), and how Game Boy games are played together from Wikipedia's [list of multiplayer Game Boy games](https://en.wikipedia.org/wiki/List_of_multiplayer_Game_Boy_games) (CC BY-SA 4.0). They are downloaded for your own card. None of it is part of this repository.

## Players

**Players** is how many can play. **Multiplayer** is how, where that is known:

| Words | Meaning |
| --- | --- |
| Link cable | A Game Boy each. From the list, or a `[Link Cable Supported].txt` [tag](TAGS.md) |
| Sharing one Game Boy | Turns, or one pad between two |
| Four Player Adapter for up to 4 | Nintendo's adapter for the original Game Boy |
| Super Game Boy for up to 4 | Only four on a Super Game Boy |

Neither source says which Game Boy Advance games need only one cartridge between you, and Game Boy Color games are not in the list. Say so in a file of your own.

## Screenshots

The title screen, then the sharpest shots of the game. They are found at all sorts of sizes, so each is taken back to the console's own screen: 160 by 144 for Game Boy and Game Boy Color, 240 by 160 for Game Boy Advance. Original Game Boy games are shown in four greys. On the GBA cartridges, the smaller ones have a black border.

They are only downloaded once, and kept in `--cache`. Those from English-speaking regions are chosen first, and those from other regions only when there is nothing else. Not all say where they are from, so a few are still in other languages.

To use your own, make a folder for the game, without its tags, and give the folder above it as `--pictures`:

    D:/mypictures/Tetris/1.png
    D:/mypictures/Tetris/2.png

They are shown in name order, up to the number in `--screenshots`. Any size will do, but the console's own is the sharpest.

## Your own files

Name them after the game, without its tags, such as `Tetris.txt`. Every line is optional, and what you leave out still comes from the databases:

    Title: Tetris
    Year: 1989
    Publisher: Nintendo
    Developer: Bullet-Proof Software
    Genre: Puzzle
    Players: 1-2
    Co-op: Yes
    Multiplayer: Link cable, a cartridge each

    The description, after an empty line.

**Title** is the game to look up, for a name on the card that the database does not have.

## Where they go

| Cartridge | File |
| --- | --- |
| GBA cartridges | `SYSTEM/SLOT/ABOUT/<GBA\|GB\|GBC>/<game>.txt` |
| GB X7 | `SYSTEM/SLOT/MANUALS/X7/<hash>/GAMEINFO.TXT` |

Screenshots are `<game>.pic` beside the text on the GBA cartridges (about 230 KB for three), and `PAGE201C.BIN` onwards in the same folder on the GB X7 (about 60 KB for three).

The GBA menus wrap the text themselves, so a file can be edited on the card (4,000 letters at most). The GB X7's is laid out when it is made: 512 bytes for each page, with how many pages there are (and then how many screenshots, if it has any), then lines of 20 letters, the title first, and a 0. Edit your own files and make it again.

The fonts have plain letters only, so accents are dropped.
