# EverDrive GB X7 menu patch

A slot.-style screen patched into Krikzz's stock menu (`GBCSYS/GBCOS.BIN`, OS v1.06).
Only our scripts live here. **Never commit Krikzz's binary or a patched copy of it.**

Run from a folder outside the repo that holds the stock file as `out/GBCOS.BIN`
(SHA-256 `c61824768584b01f7fabe290eccc5dd9e10d78c49cc948a9addba1fb86204635`);
`<x7>` is this folder:

    python <x7>/patch_screen.py                          # writes out/GBCOS-screen.BIN, AMOLEOOS.BIN and TURNCODE.BIN
    python <x7>/check_screen.py [scenario ...]           # every feature, both consoles and an SGB, in a few minutes
    python <x7>/emulate.py [stock|patched]               # real OS code on a fake card
    python <x7>/sm83.py out/GBCOS.BIN > out/gbcos.asm    # disassemble
    python <x7>/annotate.py 08000 b81d                   # browser overlay, OS calls named

Cartridge art comes from the same converter as the GBA menu:

    python hub/tools/convert_labels.py --target x7 --input <Labels> --roms <card> --output <staging>

**The X7 art sits beside slot. advance's, but is not the same files.** slot. advance (GBA)
reads `SYSTEM/SLOT/CARTS/<GBA|GB|GBC>/<game>.bmp`, bitmaps named after the game. The X7
reads `SYSTEM/SLOT/CARTS/X7/<digit>/<hash>.ART`: Game Boy Color tiles, short coded names
in 16 small folders so each lookup is quick. A card used in both holds both. The longer
path costs about 6 more sector reads a step (~55 before). Version folders are hashed as
`<Game>/<Version>`. Art converted to the old `GBCSYS/A` is no longer read.

It writes `SYSTEM/SLOT/CARTS/X7/<digit>/<hash>.ART`, and the same in `CARTS/SGB` for a Super Game Boy (also one for a game folder named like
its ROM, and one for each version folder); copy both folders to the card. The hash is of the
ROM's file name, so a renamed ROM needs converting again. An original Game Boy shows the
same cartridge in the file's four greys (see **Original Game Boy**).

To install the menu, back up `GBCSYS/GBCOS.BIN`, copy `GBCOS-screen.BIN` over it, put `AMOLEOOS.BIN`
beside it, and `TURNCODE.BIN` in `SYSTEM/SLOT/BOXES/X7/` for the smooth box (Color only; see
**Turning smoothly**). All three must be from the same build. To undo, copy the original back.

## Layout of the stock file
- File 0000-7FFF is ROM at 0000-7FFF. From 0x8000 on: 8 KB overlays that each run at A000.
- Overlays call home code through a jump table at 0200 (entry `n` is the word at `0200+n`):
  00 fill, 22 print line, 24 print, 38 set cursor, 3c set colour/attribute,
  4e get entry (32-bit id, name buffer), 1e wait for a button, 36 flush.
- File browser: overlay 0x8000. Draw routine A309, launch A9BA, long name A8B6.
  Selected index BC84, count BC8C, pointer to the 32-bit entry ids BC94.
- Button byte: bit 0 A, 1 B, 2 Select, 3 Start, 4 Right, 5 Left, 6 Up, 7 Down.

## Finding a file by name reuses the browser's list
The OS opens a path by loading each folder on it into the same entry list the browser
shows. `guard`/`unguard` in screen.asm park the list in VRAM while the OS opens one
(without them, folders came up empty and A launched the wrong entry).

Art doesn't go that way: the OS lists five folders and looks at each file in them, which was most of the
time art took. `find_art_file` (part 7) reads the folders itself with the OS's own sector and cluster routines
(30F1, 34DF, 3679), a sector at a time, for the eight letters of the short name. It remembers where
`CARTS/X7` is, so a file is one look there, one in its digit's folder, and then the OS opens it by
its id (36A4, 3A77), as it does an entry of its list. So any card the OS can read will do, fragmented or not.
The art is still split into 16 folders, which keeps each look short. `emulate.py` runs the real
browser and OS code against a fake card, and `check_screen.py` drives every feature in it on
both consoles; run that after any change to the patch. Its `Console` keeps screen time with the
code, and fails a scenario that writes to video memory when a real console would not take it.

## Shelves and buttons
Up/Down move to the previous or next folder beside the current one, so inside
`Games/<system>/<tier>` they change shelf, and the top line names it. Left/Right step
one game (hold to repeat). The stock page up/down is gone: the shelf code sits where
it was.

A game's folder is a shelf of its versions, drawn like any shelf: the plain ROM first,
named **Original**, then each version folder A to Z (tag and save files are left out).
Left/Right choose, **A** or **Down** plays, **B** or **Up** goes back, **Select** opens
that version's launch menu. The game's name is on the top line.

**A** starts a game at once (the menu's **Select And Start**); on a game with versions it
opens that list first, and **A** there starts the one picked. **Select** shows the launch
menu instead.

On a shelf (`Games/<system>/<tier>`), **A** enters the game's folder, finds its ROM and starts it. **Select** opens the launch menu for the game's own
ROM even when it has versions, as a tap of Select opens a game's options in slot. advance; elsewhere it does nothing. **Start** is our own menu, in
place of running the last game, which is still under Recently Played in **EverDrive settings**,
**Clock and tools**. B still closes menus and leaves a game folder, but stops at
the shelf: the folders above are not browsed any more. On the shelf itself a tap
of **B** does nothing, and holding it for a second opens the list of letters.

**A shelf stops at 300 games** (`SHELF_GAMES` and `limit_shelves` in `patch_screen.py`). The OS's own loop that lists
a folder, at 344F, stops at 1000. Ours stops at 300 when the browser called it, for any folder it lists. The games kept
are the first 300 in the order the card holds them, which are then sorted; the rest are left out without a message.
Finding a file lists each folder on its path with the same loop, and there it still reads 1000. The list then ends at
CBA3 at most, so CE00-D5FF is always free for the menu, the letters and the line colours, and there is always room to
sort. **Exit to stock OS** puts the 1000 back.

**The list of letters** is `letters.asm`, the third part of `GBCSYS/AMOLEOOS.BIN`, read into CE00 like the
Start menu. It covers up to five columns at the left of the
map and puts back what was under them. `held_b` opens it. The sort notes which letters a folder has in
`initials`, so opening it reads no more names than the current game's, and **A** finds the first game by halving
the list (up to nine names). On Color the cartridges stay up behind it, without line colours, title or console. On an original
Game Boy they go, as their picture and the letters use the same tile numbers. The shelf is drawn again
afterwards. It has only run in the simulator.

Left/Right along a shelf slide, on both consoles (**Original Game Boy** says how it differs there).
On Color the old cartridge turns grey (its greys are already in
VRAM bank 0 9000, kept from when it was drawn), the next loads in colour, and the two
middle bands of the screen scroll 88 pixels (SCX changed at lines 15 and 104) on the
second tile map while the real one is rebuilt. The greys are stored as columns 6-9, 4,
0-3, 5, so the old game becomes a side piece without another read. The folder list now
parks in bank 1 9000, out of sight. Flags D690-D692; the OS itself uses D696.
The code is scattered over many pieces (`patch_screen.py` lists them) and almost every spare byte is used. Among them are
BC20-BCFF of parts 6, 7, 8 and 9 and the ends of part 5, which the stock code leaves alone, and five stock
library routines below 8000 that nothing calls (2E9C, 3C40, 6C69, 6D8C and 6E6B). Those five hold part 8's
code, and only part 8 may call them. So do 6E0E and 20C6. Another (05A0) holds part 9's `pocket_map`. The FF bytes from 060D to
066F are not spare: the in-game menu keeps the stack pointer and more there. More of them in part 4 (B81E-B8B4) and part 5 (BA83-BAD2) hold those parts' own.

**The title** is under the cartridge, and scrolls when it is too long. **A game with versions** splits:
its cartridge stays while the folder is read, and the versions come out from behind it. Going back
closes them again (D692: 1 right, 2 left, 3 kept while opening, 4 kept while closing).

**The console** at the foot is tiles 11-19 (Color also 1B and 1C), rows 15 to 17 of the map. On Color
it has background palette 1, from the `shells` table; the original changes BGP at line 119.
**Case** in our menu picks one of the five Game Boy Color cases or the Analogue Pocket's back in black
or white, drawn as in the GBA menus. The Pocket has tiles of its own in 11-13 (one pair does for both L
and R), no infrared window, and changes to the map in `pocket_map`. An original Game Boy has **Pocket**,
on or off, instead. Both are the high half of C137: 5 and 6 are the Pocket.

## Block copies (Color)

`to_bank` copies to video memory with the Color's own block copy, 16 bytes as each line ends. It
can't read video memory, and both addresses must be on 16 bytes, so `open_frame` puts the card
buffer on 16 (`leave` undoes it; FFA8-FFA9 keep the stack pointer). For video memory to video
memory, `via_ram` goes by way of that buffer. It reads four bytes for each look at the screen,
which only fits at double speed, where the menu runs on a Color.

The simulator runs a Color at double speed. It stops at a block copy that is off 16 bytes, from
video memory, or with the screen off, and counts one that would run into the drawing as lost.

## Kept art (Color)

Work RAM banks 2 to 7 hold the last four art files (`cache_find`, `cache_sector`), 12 sectors of
room each. The hashes are at FFAC-FFBB, FFAB is the sector to come and FFFC the place filled last.
`open_art` looks there first, and `sector_at` then takes each sector from there, or keeps what it
reads from the card. What is kept has to be a whole file, so a game at the side is read to its end too: it is
the next one in the middle. That stops when a button is down, unless it is the one that brings that game in
(`rest`), and then its hash is spoiled, as after a failed read. The byte that is changed for that is the last: names
one letter apart, like Game 1 and Game 2, differ by one in the first. The box and manual viewers use the same
banks and clear the hashes.

**The shelf's list** is kept as it was sorted in the twelfth sectors, which art doesn't reach: 27, 39 and 51,
with `initials` behind it. Coming back to the same shelf then sorts nothing (`shelf_known`, `keep_shelf`). It is the same if
its first entry and how many it has are, as only the menu itself could have changed it. FFFD is 1 while there
is one; the viewers clear that with the hashes.

The stack is in bank 1 at the same addresses, so `cache_sector` copies eight bytes at a time with
interrupts off, about 2 ms a sector. The other end has to be below D000, where it stays in place: the buffer
for art is at CE00, and the line colours go on to D200 from there (`lines_in`).

In the simulator, which has no card delay, before and after this, the folders, the list and the paired writes below
(24 Dec 2026; 40 games on the shelf, reads in brackets):

| | Color | Original Game Boy |
|---|---|---|
| Power on to the shelf | 794 to 520 ms (98 to 80) | 1376 to 931 ms (78 to 60) |
| A step to a game not kept | 584-638 to 435-438 ms (26-28 to 18-21) | 819-958 to 487-507 ms (36-39 to 21-25) |
| Into a game's versions | 175 to 124 ms (19 to 11) | 358 to 268 ms (37 to 29) |
| Back out of them | 475 to 157 ms (46 to 31) | 1101 to 689 ms (55 to 41) |
| To the shelf below | 569 to 345 ms (62 to 50) | 983 to 579 ms (42 to 30) |
| To the shelf above | 837 to 524 ms (89 to 67) | 1475 to 920 ms (69 to 47) |
| Closing the Select menu | 426 to 202 ms (22 to 14) | 1194 to 745 ms (68 to 46) |

With 200 games, on a Color: power on 1992 to 1301 ms, a step 836-889 to 445-449, closing the Select menu 1194 to 292.

## Two bytes for each look at the screen

Video memory can only be written while a line isn't being drawn, so loops look at FF41 first. On an original
Game Boy there is time for two bytes, but only just when the line interrupt lands between them: the loops that write two
fetch both first and have the look in place, not as `call vwait`. A Color has twice the time.

## Changes part way down the screen

While a shelf is up, the LCD line interrupt makes up to six changes a frame. Each is six bytes in
high memory: SCX, SCY, LCDC bits to flip, BGP, the next line and the next change. It runs during
card reads too, so nothing may leave live data below the stack pointer. Four stock routines did
(05B5 and 05D3, which read and write the card; 09EF copy; 0A02 fill). `patch_screen.py` rewrites them
(`UNSAFE`), and `emulate.py` overwrites the bytes below the stack at every instruction while
interrupts are on, so any other code like that fails in the checks.

A ring of dots turns while the card is read: after a button on a list, and at power on
under "Amoleo OS", which stays up until the first shelf is drawn. As a game loads it is between "Loading..." and
the game's name. It also turns on the black screen while a
box's files are read (`load_ring`; not on an original Game Boy, whose screen is all black then), and from
leaving the box or manual viewer until the shelf is up. It is driven by the OS's
sector read (0x28E1), so it moves as data arrives and stops if nothing is being read. Its
tiles are $7D-$7F of VRAM bank 1, its colours palette 2, its state byte D690.

The OS's own messages ("Battery has run dry", card errors) go through 0x1DFC, which `patch_screen.py`
rewrites (`MESSAGES`): the ring's and cartridges' marks are taken off the map first, or letters over them
are lost, and the text is white on a black background. Memory holds anything at power on, so our variables at C135-C144 are
cleared with the OS's, before the settings are read; without that the magenta square could show on a message.

With the stock "Hide GBCSYS" option on, `SYSTEM` (where the art is) is hidden too.

Folders are listed A to Z whatever order the card holds them in: the ids are sorted by
name after the menu has counted them, inside the list's own 4000 bytes, so no file moves
and no index is needed. A shelf of up to about 90 games compares 40 characters of each
name, 136 games 25, 206 games 15; names that match that far come out in no set order.
Each record is its letters and then the id. The ids are first moved to the end of that
memory, so the names can be read in the order the card holds them, which reads fewer
sectors. In the simulator, power on to a shelf of 200 games takes 1.3 s and 145 sector
reads, without the card's own delays.
The stock menu moved Left/Right round one page of twelve; they now go along the whole list.

On a shelf the games either side show the edge of their cartridge in greys, from the
extra pieces in their art files (convert the art again if it predates this).

Past the last or first shelf of a system, Up/Down carry on into the next system, so
GB and GBC are one run of shelves.

Switching on goes straight to the shelf of the last game played, with that game
selected; with none recorded, to the first shelf (the first system under `Games`). The launch menu writes the path (folder entry ids) behind the file name in
the entry the menu already saves to `recentlist.bin`, so nothing extra is written to
the card. If the folders have moved since, it stops as far as it got. This code lives
in blank space in the OS's own ROM (73E1-7CFF), which is now nearly full.

## Our menu, settings and favourites

**Start** opens our menu, laid out as the GBA one: six rows at a time, always the same size, with
help for the chosen row under them. It is `menu.asm`, the first part of `GBCSYS/AMOLEOOS.BIN`, read
into CE00-D3FF each time, as the OS file has no room for it. Its **Help** and **About** pages are in `about.asm`. Both files carry the same 4-byte
mark, made from the menu's code; if the file is missing or another build's, Start opens the stock main menu.

**Hold Select** for a second for the favourites' menu, as on the GBA: add or remove the game, or go to
Favourites. It is `held.asm`, the fifth part of `GBCSYS/AMOLEOOS.BIN`, read into CE00 like
`menu.asm`, and has some 100 bytes left. The list is in it too: without the file, neither opens.

**In-game** is the last line of a game's Select menu: **Default**, **Yes** or **No** for the EverDrive's in-game menu in that game,
where Default is its **Sys button** setting. The launch reads ffec there in place of C030, and C030 is left as it was.
`GBCSYS/INGAME.BIN` keeps up to 64 games' own choices by their folder's id; the menu makes the file when first needed. A game
started from the EverDrive's own list of recent games follows Sys button. The list of favourites and this are in `held.asm`.

**EverDrive settings** changes the OS's own switches, C02D-C031 (1 = on: cheats, swap A/B, hide
GBCSYS, Sys button, Pocket fix), the bytes its Options page changes. **Exit to stock OS** runs
`leave.asm`, the file's second part: it writes the stock bytes back over ours in cartridge memory
and jumps to 0280, where the OS starts. The OS writes its own flags at 01F0-01F2 in the same way;
if a test byte does not stick, nothing is changed and the stock main menu opens. It comes up in the
folder the shelf was in. Blank space we filled is left as it is. The stock bytes come from the
user's own file when it is patched, so **never commit or publish `AMOLEOOS.BIN`**.

**The stock menu is still left alone**: three ways of adding a line to it each gave an "SD IO error" on leaving it on a real
cart (never in the simulator).

- **Settings** are 16 bytes behind the OS's own, C135 on, and go to the card with them (OS routine
  105F writes C02B's 512 bytes to `GBCSYS/REGISTRY.BIN`, which must exist): C135 `$A7`, less 1 with **Color games** on, less 2 for an **SGB2**; C136 flags,
  1 = off (bit 0 wrap, 1 animation, 2 sounds, 3 titles, 4 footer), bit 5 thin font, bits 6-7 start
  (0 last game, 1 first shelf, 2 pinned); C137 theme (low half) and console colour (high half); C138 line colours; C139-C144 the pinned path.
- **Favourites**: `GBCSYS/favourites.bin`, 32 entries of 16 bytes, each the ids of the four folders
  down to a game, as in `recentlist.bin`. Moving a folder on the card loses its favourite.
- **Our flags in high memory**: FF80-FFFD, cleared at power on. Nothing in the OS uses them, but over a game
  they are the game's: see **The in-game menu**.
- **Animation**: the picture goes down on A and comes up when the last game is shown at power on.
  It is the background scroll changed part way down the frame; nothing is redrawn.
- **Themes** set palette 0 (Color) or BGP (original). On Color: Dark (white on black, the default),
  Light, Amber, Blue, Pink, Original (the stock green) and Time of day. On the original: Standard,
  Light, Dark and Time of day; Standard puts back what the cartridge's loader left there, which the
  simulator can only guess at.
- **Tags** are left out of titles by `plain`; the rules are `hub/docs/TAGS.md`, the same as
  `x7_icons.plain_name`.

- **Help line**: the bottom row of the Start and Select menus says what the picked line does, scrolling as
  in the GBA menus (a second, a pixel every two frames, a second). The words are in `help_text.py`. Lines
  that do what the GBA's do take theirs from `hub/shared/slot_help.h` when the menu is built; the others are
  this menu's own, as are all of Select's, which has no help on the GBA. They are packed (pairs of
  letters). Start's are at the end of the menu's half of `AMOLEOOS.BIN`, which has about 70 bytes left;
  Select's are in stock routines that nothing calls (`HELP_ROOM` in `patch_screen.py`), with about 300.
  A8B6 of part 4 is only unused once our patch is in: the stock browser's long names need it, so **Exit
  to stock OS** puts it back. The code is in more such routines, with 0x7038 and 0x6F48, and BA56 and
  BB13 of part 5. It wraps the stock line picker's wait (0x6991) when FFA7 is set.

The code for these is in parts 6, 7 and 9 of the menu, called through `far6`, `far7` and `far9`
(c = which routine). Each of those parts holds the address of its list of routines at BBFE.

## The in-game menu

The cartridge's button opens the OS's own menu over a game (0670, then 0A88). It has the same line picker
(6991) and wait for a button (1FB5) as the browser, which we patch, but memory still holds the game's data, and
high memory must not be written. `in_game` sets C135, the settings' mark, to 0 on the way in (the OS puts work RAM
back afterwards), and `wait_frame` and `help_wait` then do only what the stock OS does. **Anything else we patch
that this menu can reach must look at C135 first.** Before 24 Dec 2026 none did, so what it showed depended on
the game. The `in_game` check compares it with the stock menu's.

"Back to menu" there (0CCE) resets the console but not the cartridge, whose memory the OS's file was read into when it
was switched on. So the OS starts again with our variables as the game's launch left them, and the browser would go on in
that game's folder with no settings read: C135 at 0, and nothing drawn by `frame`. `power_on` therefore puts BC8F and
BC9A back to what the file has. **A variable in the cartridge's memory that must start at some value has to be set there
too.** The `back_to_menu` check restarts the menu that way.

The code in the parts stays as the launch left it as well. The OS's own part 8 used AC00-BBFF of itself for the list of
recent games, at every launch and in **Recently Played**, and our part 8 code is there: until 24 Dec 2026 "Back to menu"
froze under the turning ring, and only switching off and on put it right. The list is now in work RAM at CBA4-D688 (`RECENT` in
`patch_screen.py`), 5 sectors and not 8, as it only shows 11 games. While it is on the screen C135 is 0, and afterwards
the marks it covered (D500 and D43C) are cleared: `recent_shown` and `recent_over`. **Blank space in a part is
only free if the stock code doesn't use it as memory**: part 8 is the only one that did. The `recent_games` check compares the parts' code
before and after.

## Icons in the art file

`tools/x7_icons.py` writes these into bytes the picture leaves spare, so the file is the same size
and older art still works: sector 0 has the strip's palette at 142 (8 bytes) and its length in tiles
at 150 (0 to 16), then the length of the original's strip plus 1 at 151 (0 in older art: the same); Color tiles are at 4320; the original's grey tiles, eight each, at 1392 and 2416.

The strip is row 12 of the map, lines 96 to 103, straight under the cartridge (rows 1 to 11) and from its
left edge. Sixteen tiles start a column sooner, to end with the screen. It goes before the cartridge
sinks into the console, and waits until one that comes up has arrived.

A store's icon has a palette of its own on Color: palette 3, which the neighbours are grey in above it.
So while the menu waits for a button the store's colours go in as line 95's drawing ends, and the greys
come back after line 103.

- Bit 15 of the strip's n'th colour is set if tile n (0 to 3) is part of the store's icon.
- Its palette is 8 bytes at 5384 of the file, with a `$49` mark at 5377. They are behind the line
  colours, so they load with them, to D508 and D501.
- It works with the line colours off too. While the neighbours load, the icon is in the greys.
- The code is at 70FB (`piece33`), in a stock routine that nothing calls, and the end of a frame's
  colours at 6E0E (`piece38`), in another. The menu needs art from this
  version of `x7_icons.py`, and an older menu shows this art's store icons in the wrong colours.

## Colours line by line

Four background palettes hold 16 colours for the whole cartridge. While the menu waits for
a button, it rewrites one of them before every line of the picture (palettes 4 to 7 in turn,
8 bytes in each horizontal blank), so each palette changes every 4 lines. The converter
(`gbc_art.py`, `_line_colours`) keeps the tiles of the plain four-palette picture and only
recolours each 4-line strip, so the plain picture still looks as before whenever the cart is
too busy to do this (mostly while the neighbouring carts load).

- **Hold Select and press Start** to switch the line colours off and on, for comparing.
  They are on again after a power cycle. A Select let go on its own still opens the launch
  menu, now when it is let go.
- A step left or right loads only the new
  neighbour, since the other is the old picture, already in video memory.
- The art file grows from 9 to 11 sectors, with the greys moved ahead of the colour tiles,
  so art made before 22 Dec 2026 must be converted again. Sectors 9-10: 32 bytes for the top of the frame,
  88 palettes, the 32 plain palette bytes, and a `$53` mark. They load into D200.
- The code is in blank space in another 8 KB part of the menu (`piece15`, file 0x10768 on),
  reached from ROM through `far`, which maps part 8 with `$BD08` as the stock menu does.
- The slide rewrites the colours in every frame too.
- The simulator does not model timing closely. Whether every write lands in the horizontal
  blank can only be judged on the cartridge.

## Box viewer

On a shelf, press **Select** and choose **View box art**. The line only shows for a game
with box files.

- **Left/Right** turn the box, a step a press: a face, then six angles to the next. On Color it turns
  smoothly, and on and on while held.
- **Up/Down** tilt it from the front or back, 15 degrees a press or on and on while held, to the
  top or the underside.
- A press across the way it has moved goes back to the face and takes one step that way: **Left/Right**
  stand it up and turn it, **Up/Down** face it to the front or back it was turned from (from a spine,
  the front) and tilt it.
- **A** at any angle or tilt shows the side that shows the most as a whole picture (a spine from the
  last angle before it to the first after, the top or underside only when right over). **A** again
  zooms in, and the d-pad then moves over a grid: 5 by 5 screens for the front and back, one column of 5 for
  a spine, and one row of 5 for the top and underside. **A** or **B** zooms out. A side with no zoomed
  screens on the card (it had no picture, or was converted before 24 Dec 2026) stays as it is, after a blink.
- **B** goes from the picture to the box, that side on, and from the box to the shelf. The arrows do
  nothing to a picture that is not zoomed.

On real hardware the part switch (`$BD08`) swaps the whole A000-BFFF window, including
`$BC00`. So the viewer, which runs from part 8, works from a copy of the browser's
variables, and opens files through a short routine in work memory that maps part 4 first.
The menu's lettering (tiles `$80`-`$FF`) is saved and put back.

The colour switch is **Select+Start**, on a shelf or in the viewer, or a line in our menu. With them off the viewer loads the plain pictures (`STEADY*.BIN`, `TURNFLAT.BIN`).

The flat views are not scaled or packed on the cart: `hub/tools/make_x7_box.py` makes a ready-made
screen for each, one for Color (`SCREEN…`) and one for the original (`SHADES…`), up to 231 files
and about 1.6 MB a game, in `SYSTEM/SLOT/BOXES/X7/<hash>/`, named by the same hash as the
cartridge art. A Color view is 16 sectors, drawn into the second tile map while the screen
is black, so the menu's own map and font are left alone. Leaving redraws the shelf.

**Line colours.** A flat face has 8 palettes and 360 tiles, and while the cart waits for a
button it rewrites one palette before every line, so each palette changes every 8 lines.
The colours are in the file's last 3 sectors and go to work RAM banks 3-5. There is no
switch for this in the viewer: the tiles are chosen for the line colours.

The angles are not pictures from the card. The cart draws them from `TURNDATA.BIN`
(the four faces, 96 pixels tall, in work RAM banks 2-7, which the menu never uses): each
column of the screen is a column of a face, squashed to width and shortened towards the
far edge. Widths are whole tiles, so no tile ever shows two faces, and each face keeps
its own palettes: black and three colours for every 8 rows of the front or back, and for
every 48 of a spine. The front or back needs twelve palettes in six places, so rows 6-11
are written over rows 0-5 part way down each frame and put back below the box; the drawing
of the next step stops every few lines to do it (`turn_poll`). In the simulator, with a
timed screen at normal speed, about 3 box lines in 10,000 are a frame late; none at double
speed. A step is about 0.55 million machine cycles. Without
`TURNDATA.BIN`, the arrows go from picture to picture.

**Turning smoothly** (Color) is `spin.asm`, in `SYSTEM/SLOT/BOXES/X7/TURNCODE.BIN`: one file for every
game, all our own code. The OS file has no room for it, so `turn_colour` reads it to work RAM when the
viewer opens. It has a sum of part 8's code, and does nothing in another build. Without it, or on an
original Game Boy, the box turns in the steps described above. The box files are the same.

It draws two pictures for each of those angles, so 14 from side to side, at about 18 a second (2 to 4 frames
each, in the simulator). It holds the faces by rows, not columns, so a tile's 8 pixels are 8 reads from one page,
at places written into the code, and it block-copies each column of tiles while it draws the next. The edge between
the faces is always between two tiles, and SCX keeps the box in the middle, so widths go a pixel at a
time. The two pictures are in rows 3-14 and 19-30 of the map; it always stops with the first showing,
as tilting needs, and blanks the second before a tilt.

It uses C800-CFFF, which the OS lists folders over whenever it opens a file (4 bytes an entry from C6F3, so past
some 67 boxes, or files for one): `keep_code` puts it in video memory bank 1 meanwhile. It leaves a folder of 68 entries or more to the stepped turn (a game's folder never
has that many), all of work RAM banks 2-7 with the faces (what else is kept there is at the top of `spin.asm`), and
`$40` in D5B4 to say it is in place. `draw_step` and `tilt_start` jump to it at CA80 and CA83.

**Tilting** redraws nothing. The box stays in the map as it was drawn face on, with the top's two
rows of tiles above it and the underside's below, and SCY is changed before every line to choose
the row of the box that line shows, so each face squashes as the box goes over. The palettes for
rows 6-11 are swapped in where row 6 now starts. The lines for the next frame are worked out below
the box, with 5 lines or more to spare in the simulator. The width does not change, so there is no
perspective. The top and underside are the last 2 sectors of `TURNDATA.BIN`; without them the box
turns but does not tilt.

The converter needs a front; any other face that is missing is plain grey, and has no zoomed screens. So far the faces are cut by hand from flat scans
of the unfolded box.

## Manual viewer

On a shelf, press **Select** and choose **Read manual**. The line only shows for a game
with a manual.

| View | Buttons |
|---|---|
| Whole page | **Left/Right** turn pages, **A** zooms in, **B** goes back to the shelf |
| Zoomed | the d-pad moves over the page, **Select+Left/Right** turns the page, **A** or **B** shows the whole page |

`hub/tools/make_x7_manual.py` turns a folder of page pictures into the screens, in
`SYSTEM/SLOT/MANUALS/X7/<hash>/`: one file a page and kind (`PAGE001C.BIN` Color,
`PAGE001S.BIN` line colours off, `PAGE001G.BIN` original Game Boy) and `MANPAGES.BIN`,
the page count and each page's rows of zoomed screens. A screen is laid out as the box
viewer's, so the same code loads and shows it. The system cannot skip through a file, so
the screens before the wanted one are read and dropped: up to 240 sectors, and the screen
is black meanwhile. Names are eight characters, as the OS matches them.

The viewer works in the simulator, Color and original Game Boy. It has not been run on a
cartridge.

## About this game

`about.asm`, the fourth part of `GBCSYS/AMOLEOOS.BIN`, read into CE00 like the letters. It also has the Start
menu's Help and About pages (`page`, entered at CE06). It shows
`SYSTEM/SLOT/MANUALS/X7/<hash>/GAMEINFO.TXT` from `tools/make_about.py`, a sector a page (see its
start), and reads the file from the beginning for each page. Screenshots follow the text: pages 201 on in
the same folder, one screen each, put up by the manual viewer's own routines (23 to 26 of part 8). It has the manual's folder so that the
same code finds both. `offer` adds the line when the file is there, so the launch menu can have eight.
Our lines' words are in the ROM, where every part can see them. It has only run in the simulator.

## Super Game Boy

The menu is the original Game Boy's, with the console it goes into in the SGB's border, below the screen.
That leaves the shelf more room: the name and time are at the top, then the shelf's name, the icons, the
cartridge just above the console's slot, and the title. A cartridge goes down behind the border and comes up from it.
The OS finds an SGB by itself (C2B3: 1 a Game Boy, 2 an SGB, 3 a Color).
**Console** in the Appearance page picks the picture, SGB or SGB2: bit 1 of C135, 0 for an SGB2.

- `sgb.asm` is the sixth part of `GBCSYS/AMOLEOOS.BIN`, read into CE00 at power on (from `settings_in`) and
  when Console is changed. The consoles' tiles are the 4 sectors after it. Without the file there is no border.
- The pictures are `consoles/*.png`. After changing one, run `sgb_art.py`, which makes `sgb_art.bin`. The two
  share their tiles and have 14 colours, each a pair of one from either.
- `sgb_screen.py` is the shelf's layout. There is no room left in the menu's file for a second one, so `patch_screen.py`
  puts it in a part of its own (`sgb_shelf.asm`) as a list of changes, made at power on to the running menu, in the
  cartridge's memory, over code only a Color uses. Where that memory can't be written, the shelf is an original
  Game Boy's. A change says what it expects to replace, so the build stops if the code there is not the same.
- The text buffer (C145) keeps its usual order. `sgb_flush` puts its rows in the shelf's while FFFE is 1, and
  every cleared screen sets it back to 0, so menus and messages are as they are everywhere.
- **Colours:** the art is in `CARTS/SGB`, not `CARTS/X7`: `x7_sgb.py` makes it, and says what is in the file. A card
  without that folder shows X7's greys, but a card with it needs every game's file there. The text and the
  neighbours have one of an SGB's four palettes, and the cartridge the other three. White is in all of them.
  The same picture is the one in greys while the shelf moves.
- The colours are six commands, one every 5 frames while the menu waits for a button (`sgb_frame`), starting 8
  frames after the shelf stops. The one that says which square has which palette is four long, and is always sent
  whole, so a button can wait up to 20 frames for it. One more command turns all of it grey before anything moves
  (`sgb_grey`). A game that starts goes down in its shell's palette: the squares stay where they are on the screen.
- **Standard** is light on dark, as on a Color. The other themes are the original Game Boy's.
- The border round the screen and the console is the theme's paper. It is the last of the border's 15 colours, black in
  `consoles/*.png`, and `sgb.asm` sets it, so a change of theme sends the border again, as a change of console does.
- The cartridge slot is 82 pixels wide, for the 80 of the cartridge.
- The border is sent as pictures of tiles, over the letters and the map, while the SGB holds the old picture
  (`MASK_EN`). The letters are made again afterwards.
- `sgb_sim.py` is the simulated SGB for `check_screen.py`; its `tv` is the whole television picture.
- **A game starts with the SGB's own border and colours.** An SGB looks at a game's name for its colours, and puts its
  own border up, only when the console starts, and here that was for the menu. It is why the stock OS needs the console's
  Reset for them. So `sgb_game.asm`, the last part of `GBCSYS/AMOLEOOS.BIN`, does both:
  - `sgb_loading` reads it into CE00 at "Loading..." (197d), while the OS still reads the card. `sgb_start` runs it at 1a89,
    when the game is in place and the OS is about to hand over (0453). It takes three quarters of a second.
  - It sends 69 bytes of SNES code (`STOCK_BORDER`, by `DATA_SND`), which the SGB's system runs from a call it makes in every
    frame (0818). They have it fade our border out and its first one in, by its own routines. That goes on for about five
    seconds while the game starts. A game's own border can come at any point in it: the records of one are cleared
    before the fades, or one sent during the first would be lost.
  - Then the colours: the SGB's own for the 27 titles it knows (`TITLES`; the OS keeps the game's at C03D), and its usual
    ones for the rest.
  - Without that part of the file, a game starts in our border and greys.
  - **The SGB can't be started again instead.** It looks at whether the game knows an SGB only then, and after one that
    doesn't, it takes no commands until the console's Reset: the menu would come back with no border or colours.
  - The addresses in the SGB's system are from the notes of nitro2k01's sgb-reset-research. They were tried in Mesen
    with the system software of an SGB2 and three versions of the SGB, not on a console.
  - A game started after Exit to stock OS has it too.
- **Color games are left out**, and versions only a Color plays, as on an original Game Boy (below). An SGB can't run them.
- Not done: the icons are in greys.
- The menu itself has only run in the simulator.

### SNES mode

A shelf the SNES draws itself, modelled on the GBA version: 256x224, cartridges in 30 colours, and a console the full
width of the shelf. **SNES mode** in the Start menu, only there on an SGB, starts it. It is not saved: the menu
always starts as above.

- `snes/shelf.asm` is the SNES's program, 4096 bytes at 7e:b000, assembled by `asm816.py`. It is sent as a picture
  (`DATA_TRN`) and started (`JUMP`). From then on the SGB's own system no longer runs.
- **The link** (`snes/link.asm`): the SNES says what it wants on two controllers' buttons, 16 bits, and the Game Boy shows
  it as a picture of tiles, 17 rows, which the SNES reads and checks the sum of. The numbers are at the start of
  `shelf.asm`.
- **They take turns.** The SNES's turn is the shelf standing still. A button goes to the Game Boy, whose browser
  does what it always does, and says when it waits again, or that a game starts. So folders, versions and the starting
  of games are the same code. `snes/part.asm` is the menu's end, and `snes_part.py` what it changes in the running browser.
- In the file it is sector 30 on: the menu's part, the SNES's program, `snes/part.asm`, the letters, two consoles and the last
  of the program (`snes/snes_file.py`), and `snes/view_part.asm`. A part starts a multiple of 3 sectors in.
- **The program is in five pieces**, as `DATA_TRN` only takes 4096 bytes: `panel.asm` (menus, the list of letters, stars, the
  cartridge's shadow) comes behind the letters, `versions.asm`, `view.asm`, `pan.asm` and `box_start.asm` are a block of
  their own, and `box.asm` and `box_zoom.asm` are two more, behind `view_part.asm`, which are only asked for when a box opens.
- **A game's versions** are the shelf's five slots nearer to each other, with the file's second, smaller pictures. The chosen one
  is a row higher. When one starts, its big picture comes into a free slot. They come out from behind the chosen one, a
  column of tiles a frame, and go back in on B (`split.asm`). Until all three have arrived the big cartridge stays. With
  Animation off they are just there.
- **Box art, manuals and screenshots** (`view.asm`) have all of the SNES: 512 by 224 in high resolution, 8 palettes of 15
  colours, made by `x7_snes_view.py`. The top 14 rows and the bottom 14 have 1024 tiles each, changed over by HDMA. A
  picture is up to 12 blocks, about a second in Mesen. Nothing of the shelf runs meanwhile, and leaving starts both programs again.
- **A zoomed picture moves by the dot** (`pan.asm`): what comes into sight is asked for as it moves, the way it goes first.
- **The box in 3D** (`box.asm`): `x7_snes_box.py` makes its textures, and says what is in the file. While it moves, the SNES
  draws it in 88 by 88 dots and mode 7 makes them larger, 12 to 30 pictures a second in Mesen, or 6 to 10 tilted or close up. When it stops it is drawn
  again in 192 by 192, which a button interrupts. A box without that file has its sides as flat pictures, one after another.
  Nearer is not larger dots: both are drawn anew for the zoom (`box_zoom.asm`), in the same 192 by 192.
- **About this game** is its text as wide pages in the theme's colours, then the screenshots, made by `make_about.py`. A game
  whose files were made before that shows the Game Boy's narrow pages.
- The art is in `CARTS/SNES`: `x7_snes.py` makes it, and says what is in a file. A game without one has the plain cartridge.
- **Starting a game** has to restart the SGB, as its own system is no longer there. That sees the menu, not the game, or it would
  take no commands after a game that isn't made for it:
  - Once the game is in place (1a89) `snes_waits`, in `sgb_game.asm`, keeps the stack's place, makes the cartridge's first jump (0100) go
    to `snes_again` in work RAM, tells the SNES and waits.
  - `shelf.asm` plays the insertion and restarts the SGB, which restarts the Game Boy. Work RAM outlasts that.
  - `snes_again` puts the jump back, sends the game's colours and goes on to the OS's handover. The border is the SGB's own by then.
- The badges are drawn into the picture by the converter, not by `x7_icons.py` alone: convert a game again when its tags change.
- Controls: as the GBA menus, and Y for the other console. SNES mode in the Start menu again goes back to the usual menu. A
  box: the arrows turn and tilt it, R or A goes nearer and L away, up to 2.5 times. Up close the arrows move over it, or turn it with
  Select, and R or A held at the nearest shows the side in front by itself: L goes back from there, and Select with an arrow is another side.
  L and R together put it straight. B is the whole box, and then the shelf.
  A manual: Left and Right turn the page, R or A zooms in and L or A out, and Select with Left or Right turns a zoomed page. B goes back a step.
- **Color games are left out** here too, and so are versions only a Color plays, unless **Color games** is on: the list is the
  same as the border's menu above, and as on an original Game Boy (below).
- `shelf.asm` has run in Mesen with both SGBs' system ROMs, with `snes/test_cart.asm` in place of the menu, as Mesen has no
  EverDrive. The menu's end has run in `check_screen.py` with `snes/link_sim.py` in place of the SNES. The two have never
  run together, and neither on hardware. A game without SGB support and then SNES mode again have run in Mesen on both SGBs. With those ROMs the restart works with `$FE` or `$FF`.

## Original Game Boy

- **Color games are left out.** `trim` takes `GBC` out of the list of `Games`, unless it is the only
  system there or **Color games** in our menu is on. It goes by the folder alone: a game that runs on
  both consoles belongs in `Games/GB`. The folder's id is kept at FFF8, so favourites in it are not
  listed. A last game or pinned shelf in it opens the first shelf instead.
- **So are versions that only a Color plays**, unless **Color games** is on. `color_only` reads the header
  of each version's ROM (0143, `$C0`); color hacks that still play on both (`$80`) stay. The game itself is
  never left out. It costs up to two sector reads a version. The ROM must be listed in the first sector of its folder
  (16 places; a long name takes one for each 13 letters); if it is not, the version stays.
- **What only Color needs is skipped:** palettes, the loading ring's colours, redrawing its dots at
  every read, and Select + Start. The list of games is copied without waiting for the screen.
- **Icons:** the Color symbol is left out of the grey strip. Flags that would look alike in grey are
  drawn for it: France and Italy have a letter, and Korea the bars in its corners.
- **The shelf** is laid out and slides as Color's does, in the four greys already in the art file. The
  tiles sit at 9000 and the tile numbering (LCDC bit 4) and palette are changed for the picture's
  rows in every frame, as the menu's lettering leaves too few tiles free. There are no line colours.
- **View box art** turns and tilts as on Color, dithered to four greys. The faces are in
  `TURNGREY.BIN`, and the columns wanted are read from the card at each step, as there is no memory
  to keep them in. Without that file the arrows go from picture to picture. A whole screen is 360 tiles, so the numbering changes at line 72.
  Leaving blanks the tiles used and remakes the lettering from the ROM (`$7D00`).
- Neither has been run on a real original Game Boy.

While the line colours are switched off, a magenta square of 4 by 4 pixels shows in the top right
corner of every screen that is waiting for a button (Game Boy Color only; sprite 39, tile
$7F of bank 0).

## State
- Cartridge art and folder browsing work on a real X7 (22 Dec 2026).
- `patch_screen.py` lists how full each piece of blank space is. They are
  all nearly full.
- Folder shelves work on a real X7 (22 Dec 2026).
- The faster sort, the single load at power on and the block copies work on a real X7 (23 Dec 2026).
- The Start menu from the card's own file and Exit to stock OS have only run in the simulator. It
  does not model the SD card starting up again, or show that cartridge memory can be written.
- Everything from 23 Dec 2026 has only run in the simulator: hiding Color games, favourites, our menu, themes, icons,
  footer, sounds, the cartridge animation, scrolling titles, the split, the console and its Pocket, the box's tilt, the slide and the 3D box on an
  original Game Boy and the line interrupt they rely on.
- Finding art without the OS, the shelf's kept list, the quicker art cache, and stopping for a button (24 Dec 2026) have
  only run in the simulator, whose cards have one or eight sectors to a cluster.
- The clock in the footer is read when the shelf is drawn, not while it waits.
- The smooth turn has only run in the simulator.
- Not done: back of cartridge.
