# Cartridge comparison for v1.4 and this fork

All three builds share the custom-theme format, artwork folders, fonts and optional game titles. Cartridge loaders, save handling and hardware settings remain native to each cartridge.

## Shared frontend and library

The two front ends have the same features. The only thing one has and the other doesn't is writing a game to NOR, which is Omega only.

| Feature | Omega / Omega DE | EverDrive Pro |
| --- | --- | --- |
| GBA, GB and GBC carousels; skip empty shelves | Yes | Yes |
| Folder shelves: a shelf per folder inside `Games/<system>` (up to 16); Up/Down, going on into the next system | Yes | Yes |
| Other versions of a game in sub-folders (up to 16), chosen with A | Yes | Yes |
| Cartridge labels, shell colours, realistic/simple design | Same converted artwork | Same converted artwork |
| Wood, Dark, Light and Custom themes; UI sounds | Yes | Yes |
| Theme Studio and shared `SYSTEM/SLOT/THEME.BIN` | Yes | Yes |
| Insert and powered-return eject animations/sound | Yes | Yes |
| Game and version name while loading; spinner and shelf title on shelf changes | Yes | Yes |
| ROM folders | `Games/GBA`, `Games/GB`, `Games/GBC` | Same |
| Artwork folder | `SYSTEM/SLOT`, including `CARTS` and `CARTS_FLAT` | Same |
| Footer name and optional clock | Root `USERNAME.TXT`, 10 characters | Same |
| Remember last system shelf and position; choose a start shelf | Yes | Yes |
| L/R jumps by letter; hold L/R, or Select+L/R, changes system | Yes | Yes |
| Hold B for a list of the shelf's letters | Yes | Yes |
| Favourites: hold Select to add or remove a game, or open the shelf; star on the cartridge | Yes | Yes |
| Region flag and feature symbols from the game folder's tag files | Yes | Yes |
| Hold Select to return; Start+Select for menu; rebinding | GBA Addon, GB/GBC | GBA with native IRQ patches, GB/GBC |
| GB/GBC border behaviour | Borders disabled | Off at boot; manual session opt-in |
| Settings: A enters, B returns; help line for each option; Help screens | Yes | Yes |
| Files per shelf; favourites | 512; up to 1,536 | Same |
| Font and title choices | Thin/Chunky and Show titles; Thin default | Same choices; Chunky default |

A crossed-out feature symbol shows what the cartridge can't do: red on the motion and solar symbols on the Omega, which has no sensors, and amber on the rumble symbol on the EverDrive Pro, which has no motor.

### EverDrive GB X7

A separate patch to Krikzz's menu, with the same sliding shelf, scrolling titles, splitting cartridge, console, versions, favourites, tags, footer, start shelf, box art, manuals, about pages and help line (in the Select menu too). What it does not have:

- GBA games, per-game features and save types: the cartridge runs GB and GBC games directly.
- Wood and Custom themes, and simple cartridges.
- Box art turns smoothly on Color, with `TURNCODE.BIN` on the card, and in steps on an original Game Boy.
- Box art turns and tilts, but not both at once: it tilts from the front or back only, up to the top or underside.
- On an original Game Boy: colour, so no line colours and no choice of console colour.

## Cartridge-specific functions

| Function | Omega / Omega DE | EverDrive Pro |
| --- | --- | --- |
| GBA loader and in-game menu | EZ-FLASH Addon engine, slot. menu styling | Original Krikzz loader and in-game menu |
| Save states and cheats | EZ-FLASH Addon settings/files | Native EverDrive settings/files; native game compatibility applies |
| Cartridge clock | Settings → Set date and time | Settings → EverDrive menu → Options → RTC Setup |
| Hardware settings | Boot mode, save states, sleep patch, clock; Cartridge settings (RTC, backups, patch engine, intro; DE Mode B/LED) | Native options, save types, clock and sensors through EverDrive menu |
| B on the shelf | Version, GBA in-game features, save type, and Put in NOR (Mode B) | Same popup without NOR |
| GB/GBC emulator | Modified Jagoomba Color v0.5 | Modified Satoru v1.11 EverDrive build |
| Return transition | GBA Addon and emulator fade through black | Native GBA exit through black; emulator fades; both replay eject |
| Firmware update | R at power-on; `ezkernel.bin` / `ezkernelnew.bin` | Install `slot-advance-pro.efu`; frontend in `SLOTADV/FRONTEND.BIN` |

Pro Tilt stays disabled for GB/GBC launches following Satoru's upstream save-corruption warning. Native GBA sensor settings are preserved. The game-options popup remembers Default/On/Off in-game features and save type per GBA game. Omega maps Off to Clean boot; Pro maps it to Safe boot. Other native Pro controls remain available through its original menu in Settings.

## Portability

ROMs, artwork and the username file can move between cards without conversion. Both frontends use the same BMP validation, cartridge dimensions, artwork paths, custom-theme format and navigation timing. GB/GBC game compatibility can differ between emulator versions.

Native save paths, emulator containers, states, RTC data and settings are cartridge-specific. They are deliberately not redirected or automatically synchronised. See [manual save transfers](MOVING_CARDS.md).

## Release checks

The fork's additions (folder shelves, versions, letter jumping, favourites on Omega, the start shelf, help text, stars, flags and symbols) pass the PC tests on both front ends. On hardware, only some have been tried, on an Omega DE: the newest ones (from the favourite stars onwards) have not, and nothing has been tried on an EverDrive GBA Pro or an original Omega.

The preparation checks compile all three targets, enforce kernel/firmware/RAM budgets, exercise both frontends with the same converter output, and verify the package filenames, empty username files, converter hashes and lack of bundled user games/saves. Pro checks also cover IRQ/menu return paths, hotkey rebinding, repeated emulator resumes, saves, black margins and firmware component preservation.

The v1.4 audit covers custom-theme validation and fallback, exact preview/framebuffer comparisons, both fonts and title visibility, per-game options, interrupted settings writes and package contents. Fault-injection tests include partial copies, failed rollback and repeated retries; they verify that configuration recovery leaves game saves unchanged.

Software checks do not replace a cartridge test. The v1.3.1 EverDrive IRQ and return fixes are retained. The v1.4 custom themes, new Omega font/title options and per-game boot/save choices still need confirmation on the physical cartridges before release.
