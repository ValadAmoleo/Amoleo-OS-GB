/* The Omega's share of the front end: launching through the kernel, NOR, and
   its own Settings rows. */
#ifndef SLOT_CART_FRONT_H
#define SLOT_CART_FRONT_H
#include "../../common/slot_settings_rows.h"
#include "../../common/slot_hotkeys_menu.h"
#include "../../common/slot_cartridge_settings.h"
static void Cart_AboutExtra(void){}
/* Offline-test diagnostic only, after the backend has recovered saves. A loader
   that clears EWRAM must fail closed rather than eject on boot. */
static void Cart_BootNotes(void)
{
#ifdef __arm__
    if(slot_return_request_seen) {
        const char *message=slot_return_save_failed?"Eject skipped: game save write-back is still pending.\n":
            slot_return_pending?"ROM return accepted: warm cookie matched.\n":
            "Eject skipped: SRAM request found, but the powered-session cookie was missing or changed.\n";
        UINT written;
        f_mkdir("/SYSTEM");f_mkdir(SLOT_DIR);
        if(f_open(&gfile,SLOT_DIR "/RETURN.TXT",FA_CREATE_ALWAYS|FA_WRITE)==FR_OK){
            f_write(&gfile,message,strlen(message),&written);f_close(&gfile);
        }
    }
#endif
}
/* Folder, file name and size of what is about to be launched: the kernel's
   loader wants them apart. */
static unsigned Cart_Target(unsigned index,unsigned version,char *folder,char *name,unsigned *size)
{
    char path[MAX_path_len];char *slash;
    if(!Slot_Target(index,version,path))return 0;
    slash=strrchr(path,'/');if(!slash)return 0;
    *slash=0;snprintf(folder,MAX_path_len,"%s",path);snprintf(name,100,"%s",slash+1);
    if(slot_platform!=SLOT_FAVOURITES && !(version && version<slot_version_count) &&
       pFilename_buffer[index].filesize!=SLOT_FOLDER_ENTRY){*size=pFilename_buffer[index].filesize;return 1;}
    *slash='/';
    if(f_open(&gfile,path,FA_READ)!=FR_OK)return 0;
    *size=f_size(&gfile);f_close(&gfile);return 1;
}
static void Cart_Launch(unsigned index,unsigned pending)
{
    char shelf_name[100];unsigned platform=Slot_GamePlatform(index);
    /* The loader reads a file record; favourites have none, so borrow the first. */
    unsigned record=slot_platform==SLOT_FAVOURITES?0:index;
    slot_loading_dark=Slot_LoadingDark();
    Launcher_BeginLaunchScreen();
    Slot_CancelArt();
    slot_config_dirty=1;
    if(!Slot_SaveConfig()) {
        Launcher_EndLaunchIndicator();
        Slot_Message("Settings could not be saved","B: return");wait_btn();
        Slot_DrawShelf(slot_index[slot_platform],0,256,0);Slot_Present();
        Launcher_BeginLaunchScreen();
    }
    gl_boot_mode_pref=slot_addon?2:1;
    {
        char folder[MAX_path_len],name[100];unsigned size,version=pending;
        slot_launch_version=0;
        if(!Cart_Target(index,version,folder,name,&size)) {
            Launcher_EndLaunchIndicator();
            Slot_Message("The game file is missing","B: return");wait_btn();
            slot_frame=(uint16_t*)pReadCache;Slot_Scan();return;
        }
        snprintf(shelf_name,sizeof(shelf_name),"%s",Slot_GameFilename(index));
        slot_launch_reset=gl_reset_on;
        if(platform) { /* a GB or GBC game: its menu is the emulator's own */
            char path[256];SlotGameOptions game;
            int n=snprintf(path,sizeof(path),"%s/%s",folder,name);
            unsigned on=slot_addon;
            if(n>0 && n<(int)sizeof(path) && Slot_GameLoad(path,&game) && game.features)on=game.features==1;
            if(!on)slot_launch_reset=0;
        }
        Slot_ArmReturn(shelf_name,platform,
                       Slot_ReturnOptions(slot_launch_reset,slot_return_key,slot_menu_keys));
        snprintf(currentpath,sizeof(currentpath),"%s",folder);f_chdir(currentpath);
        Launcher_StoreFileRecord(record,name,size);
    }
    if(platform==0){
        char path[256];SlotGameOptions game;
        int n=snprintf(path,sizeof(path),"%s/%s",currentpath,pFilename_buffer[record].filename);
        if(n<=0 || n>=sizeof(path) || (!Slot_GameLoad(path,&game) || !Slot_GamePrepareSave(&game))){
            Launcher_EndLaunchIndicator();Slot_Message("Game options unavailable","Check the SD card");wait_btn();
            Slot_ArmReturn("",3,0);
            slot_frame=(uint16_t*)pReadCache;Slot_Scan();return;
        }
        if(game.features)gl_boot_mode_pref=game.features==1?2:1;
    }
#ifdef __arm__
    Slot_SetAddonOptions(slot_theme,slot_return_key,slot_menu_keys);
#endif
    /* Stock DS Style copies the chosen filename into EWRAM before game loading
       overwrites PSRAM. Keep its save, patch, emulator and hardware boot paths. */
    launcher_carousel_animations=0; launcher_active_page=SD_list;
    {
        unsigned usual=gl_reset_on; /* the kernel's patcher reads the setting itself */
        gl_reset_on=slot_launch_reset;
        SD_list_MENU(record,0,0xBB);
        gl_reset_on=usual;
    }
    slot_favourite_list_valid=0; /* Loading can overwrite the PSRAM tables. */
    Slot_ArmReturn("",3,0);
    Launcher_EndLaunchIndicator();
    slot_frame=(uint16_t*)pReadCache;
    SetMode(MODE_3|BG2_ENABLE); Slot_Scan();
}
static void Slot_NorScreen(const char *first,const char *second,const char *third)
{
    Slot_Background();
    Slot_Centred(first,52,Slot_Ink()); Slot_Centred(second,74,Slot_Ink());
    Slot_Centred(third,96,Slot_Ink()); Slot_Present();
}
/* Select on the back of a GBA cart. Ends at a "switch off" screen, so nothing
   else can replace the loaded save before the switch is moved. */
static void Slot_SendToNor(unsigned version)
{
    char folder[MAX_path_len],name[100];
    unsigned size,armed=0,down,result;
    if(!Cart_Target(slot_index[slot_platform],version,folder,name,&size)) {
        Slot_Message("The game file is missing","B: return"); wait_btn(); return;
    }
    Slot_NorScreen("Put this game in NOR?","It replaces what is there","A: yes   B: cancel");
    while(1) {
        VBlankIntrWait(); UIAudio_Update(); scanKeys();
        if(!armed) { armed=!keysHeld(); continue; }
        down=keysDown();
        if(down&KEY_B) { UIAudio_PlayBack(); return; }
        if(down&KEY_A) break;
    }
    Slot_NorScreen("Writing to NOR","Do not switch off","");
    Slot_CancelArt();
    UIAudio_StopForSharedBufferUse();
    result=Slot_PrepareNor(folder,name);
    slot_frame=(uint16_t*)pReadCache;
    SetMode(MODE_3|BG2_ENABLE);
    if(!result) {
        Slot_NorScreen("Ready for Mode B","Switch off, then move","the switch to B");
        while(1) VBlankIntrWait();
    }
    if(result==1) Slot_NorScreen("A save is still waiting","Restart to write it back","B: return");
    else if(result==3) Slot_NorScreen("Save not loaded","Do not use Mode B yet","B: return");
    else Slot_NorScreen("Could not write to NOR","Do not use Mode B yet","B: return");
    wait_btn();
    slot_favourite_list_valid=0;
    Slot_Scan();
}
static const char *const slot_setting_labels[]={"Appearance","Skeuomorphic","Animation","Wrap carousel","UI sounds","In-game features","Save states","Sleep patch","Remember shelf","Start shelf","Show clock","Font","Show titles","Set date and time","Cartridge settings","In-game hotkeys","Help","About"};
static const unsigned char slot_setting_rows[]={SET_APPEARANCE,SET_SKEUO,SET_ANIMATION,SET_WRAP,SET_SOUNDS,SET_BOOT,SET_STATES,SET_SLEEP,SET_REMEMBER,SET_START,SET_CLOCK,SET_FONT,SET_TITLES,SET_DATE,SET_CARTRIDGE,SET_HOTKEYS,SET_HELP,SET_ABOUT};
static void Slot_ShowHelp(void)
{
    Slot_RunHelp(slot_setting_labels,sizeof(slot_setting_labels)/sizeof(*slot_setting_labels),
                 gl_reset_on?slot_return_key:0,slot_menu_keys);
}
static void Slot_HotkeysMenu(void)
{
    Slot_HotkeysPage();
}
static void Cart_SettingsOpen(unsigned row,unsigned down)
{
    if(row==SET_HOTKEYS)Slot_HotkeysMenu();
    else if(row==SET_DATE && down&KEY_A)Slot_ClockMenu();
    else if(row==SET_CARTRIDGE && down&KEY_A)Slot_CartridgeSettings();
}
#endif
