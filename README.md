# Amoleo · OS for Game Boy

The Amoleo · OS menu for the [Krikzz](https://krikzz.com) EverDrive GB X7.

> **Built on Krikzz's menu.** Amoleo · OS for Game Boy is a set of patches to the EverDrive GB X7's stock menu, `GBCOS.BIN` (OS v1.06), which is Krikzz's work. The loader, the in-game menu and saving underneath it are all theirs, and full credit is due to them.
>
> **You need your own copy.** Krikzz's menu is not included here, patched or not. This project is not made or endorsed by Krikzz. Please don't report problems with it to them.
>
> **An experiment and a learning project.** This is a personal project of mine for trying out ideas and learning. You are welcome to use and fork it, but for most users I recommend [Krikzz's official OS](https://krikzz.com).

**For the main Amoleo · OS readme, including features, screenshots and installation, please go to [Amoleo-OS](https://github.com/ValadAmoleo/Amoleo-OS).**

## Building

```sh
git clone --recursive https://github.com/ValadAmoleo/Amoleo-OS-GB.git
```

Put your stock `GBCOS.BIN` in a folder outside the repository as `out/GBCOS.BIN`, and from that folder run `python path/to/Amoleo-OS-GB/tools/x7-menu/patch_screen.py`. See the [menu notes](tools/x7-menu/README.md). `hub/` is the main repository; in an existing clone, run `git submodule update --init`.

## Thanks

- [Krikzz](https://github.com/krikzz), for the EverDrive GB X7 and its menu.
- [slot.](https://github.com/slot-cfw/slot) by Brandon Kowalski and contributors, with cartridge artwork by [Markus](https://github.com/MarkusMaribu): the design the menu follows.
- [slot. advance](https://github.com/FrankieT19/slot-advance) by [frankiet19](https://github.com/FrankieT19), where Amoleo · OS began.

## Licence and trade marks

The Amoleo · OS code is [GPL-3.0-or-later](LICENSE). That licence does not cover Krikzz's menu.

"Amoleo" and "Amoleo OS" identify my own projects, published at [www.amoleo.com](https://www.amoleo.com), and are not covered by the code's licence. See [Licence and trade marks](https://github.com/ValadAmoleo/Amoleo-OS#licence-and-trade-marks).
