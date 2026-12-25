/* Local slot. advance integration; Satoru's CPU and save format are unchanged. */
#include "includes.h"
#include "slot_emulator_controls.h"
#include "slot_emulator_fade.h"
#include "hotkeys.h"
extern int main_ui_selection;
extern void SlotEd_ResetStock(void) __attribute__((noreturn,long_call));
/* SDK entry points linked into EWRAM, since they switch cartridge banks. */
extern void ed_init(unsigned char) __attribute__((long_call));
extern void ed_bootmod_set(unsigned short) __attribute__((long_call));
volatile unsigned Slot_SatoruVBlanks EWRAM_BSS;
volatile unsigned Slot_SatoruFade EWRAM_BSS;
static SlotEmulatorControls slot_keys EWRAM_BSS;
static unsigned slot_hold EWRAM_BSS,slot_menu EWRAM_BSS,slot_exit EWRAM_BSS;
static volatile unsigned slot_fade_clock EWRAM_BSS,slot_fade_level EWRAM_BSS;
/* The SDK's aggregate initialiser calls memset after switching banks. Supply
   it in RAM too, rather than letting newlib resolve that call back into ROM. */
void * __attribute__((section(".ewram"),long_call)) memset(void *dest,int value,size_t size)
{
    volatile unsigned char *out=dest;size_t i;
    for(i=0;i<size;i++)out[i]=(unsigned char)value;
    return dest;
}
#ifdef SLOT_SATORU_TEST
volatile unsigned Slot_SatoruTestExit EWRAM_BSS;
#endif
static __attribute__((section(".ewram"),long_call,noinline)) void slot_read_keys(SlotEdHotkeys *keys)
{
#ifdef SLOT_SATORU_TEST
    *keys=(SlotEdHotkeys){SLOT_ED_KEYS_MAGIC,SLOT_DEFAULT_RETURN_KEY,SLOT_DEFAULT_MENU_KEYS,1,0};
    keys->check=~(keys->magic^keys->hold^keys->menu^keys->enabled);
#else
    volatile unsigned short *mode=(volatile unsigned short*)0x0800008e;
    volatile unsigned *source=(volatile unsigned*)SLOT_ED_KEYS_ADDRESS;
    unsigned *dest=(unsigned*)keys,i;
    *mode=0xad;
    for(i=0;i<sizeof(*keys)/4;i++)dest[i]=source[i];
    *mode=0xaa;
#endif
}
void Slot_SatoruInit(void)
{
    SlotEdHotkeys keys;slot_read_keys(&keys);
    slot_hold=SLOT_DEFAULT_RETURN_KEY;slot_menu=SLOT_DEFAULT_MENU_KEYS;
    if(SlotEd_KeysValid(&keys)){slot_hold=keys.enabled?keys.hold:0;slot_menu=keys.menu;}
    memset(&slot_keys,0,sizeof(slot_keys));slot_keys.blocked=1;
    slot_exit=0;Slot_SatoruVBlanks=0;Slot_SatoruFade=0;slot_fade_clock=0;slot_fade_level=0;
}
unsigned Slot_SatoruInput(unsigned held)
{
    unsigned action=Slot_EmulatorKeys(&slot_keys,held,Slot_SatoruVBlanks,slot_hold,slot_menu);
    if(action==2)slot_exit=1;
    return action;
}
unsigned Slot_SatoruTakeExit(void){unsigned action=slot_exit;slot_exit=0;return action;}
void Slot_SatoruResume(void){memset(&slot_keys,0,sizeof(slot_keys));slot_keys.blocked=1;}
void Slot_SatoruApplyFade(void)
{
    unsigned request=Slot_SatoruFade,clock=Slot_SatoruVBlanks;
    if(!request)return;
    if(clock!=slot_fade_clock){slot_fade_level=request-1;slot_fade_clock=clock;}
    Slot_EmulatorApplyFade(slot_fade_level);
}
void Slot_SatoruFadeBlack(void)
{
    unsigned level;
    slot_fade_clock=Slot_SatoruVBlanks;slot_fade_level=0;
    for(level=0;level<=16;level+=2){
        unsigned previous=slot_fade_clock;Slot_SatoruFade=level+1;
        Slot_EmulatorWaitBlank();
        while(previous==slot_fade_clock || slot_fade_level!=level){}
    }
    Slot_EmulatorHoldBlack();Slot_SatoruFade=0;
}
void __attribute__((section(".ewram"),long_call,noreturn)) Slot_SatoruReturn(void)
{
#ifdef SLOT_SATORU_TEST
    Slot_SatoruTestExit++;
    for(;;){}
#else
    /* Native RT boot stops the MCU handlers and flushes the normal save cache.
       SRAM backup/config writing has already completed in ui.c. */
    ed_init(0);ed_bootmod_set(0x5452);SlotEd_ResetStock();
#endif
}
