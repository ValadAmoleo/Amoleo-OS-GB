/* How the X5's shelf learns which game it has come back from: the note the
   hook in that game leaves in cartridge memory. */
#ifndef SLOT_X5_RETURN_H
#define SLOT_X5_RETURN_H
#include "slot_return.h"
#include "hook/hook.h"
static unsigned slot_return_pending,slot_return_platform;
static char slot_return_filename[100];
static char slot_return_path[256] EWRAM_BSS; /* the file that was running */
static unsigned slot_return_armed=3;         /* the platform being launched; 3: none */
static void Slot_ArmReturn(const char *name,unsigned platform,unsigned options)
{(void)name;(void)options;slot_return_armed=platform;} /* 3 disarms */
static void SlotEd_NativeMenu(void);
#endif
