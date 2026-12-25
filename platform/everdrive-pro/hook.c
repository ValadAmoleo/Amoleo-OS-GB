/* Version-pinned bridge for the stock v26.1026 menu. Called only at the
   normal file-browser boundary, after stock initialisation/save recovery.
   The stock SST menu/save/Exit Game handlers are preserved. */
#include <gba_types.h>
#include <string.h>
#include "vendor/everdrive.h"
#include "bridge.h"
#include "boot_diag.h"
#include "hotkeys.h"
#include "native_hotkeys_data.h"
extern void SlotEd_ResetStock(void) __attribute__((noreturn));

typedef unsigned (*PrepareRom)(const char*,unsigned);
typedef unsigned (*StartRom)(unsigned);
typedef unsigned (*StockBrowser)(void);

static unsigned native_browser(void)
{
    return ((StockBrowser)0x02006011)();
}

static void native_hotkeys(unsigned resume)
{
    SlotEdHotkeys keys;
    unsigned state[3];
    unsigned char *microcode=(unsigned char*)0x030038d0;
    memcpy(&keys,(const void*)SLOT_ED_KEYS_ADDRESS,sizeof(keys));
    if(!SlotEd_KeysValid(&keys))return;
    memcpy(microcode,(const void*)0x0200dfd4,0x600);
    memcpy(microcode+SLOT_ED_IRQ_CODE_OFFSET,slot_ed_irq_control,sizeof(slot_ed_irq_control));
    state[0]=resume?0xa2:0;state[1]=keys.enabled?keys.hold:0;state[2]=keys.menu;
    /* The native installer uploads this entire buffer to MICC. Reading the
       hotkey state there avoids exposing menu PSRAM to game DMA on taps. */
    memcpy(microcode+SLOT_ED_IRQ_STATE_OFFSET,state,sizeof(state));
    /* Native immediate DMA already stalls the CPU until completion. Reuse
       its redundant poll plus MOVS blank value to select the display blank
       from our capture state: menu 0xa2 -> forced blank 0xa0, exit 2 -> 0.
       The literal at +0x498 is always within this Thumb LDR's reach. */
    static const unsigned short blank[]={0x4aee,0x7812,0x3a02,0x46c0};
    memcpy(microcode+0xde,blank,sizeof(blank));
    *(unsigned*)0x0200e568=(unsigned)microcode;
    *(unsigned*)0x0200e56c=(unsigned)slot_ed_irq_template+0x10;
    *(unsigned*)0x0200e570=(unsigned)slot_ed_irq_cheats_template+0x10;
    *(unsigned*)0x0200e574=(unsigned)slot_ed_irq_template;
    *(unsigned*)0x0200e578=(unsigned)slot_ed_irq_cheats_template;
    *(unsigned*)0x0200e584=sizeof(slot_ed_irq_template);
}

#include "game_options_bridge.h"

static void boot_failure(unsigned stage,const char *text,unsigned error)
{
    REG_IME=0;
    SlotEd_DiagStage(stage,text,error);SlotEd_DiagText("B: original EverDrive menu",12,114);
    /* Re-enter the native CRT to rebuild its graphics after the diagnostic. */
    while(1)if((~REG_KEYINPUT)&KEY_B){
        SlotEdMailbox mailbox={0};mailbox.magic=SLOT_ED_MAGIC;mailbox.action=SLOT_ED_BROWSER;
        strcpy(mailbox.path,SLOT_ED_PAYLOAD_PATH);mailbox.checksum=SlotEd_Checksum(&mailbox);
        ed_fci_wr(SLOT_ED_MAILBOX_FCI,&mailbox,sizeof(mailbox));
        ed_bootmod_set(BMOD_GBA_REBOOT);SlotEd_ResetStock();
    }
}

unsigned SlotEd_MenuHook(unsigned mode)
{
    SlotEdMailbox mailbox;
    unsigned result,interrupts=REG_IME;
    REG_IME=0;
    if(mode==BMOD_GBA_SST){
        unsigned action=0;
        ed_fci_rd(SLOT_ED_KEY_STATE_FCI,&action,sizeof(action));
        if(action==2){
            *(volatile unsigned*)0x03003ff0=0;SlotEd_BlackScreen();REG_IME=interrupts;
            return ((unsigned(*)(void))0x0200a3d5)(); /* native Exit Game */
        }
        native_hotkeys(1);REG_IME=interrupts;
        return ((unsigned(*)(void))0x0200a7d1)();
    }
    /* A maintenance file requests the original browser; only its updater may
       install it. Never consume/delete/flash restore.efu ourselves. */
    if(!ed_fs_file_test((u8*)"restore.efu")){
        *(volatile unsigned*)0x03003ff0=1;REG_IME=interrupts;
        return native_browser();
    }
    memcpy(&mailbox,(const void*)SLOT_ED_MAILBOX_ADDRESS,sizeof(mailbox));
    if(!SlotEd_Valid(&mailbox)){
        memset(&mailbox,0,sizeof(mailbox));
        mailbox.magic=SLOT_ED_MAGIC;
        strcpy(mailbox.path,SLOT_ED_PAYLOAD_PATH);
    }
    if(mode==BMOD_GBA_REBOOT && mailbox.action==SLOT_ED_BROWSER){REG_IME=interrupts;return native_browser();}
    if(mode==BMOD_GBA_REBOOT && mailbox.action==SLOT_ED_LAUNCH){
        /* Consume before starting. A launch error cannot create a reboot loop. */
        mailbox.action=SLOT_ED_IDLE;
        mailbox.checksum=SlotEd_Checksum(&mailbox);
        ed_fci_wr(SLOT_ED_MAILBOX_FCI,&mailbox,sizeof(mailbox));
        REG_IME=interrupts;
        result=native_game_launch(&mailbox);
        boot_failure(0xe008,"Game launch failed",result);
    }
    SlotEd_BlackScreen();
#ifdef SLOT_ED_TEST_BUILD
    {unsigned build=SLOT_ED_TEST_BUILD_ID;ed_fci_wr(SLOT_ED_TEST_BUILD_FCI,&build,sizeof(build));}
#endif
    mailbox.action=SLOT_ED_IDLE;mailbox.boot_mode=mode;
    mailbox.checksum=SlotEd_Checksum(&mailbox);
    ed_fci_wr(SLOT_ED_MAILBOX_FCI,&mailbox,sizeof(mailbox));
    result=ed_fs_file_open((u8*)SLOT_ED_PAYLOAD_PATH,FA_READ);
    if(result)boot_failure(0xe003,"Cannot open FRONTEND.BIN",result);
    unsigned size=ed_fs_file_available();
    if(size<192 || size>0x200000){ed_fs_file_close();boot_failure(0xe004,"Invalid frontend size",size);}
    result=ed_fs_file_read_fci(SLOT_ED_PAYLOAD_FCI,size);
    if(ed_fs_file_close())result=1;
    if(result)boot_failure(0xe006,"Frontend read failed",result);
    if(memcmp((const void*)(SLOT_ED_PAYLOAD_ADDRESS+0xac),"SLTP",4))
        boot_failure(0xe007,"Payload window mismatch",*(volatile unsigned*)(SLOT_ED_PAYLOAD_ADDRESS+0xac));
    /* Enter the payload's normal CRT. Its data/BSS replace stock work RAM.
       Every later native operation reboots through the stock CRT first. */
    __asm__ volatile("bx %0"::"r"(SLOT_ED_PAYLOAD_ADDRESS):"memory");
    __builtin_unreachable();
}
