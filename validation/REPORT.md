# v1.4 software audit

The audit corrected Chunky-font clipping on Omega Help, panel overflow in its hotkey hint, and overlapping DE LED labels/values. Both fonts now pass checks of the actual menu text, including every rebindable hotkey pair and all LED colours. The loading ring uses the custom background's contrast choice rather than treating every Custom appearance as dark.

Headings are centred, Help lists are centred as a group, and Chunky's settings baseline is raised by one pixel. Right-aligned values use the visible glyph edge. The game-options popup has equal nine-pixel padding inside its selection bar. Centred Chunky text uses the actual ink bounds rather than the blank columns of its character cells. The same renderer is used in Theme Studio.

The Pro native game-options transaction now recovers a valid backup before replacing it. Both native and frontend file moves reject existing destinations and clean up partial copies while retaining their source. Fault-injection tests cover backup, promotion, rollback, blocked cleanup, repeated retries and failed source deletion. Game-save fixtures remain unchanged.

## Verified results

- Omega frontend: 11,767 assertions, no failures. This includes the DE settings UI, font/title persistence, Help and menu bounds, artwork streaming, launch delegation and settings failures.
- Pro frontend: 5,663 assertions, no failures; normal and mixed favourites shelves, custom themes, font/title settings and artwork caching.
- Pro native game options: 483 assertions, no failures, including the new transaction regressions. Native ROM configuration routines pass a separate 1,941 checks.
- Real Pro filesystem adapter: both styles and all three shelves, repeated partial-copy failures, destination preservation and interleaved file handles.
- Text alignment: 228 visible-pixel checks, including every printable Chunky glyph, mixed headings, right alignment, equal settings/popup padding and vertical row centring.
- Theme model: 14 tests. Native preview matches every RGB555 pixel of the ARM renderer in 192 cases: 96 custom and 96 built-in, across both backends, fonts, styles, titles and Home/Settings.
- Standalone Theme Studio: 24 renders, three card-save targets, layout checks at 1100x820 and 1040x690, no clipped/garbled controls, no bundled firmware, and only `SYSTEM/SLOT/THEME.BIN` written.
- Pro firmware: valid nested CRCs, identical restoration firmware, unchanged non-menu components, matching payload and emulator files. Bridge: 16 cases; real payload CRT/settings smoke test passes.
- Pro return fade: four display variants remain black across handoff and fade back, with the native menu's display behaviour retained.
- Navigation: 84,000 comparisons against an independent spring model; mirrored directions and unchanged hold timing.
- Omega startup save: five fault/retry checks. Return context: 71 checks, including cold-start rejection. The latter used libtcc directly because Windows blocks the standalone tcc.exe with a DLL-relocation error.
- All three release ZIPs pass independent archive, file-list, binary/hash and README checks. Each contains the same `THEME_STUDIO/Theme Studio.exe`, the converter, an empty username file and its cartridge files. No demo previews or user games/saves are included.

## Build limits

| Target | Kernel bytes | Headroom below 2 MiB | Static EWRAM | IWRAM headroom to user stack |
| --- | ---: | ---: | ---: | ---: |
| omega | 1,743,628 | 353,524 | 249,912 | 10,280 |
| omega-de | 1,744,588 | 352,564 | 249,912 | 9,864 |

Both Omega addon patches remain 6,476 bytes. Pro's payload is 448,888 bytes, its bridge is 8,880 bytes and the EFU is 472,880 bytes; all build guards pass. Theme Studio is 19,239,868 bytes and embeds no firmware.

The current kernel hashes are recorded in [build-report.json](../build-report.json), the app hash in [its build manifest](../app/theme-build.json), and ZIP hashes in [release validation](release-validation.json).

## Limits

These are host/emulator and packaging checks. The v1.4 themes, Omega font/title additions, per-game launch/save choices and real SD error behaviour still need physical-cartridge confirmation. The existing native save paths, emulator formats and hardware-specific loaders are retained. No physical game-save reliability or universal game compatibility is inferred from these fixtures.

## Unreleased settings-flash fix (issue #2)

The NOR writer previously left IRQs enabled. On both Omega kernels,
`Slot_VBlank` resides in cartridge ROM, while `Save_info`, `Save_SET_info`
and `Read_S71NOR_ID` execute in IWRAM. Entering the ROM IRQ handler while
that NOR is in ID/erase/program mode can hang the kernel.

The writer now saves IME, disables IRQs before the NOR-ID command, and restores
the previous IME only after the final read-array reset. This also preserves
callers that already have interrupts disabled. The existing settings audio
preparation and native NOR commands remain intact.

The production-source regression runs both programming branches on both
backends with IME initially enabled and disabled. All NOR accesses remain
protected, the source buffer stays intact and IME is restored. Removing the
protection reproduces unprotected accesses in the test. This instrumented
bus check does not emulate NOR timing. Both kernels rebuild within budget,
and the 11,767-check frontend suite passes. Physical original-Omega
confirmation remains outstanding, so issue #2 stays open.

PR #4's macOS metadata filter is merged. The Windows converter has been
rebuilt and tested twice on disposable GBA/GB/GBC fixtures containing
AppleDouble files, a __MACOSX mirror and .DS_Store. It creates exactly nine
BMPs for three games, preserving input images, ROMs and save sentinels.
The contributor's complete 42-test converter suite passes.

These maintenance changes are in source and local test outputs. They are
not included in the published v1.4 downloads. The build limits above
are updated for the current source; release ZIP hashes still describe the
published, unchanged release.
