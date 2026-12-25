# Versions of slot. advance

Every version has to be kept in step. **A change to any of them updates this
table** — including the ones it has not reached yet.

- **Yes**: done. **Not yet**: it should have it. **No**: that cartridge or
  loader can't.
- "Yes" means built and passing the PC tests, not tried on the cartridge. See
  [the release checks](CARTRIDGE_PARITY.md#release-checks) for that.

| Feature | Omega DE | GBA Pro | X5 Mini |
| --- | --- | --- | --- |
| GBA, GB and GBC carousels | Yes | Yes | Yes |
| Folder shelves and other versions of a game | Yes | Yes | Yes |
| Favourites, letter jumping, start shelf | Yes | Yes | Yes |
| Themes, custom backgrounds, help, titles | Yes | Yes | Yes |
| View box art, Read manual and About this game | Yes | Yes | Yes |
| Write a game to NOR | Yes | No | No |
| Per-game in-game features | Yes | Yes | No |
| Save type in a game's options | Yes | Yes | No |
| Hold Select to return | Yes | Yes | Yes |
| In-game menu shortcuts | Yes | Yes | Yes: Resume and Return to shelf |
| Set the clock from our Settings | Yes | No: EverDrive menu | Yes |
| Shared saves ([save sync](SAVE_SYNC.md)) | Not yet | Not yet | Not yet |

The original EZ-FLASH Omega is not a version of this fork: use the upstream
release. Its build (`tools/build.py --target omega`) does not currently link.

The EverDrive GB X7 build (`tools/x7-menu/`) patches Krikzz's own menu. It
shares no code with this one, so it follows this table by hand. Other cartridges
are added here as they are started.

## One front end

`common/` holds it. Each cartridge has two files in `platform/<cartridge>/`:

- `cart.h`: constants and feature flags, listed in `common/slot_cart.h`.
- `cart_front.h`: launching a game, its Settings rows and its boot notes.

Shared files ask about a feature, never which cartridge they are on. Some flags
only record how the builds have always behaved (when the shelf blanks, how often
the spinner steps). Any of those can be made the same on purpose.

## Card layout

The same on every cartridge: `Games/GBA`, `Games/GB`, `Games/GBC`, artwork and
themes in `SYSTEM/SLOT`, and `USERNAME.TXT` in the root. The settings file is
each cartridge's own:

| Cartridge | Settings file |
| --- | --- |
| Omega DE | `SYSTEM/SLOT/SETTINGS.TXT` |
| GBA Pro | `SLOTADV/SETTINGS.TXT` |
| X5 Mini | `GBASYS/SLOT/SETTINGS.TXT` |
