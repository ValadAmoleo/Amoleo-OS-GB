/* The Start menu: one loop over the cartridge's rows. */
#ifndef SLOT_SETTINGS_MENU_H
#define SLOT_SETTINGS_MENU_H
static const char *Slot_SettingValue(unsigned row)
{
    switch(row) {
        case SET_APPEARANCE:return Slot_ThemeName();
        case SET_SKEUO:return slot_skeuo?"On":"Off";
        case SET_ANIMATION:return slot_animations?"On":"Off";
        case SET_WRAP:return slot_wrap?"On":"Off";
        case SET_SOUNDS:return launcher_sounds_enabled?"On":"Off";
        case SET_BOOT:return slot_addon?"Yes":"No";
        case SET_RESET:return gl_reset_on?"On":"Off";
        case SET_STATES:return gl_rts_on?"On":"Off";
        case SET_SLEEP:return gl_sleep_on?"On":"Off";
        case SET_REMEMBER:return slot_remember?"On":"Off";
        case SET_START:return Slot_StartName();
        case SET_CLOCK:return slot_clock_visible?"On":"Off";
        case SET_FONT:return slot_chunky_font?"Chunky":"Thin";
        case SET_TITLES:return slot_show_titles?"On":"Off";
        case SET_DATE:case SET_CARTRIDGE:case SET_HOTKEYS:return ">";
        case SET_EXIT:return CART_EXIT_VALUE;
        default:return "";
    }
}
static void Slot_SettingsMenu(void)
{
    const char *const *labels=slot_setting_labels;
    enum { total=sizeof(slot_setting_labels)/sizeof(*slot_setting_labels) };
    _Static_assert(total==sizeof(slot_setting_rows),"A label for each settings row");
    const char *values[total];unsigned i,selected=0,dirty=1,armed=!CART_MENU_ARMS,original_style=slot_skeuo;
    unsigned original_player=slot_gb_player; /* games show a symbol for it */
    Slot_ClearNav();
    while(1) {
        unsigned down,repeat,row;
        if(dirty) {
            for(i=0;i<total;i++)values[i]=Slot_SettingValue(slot_setting_rows[i]);
            Slot_Settings(labels,values,total,selected);Slot_HelpRow(labels[selected]);
            slot_redraw_top=0;slot_redraw_bottom=160;Slot_Present();dirty=0;
        }else if(Slot_HelpMoved(labels[selected])){
            Slot_HelpRow(labels[selected]);slot_redraw_top=SLOT_HELP_Y;slot_redraw_bottom=SLOT_HELP_Y+12;
            Slot_Present();slot_redraw_top=0;slot_redraw_bottom=160;
        }
        VBlankIntrWait();UIAudio_Update();scanKeys();
        if(!armed){armed=!keysHeld();continue;}
        down=keysDown();repeat=keysDownRepeat()|down;
        if(CART_SETTINGS_TICK_CLOCK && slot_vblanks%60==0 && Slot_RefreshClock())dirty=1;
        if(down&KEY_B) {
            if(!Slot_SaveConfig()){Slot_Message("Settings write failed","Check card space");wait_btn();}
#if CART_RELOADS_ART_ON_CLOSE
            Slot_ResetCache();Slot_FillCache();
#else
            if(original_style!=slot_skeuo || original_player!=slot_gb_player){Slot_BlankShelf();Slot_Present();Slot_ResetCache();Slot_WarmCache();}
#endif
            (void)original_style;(void)original_player;Slot_ClearNav();return;
        }
        if(repeat&KEY_UP){selected=(selected+total-1)%total;dirty=1;}
        if(repeat&KEY_DOWN){selected=(selected+1)%total;dirty=1;}
        if(down&(KEY_A|KEY_LEFT|KEY_RIGHT)) {
            row=slot_setting_rows[selected];
            if(row<=SET_TITLES)slot_config_dirty=1;
            dirty=1;
            switch(row) {
                case SET_APPEARANCE:
                    if(down&KEY_A){Slot_AppearanceMenu();Slot_ClearNav();armed=!CART_MENU_ARMS;}
                    else{Slot_CycleTheme(down&KEY_LEFT?-1:1);Slot_ApplyTimeTheme(slot_time);}
                    break;
                case SET_SKEUO:slot_skeuo^=1;break;
                case SET_ANIMATION:slot_animations^=1;break;
                case SET_WRAP:slot_wrap^=1;break;
                case SET_SOUNDS:launcher_sounds_enabled^=1;break;
                case SET_BOOT:slot_addon^=1;break;
                case SET_RESET:gl_reset_on^=1;break;
                case SET_STATES:gl_rts_on^=1;break;
                case SET_SLEEP:gl_sleep_on^=1;break;
                case SET_REMEMBER:slot_remember^=1;break;
                case SET_START:Slot_ToggleStart();break;
                case SET_CLOCK:slot_clock_visible^=1;break;
                case SET_FONT:slot_chunky_font^=1;break;
                case SET_TITLES:slot_show_titles^=1;break;
                case SET_HELP:
                    if(CART_PAGES_OPEN_ON_ANY || down&KEY_A)
                        Slot_RunHelp(slot_setting_labels,total,CART_HAS_INGAME_MENU && gl_reset_on?slot_return_key:0,
                                     CART_HAS_INGAME_MENU?slot_menu_keys:0);
                    break;
                case SET_ABOUT:if(CART_PAGES_OPEN_ON_ANY || down&KEY_A)Slot_ShowAbout();break;
                default:Cart_SettingsOpen(row,down);break;
            }
            if(row<=SET_TITLES)Slot_SaveConfig();
        }
    }
}
#endif
