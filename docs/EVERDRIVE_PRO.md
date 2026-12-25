# EverDrive GBA Pro implementation

Updated 15 December 2026. Based on published slot. advance v1.2.4,
commit a2a2fe9e0e620d07313c6212934198cb0b4fefdb. Prepared for the v1.3 release.

## Research and correction

[EverFront](https://github.com/nelynes/everfront), inspected at commit
da1ad15fc233fc59a0eb21bd50052474e11d7df7, provides a working Pro reference.
Its [launch source](https://github.com/nelynes/everfront/blob/da1ad15fc233fc59a0eb21bd50052474e11d7df7/src/launch.c)
accesses the ROM database through efu:edgba/syscore/rom-db.dat and reads
in-game-menu pieces from resident menu RAM. Its current IGM support checks
26.0127 and disables that feature on other firmware versions.

The earlier installer incorrectly assumed edgba/syscore/menu.dat was an SD
file. The supplied card layout (edapp, gamedata, sysdata, themes) is consistent
with firmware core files being accessed through the cartridge's efu: interface.
Creating an SD syscore directory is not the solution.

This is a default power-on frontend with the native in-game menu.
The package therefore contains a custom EFU update, not a manually launched
frontend or Mode-A setup. The standalone bootstrap experiment is not shipped.

## Boot, games and native in-game menu

### Hardware boot investigation

The first installed build stalled at the native theme wallpaper on hardware.
The IWRAM boot-test build now boots into slot. and launches games on the user's
Pro. It moves the hook and its MCU driver into IWRAM before transfers, instead
of executing them from cartridge PSRAM while asking the MCU to modify that
memory. The frontend driver also runs from IWRAM, and its FCI writes mask and
restore IRQs. Save persistence and artwork still need physical verification.

The ROM loader at 0x08014000 copies the hook image from 0x08014200 to
0x03004000, beyond native static data ending at 0x030038c8 and below the
reserved stack boundary 0x03007000. The loader preserves the native return
address, r0 boot mode and callee-saved registers. Link-time checks enforce the
region limits and reject mutable hook static storage.

The current polish test removes normal numbered screens. Native CRT entry
sets full black brightness before native theme initialisation for slot handoffs;
SST and explicit browser requests retain the original entry display state.
Its wrapper
resumes in the same ROM/EWRAM address space, preserving the CRT relocation.
At entry it captures whether this is a native SST/browser request in the free
IWRAM word at 0x03003ff0, before native initialisation consumes the boot mode.
A version-pinned gate at native display setter 0x0200be64 keeps cold boot,
launch and return black, while replaying the original setter for native SST
and explicit browser requests. No native save or game-loading work is skipped.
The frontend fades to its splash on cold boot and fades into its existing
eject replay on a matched game return. Only actual missing/corrupt payload
errors show diagnostics; B reboots into the original menu.

Settings replacement uses the MCU copy/delete adapter. The copy destination
now explicitly includes FA_WRITE as well as FA_CREATE_NEW; omission caused
the reported write errors. Tests enforce this flag and verify settings
replacement, previous-snapshot retention and copy failure recovery.

Artwork remains exactly compatible with the Omega converter: the complete
/SYSTEM/SLOT/CARTS and CARTS_FLAT trees must be copied, matching ROM stems.
The LABELS tree alone contains cropped labels, not complete cartridge BMPs.
Real converter BMPs for both styles and all three systems are streamed through
the Pro filesystem facade in the host test; physical cartridge IO is mocked.

Only the menu.dat entry inside official firmware is patched. Its normal browser
boundary enters slot. Native startup/save recovery, game preparation, saves,
patches, emulator dispatch and the SST menu/save handlers stay native. The frontend component
is SLOTADV/FRONTEND.BIN on SD, loaded into RAM1 at 0x08400000.

The native launch argument was corrected from 1 (Safe) to **0 (Normal)**.
Safe bypasses the native IGM installer. The emulator test now enters the REAL
native mode/IGM dispatcher and checks that Normal reaches the installer;
a separate case checks SST dispatch still enters the original in-game menu.
EverFront's reconstructed launch/save/IGM implementation was not copied.

On a reported game return, a matching active ROM path allows the eject replay.
Cold boot does not eject. Physical return behaviour, including GB/GBC paths,
still needs testing. GB/GBC use the ordinary native EverDrive EDAPP loader and the bundled
Satoru v1.11 EverDrive build with local slot. controls (released 15 December 2026).

The shared front end (`common/slot_frontend.h`) carries
forward the earlier local Omega favourites implementation without altering
Omega behaviour. Select toggles a favourite and shows a one-second toast.
The extra shelf mixes GBA/GB/GBC alphabetically, supports removal in place,
and is remembered across boot/return. The list uses absolute paths and keeps
backup snapshots; the combined capacity covers all 3 x 512 normal ROM slots.
The existing favourites file format and Omega artwork trees remain compatible.

Artwork streaming now assembles a complete decoded cart in dedicated EWRAM,
then writes it once to PSRAM (instead of 71/112 row transactions). A 32-entry
cache is filled before browsing starts, while the splash remains in VRAM;
shelf changes warm the same window behind the blank shelf. Ordinary settings
changes retain it; a changed cartridge style rebuilds it. Nine neighbours
continue to be prefetched as needed, and navigation
continues on its unchanged VBlank input/spring schedule. Incomplete images
are never exposed. Favourites records are batched in 64-entry transfers. All
FCI transfers remain below the SDK's 16-bit acknowledged-transfer length.
The dedicated 24 KiB job buffer does not alias live fast drawing banks.

The native full reset explicitly forced the LCD white at menu offset 0xe5bc.
Three pinned ARM instructions at 0xe5b8 now disable the layers and clear
backdrop colour, using the zero/r1 pointer left by the native register-clear
loop. They stay inside native EWRAM: the cartridge can already be in its game
bank here. Subsequent native instructions overwrite the modified scratch
registers, and all original memory/handler/reset work remains.
The launch spinner and
its artificial delay are removed. A game's own startup display remains the
game's behaviour; physical launch/exit still needs testing.

At each normal browser handoff, a read-only test for /restore.efu takes
precedence over the frontend/launch. Presence enables the original display
setter and enters the native browser. The bridge never opens it for writing,
deletes it or installs it. The native SST menu remains available. recovery.efu remains
the cartridge boot ROM's separate automatic recovery mechanism.

Optional Font and Show titles settings persist independently, with Chunky as the default
and hidden titles. Existing explicit font selections are retained. Chunky is the exact 8x8
Unscii 8 ASCII subset used by EverFront, credited to viznut (public domain /
CC0); upstream: https://github.com/viznut/unscii. This is not a synthetic bold
or a font extracted from proprietary firmware. Text alignment, clock, footer
username and toast widths account for 6/8-pixel advances. Long titles truncate
within the screen and the title band is repainted during partial carousel
updates. Printed label artwork keeps its existing pixels. The restored About page credits the original art, GBA port by frankiet19,
and DS Style framework. The caption was moved up one pixel; font choices are
now named Thin and Chunky.

## GB/GBC emulator setup

The previous local ZIP shipped no emulator, relying on pre-existing EDAPP
files. The package now supplies the locally rebuilt Satoru v1.11 EverDrive
binary as edgba/edapp/{gb,gbc}/app.gba, with native INC_MODE=1, EXE_MODE=1,
BRM_TYPE=SRAM configuration. app.gba also wins the stock menu's multiple-GBA
selection rule. A post-insertion check accepts the folder's sole .gba or
app.gba when several exist, checks the GBA header, and reports a missing
emulator rather than rebooting into a raw GB ROM.

Research: the official Pro manual documents the extension-based EDAPP folders.
Jagoomba is a common community recommendation; ExJagoomba's old release URL
is gone. Satoru is its active successor, with v1.11 released 15 December 2026 and an
EverDrive build. Its pinned source/asset/sha256 are in vendor/satoru/source.json.
The Omega emulator binary and mapper-reset code are not used; only the small
shared hotkey validation/state machine and fade helpers are reused.

Upstream still warns that Pro Tilt can corrupt saves. After successful native
PrepareRom for GB/GBC, the bridge validates the pinned native GameInfo pointer
at IWRAM 0x03000078 and EDAPP marker at +0x22e, then clears physical Tilt
(bit 4 of GameInfo +0x21a) before normal native start. All other hardware bits,
including SRAM type and RTC, are preserved, and GBA profiles are unchanged.
Native launch errors now show a recoverable error instead of being hidden by
the normal black transition. Firmware/model/save/RTC behaviour still needs
physical testing. The native GBA in-game-menu dispatch is retained; Satoru's
own menu defaults to Start+Select, using the shared slot. bindings.

Both the upstream release and the modified production binary boot the self-authored MBC1 battery GB and
GBC fixture ROMs through ordinary appended-ROM layout in mGBA: actual emulated
CPU checkerboard output and Satoru menu opening are checked. The native bridge
test verifies the EDAPP context and Tilt bit separately with MCU calls mocked.
Neither check proves physical save/clock/return correctness.

Sources: https://github.com/Excalica/Satoru/releases/tag/v1.11 and
https://krikzz.com/pub/support/everdrive-gba/pro-series/ed-gba-pro-manual.pdf.

## Rebindable in-game hotkeys

Defaults match Omega: hold Select for approximately three seconds to return,
Start+Select to open the in-game menu. Settings > In-game hotkeys changes the
single return button, the two menu buttons, and whether hold-return is enabled.
A/Left/Right changes a row, B returns, and each change saves immediately.
ReturnKey/MenuKeys are optional validated fields in old settings snapshots.
Launch copies a checksummed parameter block to RAM1 offset 0x61000.

GBA keeps the stock IRQ patch database, NORMAL launch mode, native context
capture, cheat interpreter, menu and Exit Game save handling. The 156-byte
header hook keeps the established final tail jump to the original game IRQ.
It never forces a CPU mode or calls the game handler as a subroutine. It
opens game/MICC mode 0xae with registers locked, then calls the Thumb
controller at MICC +0x49c. Only inside MICC does the controller unlock the
registers with mode 0xaf and read the MCU busy flag. Busy skips the work
without spinning; every return from the controller restores mode 0xae.
Native cheats keep their original +0x600 allocation and run on the normal
poll path. The header restores mode 0xaa and the original IRQ return LR, then hands
off to the game handler exactly once, with the entry mode/stack unchanged. The original combo-installer operands remain at +0x10.

The installed microcode buffer is IWRAM 0x030038d0..0x03003ed0, after native
statics and below the display flag. MICC +0x498 holds a state-address literal,
followed by the controller/fade code. Three state/config words live at +0x5f4;
build checks enforce the code and state limits. The frontend supplies settings
at RAM1 +0x61000, and the installer uploads these settings with the microcode.
All key polling stays in the game bank. No arbitrary game RAM is reserved.

Hold start, release, menu and exit transitions enqueue complete 26-byte MCU
FCI packets to update the state word at 0x088505f4. There is no completion
spin in the game IRQ and no write on an unchanged poll. The next IRQ retries
only when the MCU is idle, so queued state is visible before it is polled
again. The held timestamp uses the low 16 bits of the latched millisecond
clock, with unsigned 16-bit subtraction across wrap and a 3000 ms threshold.
The chord has priority.
Idle is 0, held timestamps have tag 1, menu/release-gate is 0xa2 and exit is 2.

The native capture's redundant immediate-DMA poll and blank-value load are
replaced in the uploaded buffer at MICC +0xde with eight Thumb bytes. They
load the state byte through the +0x498 literal and subtract 2: menu 0xa2
selects the original forced blank 0xa0, while exit 2 selects a black backdrop
with the fade still active. All remaining capture/resume and save code is
unchanged. This is installed before the game starts, rather than relying on
a live one-byte MCU code patch during exit.

The SST dispatcher routes exit 2 to native Exit Game at 0x0200a3d5. Ordinary
menu requests enter 0x0200a7d1 and resume with the release gate armed. The
early CRT display gate also recognises exit 2 and keeps the native theme
hidden. Native RT boot handles saves and the powered-return eject check;
cold boot cannot replay an old return. Games without a native IRQ patch,
or with the native in-game menu disabled, still cannot use GBA shortcuts.

### GBA hold-return fade

The entire fade runs from MICC, in the same game mapping as the controller.
After a committed exit it waits for VBlank, stops all four DMA channels and
audio, enables darkening in all windows and fades the frozen game frame over
nine VBlanks. It then leaves only the darkened backdrop. There is no jump to
a separate menu-ROM fade stage and no menu-bank switch before the fade.
The installed native blank selector and early CRT gate keep capture/reboot
black; the frontend uses its existing fade-in and cartridge eject replay.

The local IRQ test 5 includes an optional diagnostic About line. Its bridge
writes a build marker before launching the frontend; the frontend reads and
consumes it. About reports firmware OK only when the matching bridge supplied
the marker. A missing marker reports FW mismatch. Normal builds omit this diagnostic.
Build with `--diagnostics` only for a local test package.

IRQ test 3 had forced IRQ mode after invoking the game handler as a
subroutine. A system-mode entry fixture reproduces a lost-stack failure.
IRQ test 4 restored the original tail handoff and removed that mode write,
but the user confirmed that IRQ4 was installed and games still white-screened.
That software correction was insufficient on hardware.

IRQ test 5 restores the register-unlock ordering used by the last build that
loaded games: mode 0xae in the ROM header, mode 0xaf only inside MICC, and
mode 0xae before returning to ROM. The builder rejects header instructions
that unlock the registers; the wrapper fixture now checks locked mode on
entry to its RAM-resident controller. Earlier fixtures executed the header
from console RAM and did not model the cartridge bus/register overlay.
The busy guard also moves inside MICC. The user confirmed that this build
works on the Pro; it is the basis for the EverDrive-only v1.3.1 release.
That result supports the ordering change without proving the exact bus-level
cause of the earlier failure.

Software checks include 1,200 short taps, asynchronous state visibility,
no controller status spins, native tail handoff in IRQ/system contexts,
locked-register controller entry, busy-MCU bypass with and without cheats,
repeated menu use and the 16-bit timer boundary. The fade test
executes the unmodified production MICC fade binary and the actual installed
blank-selector instructions in mGBA: mode 3/4, windows, active HBlank DMA,
continuous black hold and shared frontend fade-in. It separately checks the
normal-menu marker still selects forced blank. The bridge test enters the
real patched CRT from black and checks every subsequent frame. Physical
IRQ timing, full capture/resume and save recovery still need cartridge tests.

Satoru is built reproducibly from the pinned v1.11 source tree using
`tools/build_satoru_slot.py`. Its input loop reuses the Omega hotkey state
machine and physical GBA VBlank clock. Hold-return and the Exit tile both
finish the normal SRAM backup and config write, preserve raster IRQ handling
through a black fade, then perform a native RT reboot. All bank-switching SDK
functions, their memset dependency, and the reset routine execute from EWRAM.
The CPU/save format is unchanged. The production build has 488 bytes between
static IWRAM data and the user stack top; software fixtures check canaries,
GB/GBC save persistence, default/rebound/disabled controls and gradual fades.
The assembler's ordered IWRAM data sections are explicitly KEEP'ed under link
GC: dropping .iwram.end.103 removed eight bytes and invalidated the CPU's
constant WRAM/HRAM offsets. Builds now assert both exported addresses equal
GLOBAL_PTR_BASE plus their CPU offsets. Regression fixtures run a real GB CPU
WRAM heartbeat across repeated menu open/close cycles, rather than treating a
live GBA display clock as evidence that the emulated game is still running.
MCU/bank switching and save flushing still require physical cartridge testing.

Build/test commands:

~~~
python tools/build_satoru_slot.py --source path/to/Satoru-1.11 --install
python tools/build_satoru_slot.py --source path/to/Satoru-1.11 --test
python tools/test_satoru_slot.py --core path/to/mgba_libretro.dll
python tools/test_everdrive_hotkeys.py --core path/to/mgba_libretro.dll
~~~

### Emulator border defaults

The slot. build starts with auto SGB and Satoru borders off. Startup clears only
the two Satoru border bits from the loaded configuration, preserving its menu
design bits and the other emulator settings. The SGB border drawing routine
honours the auto-border flag, so GB games cannot add their border just by
sending packets. SGB palettes and colour attributes remain active, and dual
SGB/GBC games skip the border-capture dry run. The existing emulator border
options remain available for explicit use during a session; a new boot starts
with black margins again. Existing battery saves do not need to be deleted.

`tools/test_satoru_borders.py` runs real SGB-capable homebrew GB/GBC programs,
checks every margin pixel, saves a border-on preference through the menu and
checks the defaults after a full reset.

## Firmware integrity

Input is the exact [official v26.1026 EFU](https://krikzz.com/pub/support/everdrive-gba/pro-series/firmware/edgba-pro-fw-v26.1026.efu).
Full SHA-256: c44b70a569a3df904c23488c94670ea5b8fce1b264b009378d18ee50e5f7467f.
Menu SHA-256: cb7d312169fdd05c9c1a88db5ea94a7bb8b456bd9f53bc2c7062f2a1ee41faf7.
Other inputs are rejected.

The parser checks the Pro magic, 64-byte header, entry counts, body length,
header CRC-32 (first 28 bytes), body CRC-32, each file's size/CRC-32, names and
16-byte FF alignment. The original EFU round-trips byte for byte. Repacking
changes only menu.dat and dependent length/CRC fields. Every non-menu entry,
including MCU, FPGA, ROM database and themes, is checked byte for byte.
The original EFU is included separately under RESTORE.

The tools construct/verify files locally and never flash hardware. The earlier
IWRAM package was installed and boots/launches games on hardware. The current
polish package still needs physical checks of settings, artwork and transitions.

## Pinned ABI and memory

These are private v26.1026 addresses, not a supported public ABI.

| Item | Address |
| --- | --- |
| Browser call | menu offset 0x28a |
| Veneer, native r5 boot mode passed to r0 | offsets 0xc4 through 0xcf |
| Native browser | Thumb 0x02006011 |
| Native prepare | Thumb 0x02003071, arguments (path, 1) |
| Native start | Thumb 0x02003275, argument **0** |
| Native mode/IGM dispatcher | Thumb 0x0200a345 |
| ROM hook loader | ROM 0x08014000 |
| Hook image storage / execution | ROM 0x08014200 / IWRAM 0x03004000 |
| Native display request flag | IWRAM 0x03003ff0 |
| Native display setter gate | EWRAM 0x0200be64 |
| Checksummed mailbox | RAM1 offset 0x60000 |
| Frontend | RAM1 offset 0x400000, maximum 2 MiB |
| Favourites records | RAM1 0x600000 to 0x663000 |
| Artwork cache | RAM1 0x680000 to 0x740000 |
| File table | RAM1 0x7a0000 to 0x7ad000 |
| Native save cache, untouched | RAM1 0x7e0000 to 0x800000 |

The native CRT entry is wrapped only to set black and capture the display request.
The native CRT still relocates into EWRAM;
the veneer enters the ROM loader, which relocates the hook into IWRAM before IO.
Native operations restart the native CRT first. The patched menu remains
within its 256 KiB reservation. Frontend limits remain 512 games per shelf and
filenames shorter than 100 bytes including extension.

## Build and tests

Windows, devkitPro gba-dev, Python with Pillow:

~~~powershell
python tools/build_everdrive.py --firmware path/to/edgba-pro-fw-v26.1026.efu --converter "path/to/Label Converter.exe"
python tools/test_everdrive_firmware.py --original path/to/edgba-pro-fw-v26.1026.efu --package dist/everdrive-pro-firmware
python tools/test_everdrive_bridge.py --stock-menu path/to/original/menu.dat --core path/to/mgba_libretro.dll
python tools/test_everdrive_payload.py --core path/to/mgba_libretro.dll
python tools/test_everdrive_filesystem.py --tcc path/to/tcc
python tools/test_everdrive_frontend.py --tcc path/to/tcc
python tools/test_satoru.py --core path/to/mgba_libretro.dll
~~~

Tests cover EFU round-trip/corruption checks, exact non-menu preservation,
stock restore identity, cold boot entering the frontend, real native CRT,
Normal-mode IGM setup, visible native SST/browser versus black launch,
frontend CRT/UI and the filesystem adapter. MCU/loader calls are mocked in
emulator tests: physical save correctness, SD timing and the new transitions
still need testing.

First hardware checks: install, power-cycle into slot., native L+R menu in a
supported GBA game, saves after another game and power-off, return/eject,
GB/GBC launch/save/return, and stock restore. Use copied saves initially.

## Sources

- [Official Pro manual](https://krikzz.com/pub/support/everdrive-gba/pro-series/ed-gba-pro-manual.pdf)
- [Official Pro SDK](https://github.com/krikzz/gba-pro-pub), MIT,
  commit cb1dc20e8a642469f2c089126e8c49ea50822e6e.
- [EDLINK](https://github.com/krikzz/EDLINK),
  commit 44ed62d6af1c75a9b6a41e3cdef536dd0b205d55.
- [Earlier SDK](https://github.com/krikzz/gba-ed-pub),
  [everdrive-cfw](https://github.com/shinyquagsire23/everdrive-cfw),
  [Warp Drive for Mini](https://github.com/sergiosmartdesign/Warp-Drive).
  Mini SD/register drivers are not interchangeable with the Pro MCU API.
