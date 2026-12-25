/* L/R jump by first letter, or change system if held, both when let go. Select
   tapped opens the game's options; held, a menu for favourites, and Select held
   with L/R still changes system. A Select already held on arrival (the in-game
   return shortcut) does nothing. B goes back when it is let go; held, it opens
   the shelf's letters. The frontend provides Slot_ChangeShelf,
   Slot_ShowFavourites and Slot_FavouriteKey. */
static void Slot_SelectTap(void);          /* slot_game_menu.h */
static unsigned Slot_HoldMenu(void);
static void Slot_LetterMenu(void);         /* slot_letters.h */
static void Slot_LeaveFavourites(void);
static unsigned Slot_Initial(unsigned index)
{
    unsigned char c=(unsigned char)Slot_GameFilename(index)[0]; /* anything but a letter is one group */
    if(c>='a' && c<='z') c-=32;
    return c>='A' && c<='Z'?c:'#';
}
static unsigned Slot_LetterStart(unsigned index)
{
    unsigned letter=Slot_Initial(index);
    while(index && Slot_Initial(index-1)==letter) index--;
    return index;
}
static void Slot_JumpLetter(int direction)
{
    unsigned index=slot_index[slot_platform],next=index;
    if(slot_count<2) return;
    if(direction>0) {
        while(++next<slot_count && Slot_Initial(next)==Slot_Initial(index)) {}
        if(next>=slot_count) next=0;
    } else {
        next=Slot_LetterStart(index);
        if(next==index) next=Slot_LetterStart(index?index-1:slot_count-1);
    }
    if(next==index) return;
    slot_index[slot_platform]=next; slot_config_dirty=1; Slot_ReadTitle();
    UIAudio_PlaySfx(UI_SFX_MOVE); Slot_ResetCache(); Slot_FillCache();
}
#define SLOT_SELECT_HOLD 60 /* one second */
#define SLOT_SHOULDER_HOLD 60 /* one second */
static unsigned slot_select_up,slot_select_alone,slot_select_since,slot_select_long;
#define SLOT_BACK_HOLD 60 /* one second */
static unsigned slot_back_up,slot_back_alone,slot_back_since;
static unsigned slot_hold_key,slot_hold_since,slot_hold_long;
/* 0: nothing to do. 1: redraw the shelf. 3: redraw, and the system changed. */
static unsigned Slot_ShoulderKeys(unsigned down,unsigned held)
{
    unsigned select=held&KEY_SELECT;
    unsigned other=down&(KEY_A|KEY_B|KEY_START|KEY_UP|KEY_DOWN);
    if(slot_select_up && down&KEY_SELECT){slot_select_alone=1;slot_select_since=slot_vblanks;slot_select_long=0;}
    slot_select_up=!select;
    if(slot_back_up && down&KEY_B){slot_back_alone=1;slot_back_since=slot_vblanks;}
    slot_back_up=!(held&KEY_B);
    if(slot_back_alone) {
        if(held&~KEY_B) slot_back_alone=0; /* another button is held as well */
        else if(!held) {
            slot_back_alone=0;
            if(slot_platform==SLOT_FAVOURITES){slot_toast=0;Slot_LeaveFavourites();return 3;}
        } else if(slot_count && slot_vblanks-slot_back_since>=SLOT_BACK_HOLD) {
            slot_back_alone=0;slot_toast=0;Slot_LetterMenu();return 1;
        }
    }
    if(other) slot_select_alone=slot_hold_key=0; /* neither was on its own */
    if(down&(KEY_L|KEY_R)) {
        unsigned shown=slot_toast!=0;
        slot_toast=0; slot_select_alone=0;
        if(select) {
            slot_hold_key=0; Slot_CancelArt(); Slot_ClearNav();
            return Slot_ChangeShelf(down&KEY_L?-1:1)?3:1;
        }
        /* A letter or a system: which one is known when it is let go. */
        slot_hold_key=down&KEY_L?KEY_L:KEY_R; slot_hold_since=slot_vblanks; slot_hold_long=0;
        return shown;
    }
    if(slot_hold_key) {
        unsigned long_enough=slot_vblanks-slot_hold_since>=SLOT_SHOULDER_HOLD;
        int direction=slot_hold_key==KEY_L?-1:1;
        if(down&KEY_SELECT){slot_hold_key=slot_select_alone=0;return 0;}
        if(held&slot_hold_key) {
            if(!long_enough) return 0;
            if(slot_hold_long){slot_toast_start=slot_vblanks;return 0;} /* keep it up */
            slot_hold_long=1;
            Slot_Toast(direction<0?"Release for previous system":"Release for next system");
            return 1;
        }
        slot_hold_key=0; slot_toast=0; Slot_CancelArt(); Slot_ClearNav();
        if(long_enough) return Slot_ChangeShelf(direction)?3:1;
        Slot_JumpLetter(direction); return 1;
    }
    if(!slot_select_alone) return 0;
    if(select) {
        if(slot_vblanks-slot_select_since<SLOT_SELECT_HOLD) return 0;
        slot_select_alone=0; slot_toast=0;
        return Slot_HoldMenu();
    }
    slot_select_alone=0;
    if(!slot_count) return 0;
    slot_toast=0; Slot_SelectTap(); return 1;
}
/* B on the Favourites shelf: back to the system it was opened from, by
   stepping on from the shelf before it. */
static void Slot_LeaveFavourites(void)
{
    Slot_CancelArt(); Slot_ClearNav();
    slot_platform=(slot_last_platform+SLOT_SHELF_COUNT-1)%SLOT_SHELF_COUNT;
    Slot_ChangeShelf(1);
}
