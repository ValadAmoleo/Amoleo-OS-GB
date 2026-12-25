/* Settings > Appearance: the theme, then the console and colour for each kind
   of hardware the card might be in. */
#ifndef SLOT_APPEARANCE_H
#define SLOT_APPEARANCE_H
static void Slot_AppearanceMenu(void)
{
    static const char *const labels[]={"Theme","GBA model","GBA colour","DS model","DS colour","Game Boy Player","Player colour"};
    enum { total=7 };
    unsigned selected=0,dirty=1,armed=0;
    while(1){
        unsigned down,repeat;
        if(dirty){
            const char *values[total];
            unsigned ds=SLOT_FIRST_DS+slot_ds_model;
            values[0]=Slot_ThemeName();
            values[1]=slot_console_names[slot_gba_model];values[2]=slot_tint_names[slot_gba_model][Slot_Tint(slot_gba_model)];
            values[3]=slot_console_names[ds];values[4]=slot_tint_names[ds][Slot_Tint(ds)];
            values[5]=slot_gb_player?"On":"Off";values[6]=slot_tint_names[SLOT_CONSOLE_PLAYER][Slot_Tint(SLOT_CONSOLE_PLAYER)];
            Slot_SettingsPage("Appearance",labels,values,total,selected);Slot_HelpRow(labels[selected]);
            slot_redraw_top=0;slot_redraw_bottom=160;Slot_Present();dirty=0;
        }else if(Slot_HelpMoved(labels[selected])){
            Slot_HelpRow(labels[selected]);slot_redraw_top=SLOT_HELP_Y;slot_redraw_bottom=SLOT_HELP_Y+12;
            Slot_Present();slot_redraw_top=0;slot_redraw_bottom=160;
        }
        VBlankIntrWait();UIAudio_Update();scanKeys();
        if(!armed){armed=!keysHeld();continue;}
        down=keysDown();repeat=keysDownRepeat()|down;
        if(down&KEY_B)return;
        if(repeat&KEY_UP){selected=(selected+total-1)%total;dirty=1;}
        if(repeat&KEY_DOWN){selected=(selected+1)%total;dirty=1;}
        if(down&(KEY_A|KEY_LEFT|KEY_RIGHT)){
            int step=down&KEY_LEFT?-1:1;
            switch(selected){
                case 0:Slot_CycleTheme(step);Slot_ApplyTimeTheme(slot_time);break;
                case 1:slot_gba_model=(slot_gba_model+SLOT_GBA_MODELS+step)%SLOT_GBA_MODELS;break;
                case 2:Slot_CycleTint(slot_gba_model,step);break;
                case 3:slot_ds_model=(slot_ds_model+SLOT_DS_MODELS+step)%SLOT_DS_MODELS;break;
                case 4:Slot_CycleTint(SLOT_FIRST_DS+slot_ds_model,step);break;
                case 5:slot_gb_player^=1;break;
                case 6:Slot_CycleTint(SLOT_CONSOLE_PLAYER,step);break;
            }
            slot_config_dirty=1;Slot_SaveConfig();dirty=1;
        }
    }
}
#endif
