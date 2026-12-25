# Per-game save types and Apotris

## Local v1.4 implementation

Pressing B on a GBA game opens a two-row popup over the shelf on Omega,
original Omega DE Rev A/B and EverDrive GBA Pro. It also works for GBA games
on Pro's favourites shelf. GB/GBC keep their existing emulator handling.
A or Left/Right cycles, Up/Down selects, B closes; each change saves at once.

In-game features has Default, On and Off. Default inherits Omega's global
Boot mode, or Pro's established Normal launch. On selects Addons / Normal;
Off selects Clean / native Safe, without custom Pro IRQ installation.

Boot preferences use checksummed, versioned records in SYSTEM/SLOT/GAMES,
keyed by the full ROM path. Records retain their path and validate it before
use. They do not add directory reads or writes to carousel navigation, and
launch reads happen after insertion. The two original updater filenames and
native save directories are unchanged. Names and case are normalized for
preferences only; actual ROMs retain their original names and loader paths.

Omega save choices reuse the native 16-byte SYSTEM/SAVER/<stem>.mde format:
Auto, SRAM, EEPROM 8K, EEPROM 512, Flash 64K and Flash 128K. The UI uses
bounded, local-buffer reads and replacement files rather than the original
helper's live-framebuffer scratch space. An interrupted replacement is
recovered before handing the file to the native loader. As in stock DS Style,
native save-type overrides are keyed by ROM basename, even in different
folders. Slot's boot-feature preferences are keyed by full path.

Pro save choices are Auto, EEPROM, SRAM, Flash 64K, Flash 128K and None.
Its native edgba/gamedata/<ROM filename>/romcfg.dat is eight bytes: version 1,
the complete GpakHW byte, two reserved bytes, and little-endian CRC32 over the
first four bytes. Only the low three hardware bits select the save device.
RTC and sensor flags must survive a save-type change.

The frontend saves a pending choice immediately. On launch the version-pinned
bridge lets stock PrepareRom construct metadata, changes the save bits, and
uses the stock romcfg writer at 02009f1d. Auto temporarily backs up the native
config so stock detection can run, then merges back any manually chosen RTC
or sensor bits. Complete native configs are backed up before replacement.
Pending records are marked applied only after successful native persistence.
The stored native-config fingerprint lets later edits in the original menu
take precedence rather than being silently overwritten on the next launch.
No existing .sav or emulator save file is converted, resized or deleted by
this feature. The native loader continues to prepare and save games.

Validation covers popup input/release gating, persistence, full-path identity,
failed writes, backup recovery, Omega Clean/Addons delegation, Pro favourites,
Normal/Safe dispatch, every supported save choice, and unchanged save data.
The actual stock Pro reader/writer/CRC routines are separately run in mGBA
against all 160 legal save/RTC/sensor combinations. Physical cartridge testing
is still required for this local build.

## Apotris report

The report on the EverDrive announcement uses the wording "boot with addon".
That option exists on slot. advance's Omega/DE builds as well as DS Style;
it is not the name of an EverDrive setting. The post also has Omega users
commenting, so the post title does not identify the reporter's cartridge.

The DS Style thread contains an earlier report that Apotris fails with addons:
[page 17](https://gbatemp.net/threads/ds-style-a-nintendo-ds-inspired-custom-kernel-for-ez-flash-omega-omega-de.680565/page-17).
This supports an add-on compatibility hypothesis, not a verified diagnosis of
the new report. On Omega/DE, the existing workaround is Clean boot through
Settings > Boot mode or the GBA B-button boot-options screen. That bypasses
addon features, including the in-game menu and hold-return. The local per-game In-game features setting can now select Clean boot
for Apotris without changing other games.

EverDrive's closest diagnostic comparison is the original menu's Start Safe,
which disables cheats and its in-game menu. slot.'s normal Pro launch explicitly
uses the native Normal mode; no game-specific Safe selection is exposed in its
carousel in the public build; the local popup now exposes Safe through
In-game features Off. A confirmed Pro issue needs the exact Apotris version and comparison
with the stock menu's Normal and Safe launches before changing that path.

The [official Apotris downloads](https://akouzoukos.com/apotris/downloads)
currently list v4.2.0. Earlier v4.0.2 notes include fixes for Quick/Fast boot on
EZ-FLASH and EverDrive; those are not evidence that the addon issue is fixed.
The [official FAQ](https://github.com/akouzoukos/apotris/wiki/FAQ) describes
SRAM/FRAM saving. Its GitHub repository currently hosts information/issue
tracking, not the latest game's source. No physical cartridge compatibility
claim or Apotris-specific firmware patch was made in this audit.
