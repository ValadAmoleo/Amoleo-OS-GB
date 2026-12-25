#ifndef SLOT_ED_HOTKEYS_H
#define SLOT_ED_HOTKEYS_H
#include <stdint.h>
#include "slot_hotkeys.h"
#include "native_hotkey_layout.h"
#define SLOT_ED_KEYS_ADDRESS 0x08061000u
#define SLOT_ED_KEYS_FCI 0x04061000u
#define SLOT_ED_KEYS_MAGIC 0x4b485453u
#define SLOT_ED_KEY_STATE_ADDRESS SLOT_ED_IRQ_STATE_ADDRESS
#define SLOT_ED_KEY_STATE_FCI SLOT_ED_IRQ_STATE_FCI
typedef struct {uint32_t magic,hold,menu,enabled,check;} SlotEdHotkeys;
static inline unsigned SlotEd_KeysValid(const SlotEdHotkeys *keys)
{
    return keys->magic==SLOT_ED_KEYS_MAGIC && Slot_SingleKey(keys->hold) &&
        Slot_MenuKeysValid(keys->menu) && keys->enabled<2 &&
        keys->check==~(keys->magic^keys->hold^keys->menu^keys->enabled);
}
#endif
