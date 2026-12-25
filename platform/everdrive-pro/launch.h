#ifndef SLOT_ED_LAUNCH_H
#define SLOT_ED_LAUNCH_H
/* Shared by the two EverDrives: the game is handed on by full path. */
static void Cart_Launch(unsigned index,unsigned version)
{
    slot_launch_version=0;
    slot_loading_dark=slot_theme!=2;
    Launcher_BeginLaunchScreen();
    Slot_CancelArt();
    if(!Slot_Target(index,version,slot_boot_path)){
        Slot_Message("The game file is missing","B: return");wait_btn();
        slot_frame=(uint16_t*)pReadCache;Slot_Scan();return;
    }
    if(!SlotEd_EmulatorReady(Slot_GamePlatform(index))){
        Slot_Message("GB/GBC emulator missing","Copy edgba from the update");wait_btn();return;
    }
    slot_config_dirty=1;
    if(!Slot_SaveConfig()) {
        Launcher_EndLaunchIndicator();
        Slot_Message("Settings could not be saved","B: return");wait_btn();
        Slot_DrawShelf(slot_index[slot_platform],0,256,0);Slot_Present();
        Launcher_BeginLaunchScreen();
    }
    {
        unsigned platform=Slot_GamePlatform(index),on=slot_addon;
        SlotGameOptions game;
        if(Slot_GameLoad(slot_boot_path,&game) && game.features)on=game.features==1;
        slot_launch_reset=gl_reset_on;slot_launch_on=on;
        /* The firmware sees to a GBA game's features; a GB one only has the reset to drop. */
        if(!on && (platform || CART_MENU_ALL_SYSTEMS))slot_launch_reset=0;
    }
    Slot_ArmReturn(Slot_GameFilename(index),Slot_GamePlatform(index),slot_launch_reset?SLOT_RETURN_HOLD_ENABLED:0);
#ifdef __arm__
    Slot_SetAddonOptions(slot_theme,0,0);
#endif
    /* Stock DS Style copies the chosen filename into EWRAM before game loading
       overwrites PSRAM. Keep its save, patch, emulator and hardware boot paths. */
    launcher_carousel_animations=0; launcher_active_page=SD_list;
    gl_boot_mode_pref=slot_addon?2:1;
    SD_list_MENU(index,0,0xBB);
    slot_favourite_list_valid=0; /* Loading can overwrite the PSRAM tables. */
    Slot_ArmReturn("",3,0);
    Launcher_EndLaunchIndicator();
    slot_frame=(uint16_t*)pReadCache;
    SetMode(MODE_3|BG2_ENABLE); Slot_Scan();
}
#endif
