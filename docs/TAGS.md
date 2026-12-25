# Tags

Tags tell the menu where a copy came from, which region it is for and what it can do. Names on the card are never changed; the menu shows a picture in place of a tag.

The Omega DE, GBA Pro and GBA Mini / X5 menus read tags. The GB X7 menu shows the icons in a strip under the cartridge, from its left edge. They are made with its artwork, so [convert it again or run `x7_icons.py`](../README.md#everdrive-gb-x7-1) after changing a tag. Its source icons are simpler versions of the ones below, in colour on a Game Boy Color and white on an original Game Boy.

## Tags in file and folder names

Written in square brackets, such as `Drill Dozer [Wii U eShop].gba`. Capitals do not matter.

### Source icons

| Tag | Shown as |
| --- | --- |
| Starts with `3DS`, such as `[3DS eShop]` | 3DS eShop icon |
| Starts with `Wii`, such as `[Wii U eShop]` | Wii U icon |
| Starts with `Switch`, such as `[Switch NSO GB]` | Switch icon |
| Starts with `Steam` | Steam icon |
| Starts with `Evercade`, such as `[Evercade Rare Collection 1]` | Evercade icon |
| Starts with `Itch`, such as `[itch.io]` | itch.io icon |
| Contains `Collection`, `Remix` or `Anthology` | Compilation icon |
| Starts with `Wii Disc`, `Sonic Advance +`, `Pokemon Box`, `Teenage` or `Charlie` | Compilation icon |
| `[No-Intro]` | Hidden, with no icon |

The first source tag in a name sets the icon.

### Region tags

A tag naming countries or languages sets the flag on a version: `Japan`, `Japanese`, `USA`, `English`, `Europe`, `PAL`, `Germany`, `German`, `France`, `French`, `Italy`, `Italian`, `Spain`, `Spanish`, `Korea`, `China`, `Australia` or `World`. Several can be joined with `,` or `&`. A version whose name has nothing but these and source tags is listed as **Original**.

## Tag files

Empty text files in a game's folder. The folder must be named the same as the game file in it.

### Region flag

The file is named for a country: `Japan`, `USA`, `Europe`, `Germany`, `France`, `Italy`, `Spain`, `Korea`, `China`, `Australia` or `World`.

| File | Flag |
| --- | --- |
| `[Japan].txt` | Japan |
| `[USA, Europe].txt` | Half USA, half Europe |

### Feature symbols

| File | Symbol |
| --- | --- |
| `[Link Cable Supported].txt` | Link cable |
| `[Link Cable Supported - Split Screen].txt` | Link cable |
| `[Link Cable Supported - Single Screen].txt` | Link cable |
| `[Real-Time Clock].txt` | Clock |
| `[Rumble Support].txt` | Rumble |
| `[Rumble Support on Pocket].txt` | Rumble |
| `[Motion Sensor].txt` | Motion sensor |
| `[Solar Sensor].txt` | Solar sensor |
| `[GBC Enhanced].txt` | Game Boy Color |
| `[GBC Compatible].txt` | Game Boy Color |
| `[GBA Enhanced].txt` | Game Boy Advance |
| `[Game Boy Player Enhanced].txt` | Game Boy Player |

The Game Boy Player symbol only shows when **Settings > Appearance > Game Boy Player** is on.

The GB X7 has no Game Boy Advance or Game Boy Player symbols, and leaves out the Game Boy Color one on an original Game Boy, as they are no use there. Icons made before this change need `x7_icons.py` run again. In SNES mode, on a Super Game Boy, the badges are the GBA ones and part of the cartridge's picture, so convert the artwork again instead.

A symbol is crossed out when the cartridge cannot provide the feature: red if the game needs it, amber if the game plays without it.

| Cartridge | Red | Amber |
| --- | --- | --- |
| Omega DE | Motion, solar | None |
| GBA Pro | None | Rumble |
| GBA Mini / X5 | Motion, solar | Rumble |
| GB X7 | Motion | Rumble |
