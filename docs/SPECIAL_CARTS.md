# Cartridges that look different

Some games came on a cartridge of another shape or colour. The converter reads each game's
header and draws the right one, for every menu; there is nothing to set.

## Shapes

| Cartridge | Games | How it is known |
|---|---|---|
| Label over a battery cover | Game Boy Color rumble games: Perfect Dark, Pokemon Pinball, Star Wars Episode I Racer and others | cartridge type 1C to 1E, header byte 147 |
| Ridged grip | Drill Dozer | game code V49, unless `[Pocket Rumble]` is in the file's name: those hacks borrow the code |
| Deep rounded top | WarioWare: Twisted! | game code RZW |
| Tall rounded top | Yoshi Topsy-Turvy, Boktai 1 to 3, Koro Koro Puzzle | game codes KYG, U3I, U32, U33, KHPJ |

The part that goes into the console is as wide as an ordinary cartridge, so that it fits the
slot below. Their heights are squeezed to what the menus can show.

## Labels

These cartridges have a wide, thin label with artwork of its own. Give the converter a scan of
that label. If it gets a squarer one it keeps all of it, small, on a plain ground, and names the
game in a warning.

## Colours

Besides the Pokemon games and the others from Slot: Donkey Kong Land 1, 2 and III are yellow,
Killer Instinct (Game Boy) black, Doom II (GBA) clear red, and the Japanese Famicom Mini games
brown-red, or yellow for the ten that were disk games. The Japanese Pokemon Pinball and Top Gear
Pocket 2 have a black battery cover.

## Choosing for yourself

`cart_shell.txt` takes the shapes too: `Name = shape colour finish`, where shape is `auto`,
`notched`, `rounded`, `rumble` (GB and GBC), `dozer`, `twisted` or `tall` (GBA). For example
`Perfect Dark = rounded 7c7a8a clear` gives it an ordinary cartridge.

## Updating a card

The GBA menus know these pictures by their size: 120 x 96 for the GBA ones and 104 x 110 for the
rumble one. Install the new menu before the new pictures. An older menu does not know the sizes,
and shows a plain cartridge with the game's name instead. The EverDrive GB X7 needs only the new
pictures.

The shells are drawn by `tools/generate_special_shells.py`.
