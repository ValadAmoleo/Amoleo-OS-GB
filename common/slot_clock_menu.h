#ifndef SLOT_CLOCK_MENU_H
#define SLOT_CLOCK_MENU_H

static void Slot_ClockMenu(void)
{
    static const char *const labels[]={"Year","Month","Day","Hour","Minute","Second"};
    static const unsigned char fields[]={SLOT_YEAR,SLOT_MONTH,SLOT_DAY,SLOT_HOUR,SLOT_MINUTE,SLOT_SECOND};
    unsigned char datetime[7];
    unsigned selected=0,dirty=1,armed=0,refresh=slot_vblanks;
    Slot_ReadDateTime(datetime);
    while(1){
        unsigned down,repeat;
        if(dirty){
            char text[6][5];
            const char *values[]={text[0],text[1],text[2],text[3],text[4],text[5]};
            unsigned i;
            snprintf(text[0],sizeof(text[0]),"%04u",2000+datetime[SLOT_YEAR]);
            for(i=1;i<6;i++)snprintf(text[i],sizeof(text[i]),"%02u",datetime[fields[i]]);
            Slot_SettingsPage("Set date and time",labels,values,6,selected);
            Slot_PresentHelp(labels[selected]);dirty=0;
        }else Slot_TickHelp(labels[selected]);
        VBlankIntrWait();UIAudio_Update();scanKeys();
        if(!armed){armed=!keysHeld();continue;}
        down=keysDown();repeat=keysDownRepeat()|down;
        if(down&KEY_B)return;
        if(repeat&KEY_UP){selected=(selected+5)%6;dirty=1;}
        if(repeat&KEY_DOWN){selected=(selected+1)%6;dirty=1;}
        if(down&(KEY_A|KEY_LEFT|KEY_RIGHT)){
            /* Take the current RTC value so editing a field keeps the live time. */
            Slot_ReadDateTime(datetime);
            Slot_AdjustDateTime(datetime,fields[selected],down&KEY_LEFT?-1:1);
            datetime[SLOT_WEEKDAY]=Slot_DateWeekday(datetime);
            rtc_enable();rtc_set(datetime);rtc_disenable();
            delay(0x200);
            Slot_RefreshClock();
            refresh=slot_vblanks;dirty=1;
        }else if(slot_vblanks-refresh>=60){
            Slot_ReadDateTime(datetime);Slot_RefreshClock();
            refresh=slot_vblanks;dirty=1;
        }
    }
}

#endif
