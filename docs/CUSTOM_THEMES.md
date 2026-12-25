# Custom backgrounds

Theme Studio prepares a custom background and slot colour for EZ-FLASH Omega,
the original Omega DE (Rev A/B), and EverDrive GBA Pro. It is one Windows EXE;
no Python, compiler or internet connection is needed.

1. Open **THEME_STUDIO/Theme Studio.exe** from the extracted release and click **Choose image**. PNG, JPEG, WebP and BMP work.
2. Leave **Keep image proportions** on for a centred crop, or turn it off to
   stretch the whole image across the screen. The app resizes it automatically.
3. Choose a black, white or custom slot colour. Use the **Skeuomorphic** checkbox
   to preview either cartridge and slot style. The two styles share the tint.
4. Select your cartridge and the top level of its SD card. Click **Save to SD card**.
5. Safely eject the card and restart the GBA. In slot. advance, open Settings
   and change **Appearance** to **Custom**.

Install slot. advance v1.4 or later before using Custom appearance.
Theme Studio saves only `SYSTEM/SLOT/THEME.BIN`; it does not include, copy or
install firmware. For later background changes, save the theme and restart.
The file is the same for all three cartridges and can be copied between cards.
Your games, saves, settings, username and cartridge artwork stay in place.

The font, titles and Home/Settings controls in the preview let you check those
views; they do not change your cartridge's settings. Font and Show titles are
available in the firmware's Settings on all three cartridges.

## Implementation and checks

The v1.4 loader reads one fixed-format file during startup, before displaying
the shelf. It verifies its dimensions, length, reserved fields, native colours
and CRC, then keeps its background and four slot layers in reserved PSRAM.
An absent, truncated, damaged or unsupported file falls back to Wood and leaves
Custom out of the appearance cycle. There is no filesystem access or image
conversion during drawing. The artwork cache retains its previous capacity.

The file is 113,320 bytes: a 40-byte little-endian header and 113,280 bytes of
native GBA RGB555 pixels. The header is `8sHHI8HII`: `SLTTHM1\0`, width 240,
height 160, payload length, eight UI colours, CRC-32 and zero reserved flags.
The CRC covers the first 32 header bytes followed by the payload. The palette
is footer ink, body ink, panel background, panel ink, selection background,
selection ink, shadow and chosen tint. The payload is a 240×160 background,
then 240×19 realistic base/front and flat base/front layers. Only the layers
use `0x8000` as a transparent pixel. Pixel data uses GBA channel order, not BMP
channel order.

Omega reserves page-zero PSRAM `0x08FB0000..0x08FCBA80`, below its existing
artwork cache. Pro reserves `0x08740000..0x0875BA80`, between its artwork cache
and file table. Compile-time assertions check these boundaries. No full-screen
buffer is added to EWRAM.

The Windows preview DLLs compile the actual `slot_render.h` and shelf renderer.
A GBA fixture checks all 38,400 RGB555 pixels against them in mGBA across Black, White and custom
colours, both backends, fonts, cartridge styles, title visibility and Home/Settings
screens.
Filesystem integration tests cover configuration persistence, failed reads,
corruption, incremental redraw and the absence of SD reads during drawing.
Physical-cartridge performance and installation still require hardware tests.

The realistic tint keeps local shading differences instead of compressing
texture contrast. Its circular mask preserves only the metal screw head.
The 6x6 footprint excludes the lower highlight of the plastic recess, which
continues to take the selected tint. The flat
housing uses a linear-light average of the complete visible realistic plastic,
including highlights and shadows, and excluding the metal and empty opening.
It is rounded to the nearest displayed GBA colour. Pure black/white leave one
native colour step of headroom for realistic texture.

Flat mode retains the separate housing, recess, opening and rim roles from
[slot's original renderer](https://github.com/slot-cfw/slot/blob/main/crates/slot-ui/src/slot_chrome.rs).
Dark uses its original palette relationships; light uses the existing light
counterparts in slot. advance. Colour changes preserve those relationships,
rather than forcing a black slit and a faint rim. The opening continues down
through the curved cut-out, as it does upstream. Footer text contrast is chosen
against the finished housing colour.

Each base includes its finished foreground. Screens that draw only the base,
including Settings, therefore show the complete footer on existing firmware.
The front layer is drawn again after the cartridge to preserve insertion
occlusion. The on-card format and firmware loader are unchanged. Re-save
older themes with this version to apply the corrected layers.

## Built-in themes

Wood and Dark use the same Black slot layers; Light uses White. These eight
compiled layers come from the same generator as custom themes, so they share
the corrected screw mask, texture contrast, averaged flat colour, curved
opening and complete Settings footer. Updating built-in themes requires a
kernel update; Theme Studio continues to write only the custom theme file.

For a slot-only asset update before rebuilding the kernels:

```powershell
python tools/generate_assets.py --slots-only
```

This preserves backgrounds, cartridge artwork, fonts and boot art. Both the
kernel generator and preview-resource builder read the original PNGs through
`slot_sources.py`, preventing repeated builds from re-tinting generated layers.
Regression tests check that the compiled layers equal Theme Studio's presets
and compare Wood, Dark and Light against the actual ARM framebuffer.

## Build the standalone application

With Python/Pillow, TinyCC and PyInstaller installed:

```powershell
python tools/fetch_theme_examples.py
python tools/build_theme_resources.py --tcc path/to/tcc
python tests/test_theme_model.py
python tools/test_theme_preview.py --core path/to/mgba_libretro.dll
python tools/build_theme_app.py --bundler-path path/to/PyInstaller --tcl-library path/to/tcl8.6
```

The first command downloads only the three pinned preview labels. The EXE
embeds the converted example carts, both native preview libraries and the
stock images needed to build a theme. Its explicit resource allowlist excludes
firmware and old cached update files. It does not bundle a compiler or source
checkout. Build caches and example scans stay outside Git.
