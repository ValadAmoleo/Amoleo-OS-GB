/* slot. advance's shared frontend on the Pro MCU filesystem and native loader. */
#include <gba.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "cart.h"
#include "vendor/everdrive.h"
#include "filesystem.h"
#include "bridge.h"
#include "hotkeys.h"
#include "boot_diag.h"

#define SLOT_EVERDRIVE_PRO 1
#define MAX_files 512
#define MAX_path_len 256
#define MAX_pReadCache_size 0x20000
#define LAUNCHER_FILE_LIST_PSRAM_ADDRESS 0x087A0000u
#define LAUNCHER_VIEW_LIST 0
#define SD_list 0
#define VideoBuffer ((u16*)0x06000000)
typedef struct {char filename[100];unsigned filesize;} FM_FILE_FS;
_Static_assert(LAUNCHER_FILE_LIST_PSRAM_ADDRESS+MAX_files*sizeof(FM_FILE_FS)<=0x087E0000u,
               "File list overlaps the EverDrive save cache");
#define pFilename_buffer ((FM_FILE_FS*)LAUNCHER_FILE_LIST_PSRAM_ADDRESS)
static FM_FILE_FS pFilename_temp;
static unsigned char pReadCache[MAX_pReadCache_size] EWRAM_BSS __attribute__((aligned(4)));
static signed char g_ui_audio_buffer[8192] EWRAM_BSS __attribute__((aligned(4)));
static char currentpath[256];
static unsigned folder_total,game_total_SD,recents_view_active,launcher_active_page;
static unsigned gl_show_Thumbnail,launcher_carousel_animations,launcher_sounds_enabled=1,slot_loading_dark;
static unsigned gl_reset_on=1,gl_rts_on,gl_sleep_on,gl_boot_mode_pref;
static FIL gfile;
static DIR dir;
static FILINFO fileinfo;
static void delay(unsigned ticks){while(ticks--)__asm__ volatile("nop");}
#include "slot_audio_driver.h"
static void UIAudio_PlayBack(void){}

static void SlotEd_WriteFci(u32 address,void *data,u32 length) IWRAM_CODE;
static void SlotEd_WriteFci(u32 address,void *data,u32 length)
{
    unsigned interrupts=REG_IME;REG_IME=0;
    ed_fci_wr(address,data,length);
    REG_IME=interrupts;
}
#define ed_fci_wr SlotEd_WriteFci

static void SlotEd_Copy(const void *source,void *destination,unsigned length)
{
    uintptr_t address=(uintptr_t)destination;
    if(address>=0x08040000u && address+length<=0x08800000u){
        ed_fci_wr(ADDR_FCI_RAM1+(address-0x08000000u),(void*)source,length);
    }else dmaCopy(source,destination,length);
}
#undef dmaCopy
#define dmaCopy(source,destination,length) SlotEd_Copy(source,destination,length)

static void SetPSRampage(unsigned page){(void)page;}
static void Launcher_StoreFileRecord(unsigned index,const char *name,unsigned size)
{
    FM_FILE_FS *records=(FM_FILE_FS*)pReadCache;
    memset(&pFilename_temp,0,sizeof(pFilename_temp));
    size_t length=strlen(name);
    if(length>=sizeof(pFilename_temp.filename))return;
    memcpy(pFilename_temp.filename,name,length+1);
    pFilename_temp.filesize=size;
    memcpy(&records[index],&pFilename_temp,sizeof(pFilename_temp));
}
static void Sort_file(unsigned count)
{
    unsigned gap,i,j;
    FM_FILE_FS *records=(FM_FILE_FS*)pReadCache;
    FM_FILE_FS item,probe;
    /* The framebuffer is scratch while the already-presented blank shelf is
       scanned. Sort locally, then transfer once instead of one MCU command
       for every comparison/move in a large library. */
    for(gap=count/2;gap;gap/=2)for(i=gap;i<count;i++){
        memcpy(&item,&records[i],sizeof(item));
        for(j=i;j>=gap;j-=gap){
            memcpy(&probe,&records[j-gap],sizeof(probe));
            if(strcasecmp(probe.filename,item.filename)<=0)break;
            memcpy(&records[j],&probe,sizeof(probe));
        }
        memcpy(&records[j],&item,sizeof(item));
    }
    if(count)dmaCopy(records,pFilename_buffer,count*sizeof(*records));
}
#define UNBCD(x) (((x)&15)+(((x)>>4)*10))
static void rtc_enable(void){}
static void rtc_disenable(void){}
static void rtc_get(unsigned char datetime[7])
{
    RtcTime time;ed_rtc_get(&time);
    datetime[0]=time.yar;datetime[1]=time.mon;datetime[2]=time.dom;datetime[3]=0;
    datetime[4]=time.hur;datetime[5]=time.min;datetime[6]=time.sec;
}
static void rtc_gettime(unsigned char time[3])
{
    RtcTime rtc;ed_rtc_get(&rtc);time[0]=rtc.hur;time[1]=rtc.min;time[2]=rtc.sec;
}

static void wait_btn(void)
{
    unsigned armed=0;
    do{VBlankIntrWait();UIAudio_Update();scanKeys();if(!keysHeld())armed=1;}
    while(!armed || !(keysDown()&(KEY_A|KEY_B)));
}
static void Launcher_BeginLaunchScreen(void);
static void Launcher_EndLaunchIndicator(void){}
static void Slot_SetAddonOptions(unsigned theme,unsigned hold,unsigned menu)
{(void)theme;(void)hold;(void)menu;}
static unsigned SD_list_MENU(unsigned index,unsigned select,unsigned recent);
#include "emulator_files.h"
#ifdef SLOT_ED_TEST_BUILD
static unsigned slot_ed_running_firmware_test;
#endif
extern void SlotEd_ResetStock(void) __attribute__((noreturn));
#include "slot_frontend.h"

static void SlotEd_StoreMailbox(SlotEdMailbox *mailbox)
{
    mailbox->magic=SLOT_ED_MAGIC;mailbox->checksum=SlotEd_Checksum(mailbox);
    ed_fci_wr(SLOT_ED_MAILBOX_FCI,mailbox,sizeof(*mailbox));
}
static void SlotEd_NativeMenu(void)
{
    SlotEdMailbox mailbox={0};
    Slot_CancelArt();Slot_ClearNav();
    if(!Slot_SaveConfig()){Slot_Message("Settings write failed","Check card space");wait_btn();return;}
    mailbox.action=SLOT_ED_BROWSER;mailbox.platform=slot_count?Slot_GamePlatform(slot_index[slot_platform]):0;
    strcpy(mailbox.path,SLOT_ED_PAYLOAD_PATH);
    SlotEd_StoreMailbox(&mailbox);
    Slot_FadeBlack();UIAudio_Stop();
    ed_bootmod_set(BMOD_GBA_REBOOT);SlotEd_ResetStock();
}
static void Launcher_BeginLaunchScreen(void)
{
    /* Native loading follows the insertion directly, without a spinner/delay. */
}
static unsigned SD_list_MENU(unsigned index,unsigned select,unsigned recent)
{
    SlotEdMailbox mailbox={0};
    (void)select;(void)recent;
    /* Slot_Target has already checked that it fits. */
    snprintf(mailbox.path,sizeof(mailbox.path),"%s",slot_boot_path);
    mailbox.action=SLOT_ED_LAUNCH;mailbox.platform=Slot_GamePlatform(index);
    SlotGameOptions game={0};
    if(!mailbox.platform && !Slot_GameLoad(mailbox.path,&game)){
        Slot_Message("Game options unavailable","Check the SD card");wait_btn();return 0;
    }
    /* The firmware only knows a game's own "No". Tell it that for one that says
       Default while Settings says No, and mark it, as it may save this record. */
    if(!mailbox.platform && !game.features && !slot_addon && strlen(game.path)<SLOT_GAME_MARK){
        game.features=2;game.path[SLOT_GAME_MARK]=1;Slot_GameSeal(&game);
    }
    ed_fci_wr(SLOT_ED_GAME_FCI,&game,sizeof(game));
    SlotEdHotkeys keys={SLOT_ED_KEYS_MAGIC,slot_return_key,slot_menu_keys,slot_launch_reset,0};
    keys.check=~(keys.magic^keys.hold^keys.menu^keys.enabled);
    ed_fci_wr(SLOT_ED_KEYS_FCI,&keys,sizeof(keys));
    SlotEd_StoreMailbox(&mailbox);
    if(slot_ed_open_file)f_close(slot_ed_open_file);
    Slot_FadeBlack();UIAudio_Stop();
    ed_bootmod_set(BMOD_GBA_REBOOT);SlotEd_ResetStock();
}

int main(void)
{
    SlotEdMailbox mailbox;
    SlotEd_BlackScreen();
    irqInit();irqSet(IRQ_VBLANK,Slot_VBlank);irqEnable(IRQ_VBLANK);
    ed_init(0);UIAudio_Init();
#ifdef SLOT_ED_TEST_BUILD
    slot_ed_running_firmware_test=*(const volatile unsigned*)SLOT_ED_TEST_BUILD_ADDRESS;
    {unsigned consumed=0;ed_fci_wr(SLOT_ED_TEST_BUILD_FCI,&consumed,sizeof(consumed));}
#endif
    memcpy(&mailbox,(const void*)SLOT_ED_MAILBOX_ADDRESS,sizeof(mailbox));
    if(SlotEd_Valid(&mailbox) && mailbox.boot_mode==BMOD_GBA_RETURN){
        char actual[512];
        unsigned result=ed_dev_rom_path((u8*)actual,DEV_PATH_ROM);
        const char *expected=mailbox.path[0]=='/'?mailbox.path+1:mailbox.path;
        const char *current=actual[0]=='/'?actual+1:actual;
        const char *name=strrchr(mailbox.path,'/');
        if(!result && !strcasecmp(expected,current) && name && strlen(name+1)<sizeof(slot_return_filename)){
            strcpy(slot_return_path,mailbox.path);
            strcpy(slot_return_filename,name+1);slot_return_platform=mailbox.platform;slot_return_pending=1;
        }
    }
    if(!slot_return_pending){REG_BLDCNT=0xff;REG_BLDY=16;Slot_BootSplash();}
    Slot_Run();
}
