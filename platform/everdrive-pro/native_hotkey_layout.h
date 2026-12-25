#ifndef SLOT_ED_NATIVE_HOTKEY_LAYOUT_H
#define SLOT_ED_NATIVE_HOTKEY_LAYOUT_H

/* Inside the stock 0x600-byte MICC allocation, after capture/resume code.
   The controller ends before this three-word state/config block; cheats
   retain their complete allocation starting at +0x600. */
#define SLOT_ED_IRQ_CODE_OFFSET 0x498u
#define SLOT_ED_IRQ_STATE_OFFSET 0x5f4u
#define SLOT_ED_IRQ_STATE_ADDRESS (0x08800000u+SLOT_ED_IRQ_STATE_OFFSET)
#define SLOT_ED_IRQ_STATE_FCI (0x08850000u+SLOT_ED_IRQ_STATE_OFFSET)
#define SLOT_ED_IRQ_OPEN_GAME 0xafu
#define SLOT_ED_IRQ_LOCK_GAME 0xaeu

#endif
