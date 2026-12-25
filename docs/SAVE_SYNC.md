# Sharing GBA saves between the Omega DE and the GBA Pro

One card, two cartridges. `common/slot_savesync.h` decides which side changed
and copies it over the other; `tests/savesync_host.c` covers the rules.
**It is not called at launch yet.**

Before it is, this needs checking on a GBA Pro, because its firmware is closed:

1. When is `edgba/gamedata/<game>/bram.*` written: on return to the menu, at
   the next start, or only when another game is launched?
2. If that file is replaced on a computer and the same game is launched again,
   does the Pro load the new file, or keep the save cached in the cartridge?

A cached save would be played on from and written back over the newer one.

Still to do after that: call it before launch on both carts, the "which save?"
prompt, and on the Omega DE only after the pending write-back has run
(`Check_save_flag`). GB and GBC are not covered.
