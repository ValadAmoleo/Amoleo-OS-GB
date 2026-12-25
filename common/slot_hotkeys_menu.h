/* Settings > In-game hotkeys, the same on every cartridge that has them. */
#ifndef SLOT_HOTKEYS_MENU_H
#define SLOT_HOTKEYS_MENU_H
static void Slot_HotkeysPage(void)
{
    static const char *const labels[]={"In-game reset","- Button","In-game menu","- Button 1","- Button 2"};
    unsigned selected=0,dirty=1,armed=0;
    while(1) {
        unsigned first=slot_menu_keys&-slot_menu_keys,second=slot_menu_keys^first,down,repeat;
        if(dirty) {
            const char *values[]={gl_reset_on?"On":"Off",Slot_KeyName(slot_return_key),
                "",Slot_KeyName(first),Slot_KeyName(second)};
            Slot_SettingsPage("In-game hotkeys",labels,values,5,selected);
            Slot_Centred("Left/Right: edit B: back",117,Slot_PanelInk());
            Slot_PresentHelp(labels[selected]);dirty=0;
        }else Slot_TickHelp(labels[selected]);
        VBlankIntrWait();UIAudio_Update();scanKeys();
        if(!armed){armed=!keysHeld();continue;}
        down=keysDown();repeat=keysDownRepeat()|down;
        if(down&KEY_B)return;
        if(repeat&KEY_UP){selected=selected==3?1:(selected+4)%5;dirty=1;}
        if(repeat&KEY_DOWN){selected=selected==1?3:(selected+1)%5;dirty=1;} /* past the heading */
        if(!(repeat&(KEY_LEFT|KEY_RIGHT)) && !(down&KEY_A))continue;
        if(!selected)gl_reset_on^=1;
        else{
            unsigned key=selected==1?slot_return_key:selected==3?first:second;
            unsigned other=selected==1?0:selected==3?second:first;
            do{
                if(repeat&KEY_LEFT)key=key==1?512:key>>1;
                else key=key==512?1:key<<1;
            }while(other && !Slot_MenuKeysValid(key|other));
            if(selected==1)slot_return_key=key;
            else slot_menu_keys=key|other;
        }
        slot_config_dirty=1;Slot_SaveConfig();dirty=1;
    }
}
#endif
