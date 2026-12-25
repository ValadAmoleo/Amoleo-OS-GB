#ifndef SLOT_ED_RETURN_H
#define SLOT_ED_RETURN_H
#include "slot_return.h"
static unsigned slot_return_pending,slot_return_platform;
static char slot_return_filename[100];
static char slot_return_path[256] EWRAM_BSS; /* the file that was running */
static void Slot_ArmReturn(const char *name,unsigned platform,unsigned options)
{(void)name;(void)platform;(void)options;}
static void SlotEd_NativeMenu(void);
#endif
