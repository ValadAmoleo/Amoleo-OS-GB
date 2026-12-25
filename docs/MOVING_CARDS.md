# Moving between cartridges

Games and artwork use the same folders on all three versions:

- `Games/GBA`, `Games/GB` and `Games/GBC` for ROMs.
- `SYSTEM/SLOT` for converted cartridge artwork. Copy the whole folder.
- `USERNAME.TXT` for your footer name.

Keep ROM filenames unchanged so their labels and native saves still match. Each shelf displays up to 512 games. Install the destination cartridge's own kernel or firmware using its release ZIP.

Settings are kept separately: Omega uses `SYSTEM/SLOT/SETTINGS.TXT`; EverDrive Pro uses `SLOTADV/SETTINGS.TXT`. This keeps cartridge options from overwriting each other. Favourites are a Pro feature and live in `SYSTEM/SLOT/FAVOURITES.TXT`.

## Saves

Saves keep the folders and formats used by each cartridge:

| Game | Omega / Omega DE | EverDrive Pro |
| --- | --- | --- |
| GBA | `SYSTEM/SAVER/Game.sav` | `edgba/gamedata/Game.gba/bram.eep`, `bram.srm` or `bram.fla`, depending on save type |
| GB / GBC | `SYSTEM/SAVER/Game.esv` | `edgba/gamedata/Game.gb/bram.srm` or `Game.gbc/bram.srm` |

Transfers are manual. Save states and cartridge RTC files are not interchangeable. These instructions transfer the game's normal battery-save progress.

### Before copying a save

1. Save inside the game on the source cartridge, return to its menu and let saving finish.
2. On the destination cartridge, launch the same ROM once and save, so its native save file is created. Return to the menu, launch a different game, then return again before switching off. This avoids the destination's cached save replacing the file you transfer.
3. Back up both cartridges' save folders on your computer.

### GBA

For matching raw save types and sizes, copy `Game.sav` from Omega over the destination game's existing `bram.*` file on Pro, keeping that file's name. In the other direction, copy the Pro's `bram.*` file over `SYSTEM/SAVER/Game.sav` on Omega.

Use the file the destination created; the suffix identifies EEPROM (`.eep`), SRAM (`.srm`) or Flash (`.fla`). If the sizes differ, convert the save to the destination size first rather than truncating it. Start the game and check your progress before removing either backup.

### GB and GBC

Omega's `.esv` and Pro's `bram.srm` are emulator containers. Renaming one to the other does not convert it.

Use [Goomba Save Manager](https://www.lakora.us/gba/goomba/index.html) to extract or replace the battery save in the Omega `.esv`. Use [Satoru's save tool](https://github.com/Excalica/Satoru/blob/v1.11/tools/satorusave.py) to extract or replace it in the Pro container. Export a plain battery save from the source, then import it into the destination's existing container using the same ROM.

For example, with Python and Satoru's `satorusave.py` on your computer:

```sh
python satorusave.py export bram.srm Game.gbc battery.sav --no-clock
python satorusave.py import bram.srm Game.gbc battery.sav --no-clock --out transferred.srm
```

Use **export** when moving from Pro and **import** when moving to Pro. Work on copies, then put the completed container back under the destination's native filename. Do not load an older save state after importing, as it can restore older progress. Set a game's clock through its normal clock controls if needed.

The save locations are confirmed against the cartridge backends and [EverDrive documentation](https://krikzz.com/pub/support/everdrive-gba/pro-series/ed-gba-pro-manual.pdf). Cross-cartridge save transfers still need testing on hardware.
