/* What each setting does, written once: the bottom row of the settings menu
   scrolls it and the Help screen lists it. Keyed by the setting's label. */
static const char *Slot_SettingText(const char *label)
{
    static const char *const text[][2]={
        {"Appearance","The theme and the console at the foot of the shelf. A opens it."},
        {"Theme","Dark, Light, Time of day (by the clock), Wood or your own theme."},
        {"GBA model","Which console you are using. The card can't tell these apart."},
        {"GBA colour","The colour of that console."},
        {"DS model","The console shown when the card finds it is in a DS."},
        {"DS colour","The colour of that DS."},
        {"Game Boy Player","Turn on when the card is in a Game Boy Player. Also shows its symbol on games."},
        {"Player colour","The colour of the Game Boy Player."},
        {"Skeuomorphic","On: realistic cartridge art. Off: flat art."},
        {"Animation","The cartridge sliding in and out as games start and end."},
        {"Wrap carousel","Carry on from the last game round to the first."},
        {"UI sounds","Sounds for moving, choosing and starting games."},
        {"In-game features","Reset and menu in games. Each game can choose its own in its options."},
        {"In-game reset","Hold the return button in a game to reset to the shelf."},
        {"Save states","Lets the in-game menu save and load states."},
        {"Sleep patch","Patches GBA games so they can be put to sleep."},
        {"Remember shelf","Come back to the system and game you were last on."},
        {"Start shelf","The shelf shown at power on. Press A to pin or unpin the one you are on."},
        {"Show clock","Shows the time in the corner of the shelf."},
        {"Font","Thin or Chunky lettering."},
        {"Show titles","Shows the game's name under its cartridge."},
        {"Set date and time","Sets the cartridge's clock."},
        {"Cartridge settings","LED and kernel options from the original firmware."},
        {"In-game hotkeys","The buttons that return to the shelf or open the in-game menu."},
        {"EverDrive menu","Opens the EverDrive's own file browser."},
        {"Exit to EverDrive menu","Leaves Amoleo OS for the EverDrive's own menu until you power off."},
        {"Help","The controls, and what each setting does."},
        {"About","Version and credits."},
        {"Year","A or Right adds one, Left takes one away."},
        {"Month","A or Right adds one, Left takes one away."},
        {"Day","A or Right adds one, Left takes one away."},
        {"Hour","A or Right adds one, Left takes one away."},
        {"Minute","A or Right adds one, Left takes one away."},
        {"Second","A or Right adds one, Left takes one away."},
        {"In-game RTC","Lets games use the cartridge's clock while they play."},
        {"Back up saves","Keeps a copy of a game's save each time you start it."},
        {"GBA boot intro","Shows the GBA's start-up logo before a game."},
        {"Patch engine","How games are patched for the in-game features. Fast is usual."},
        {"Mode B","What the cartridge provides in Mode B: Rumble, RAM or Link."},
        {"LED settings","The cartridge's light: on or off, and its colours."},
        {"LED","Turns the cartridge's light on or off."},
        {"Breathing","The colour of the light's slow pulse."},
        {"SD activity","The colour shown while the SD card is in use."},
        {"- Button","Hold this button in a game to return to the shelf."},
        {"- Button 1","Press with button 2 to open the in-game menu."},
        {"- Button 2","Press with button 1 to open the in-game menu."}};
    unsigned i;
    for(i=0;i<sizeof(text)/sizeof(*text);i++)if(!strcmp(label,text[i][0]))return text[i][1];
    return 0;
}
/* Bottom row of the settings panel. */
#define SLOT_HELP_Y 129
#define SLOT_HELP_LEFT 26
#define SLOT_HELP_WIDTH 188
static const char *slot_help_label;
static unsigned slot_help_start,slot_help_offset;
static uint16_t slot_help_edges[12][240-SLOT_HELP_WIDTH] EWRAM_BSS;
static unsigned Slot_HelpScroll(const char *text)
{
    int over=(int)strlen(text)*6-SLOT_HELP_WIDTH;unsigned time,travel;
    if(over<=0)return 0;
    travel=2*(unsigned)over;time=(slot_vblanks-slot_help_start)%(travel+120);
    if(time<60)return 0;
    return time-60<travel?(time-60)/2:(unsigned)over;
}
static void Slot_HelpRow(const char *label)
{
    const char *text=Slot_SettingText(label);
    unsigned font=slot_chunky_font,y,right=SLOT_HELP_LEFT+SLOT_HELP_WIDTH;int x;
    if(label!=slot_help_label){slot_help_label=label;slot_help_start=slot_vblanks;}
    if(!text)return;
    slot_help_offset=Slot_HelpScroll(text);
    /* Keep what is beside the row, so the scrolling text can be trimmed to it. */
    for(y=0;y<12;y++){
        uint16_t *row=slot_frame+(SLOT_HELP_Y+y)*240;
        memcpy(slot_help_edges[y],row,SLOT_HELP_LEFT*2);
        memcpy(slot_help_edges[y]+SLOT_HELP_LEFT,row+right,(240-right)*2);
    }
    Slot_Rect(SLOT_HELP_LEFT,SLOT_HELP_Y,SLOT_HELP_WIDTH,12,Slot_PanelGround());
    slot_chunky_font=0;slot_scrolling_text=1;
    x=(int)strlen(text)*6;
    x=x<=SLOT_HELP_WIDTH?120-x/2:SLOT_HELP_LEFT-(int)slot_help_offset;
    Slot_Text(text,x,SLOT_HELP_Y,Slot_PanelInk());
    slot_chunky_font=font;slot_scrolling_text=0;
    for(y=0;y<12;y++){
        uint16_t *row=slot_frame+(SLOT_HELP_Y+y)*240;
        memcpy(row,slot_help_edges[y],SLOT_HELP_LEFT*2);
        memcpy(row+right,slot_help_edges[y]+SLOT_HELP_LEFT,(240-right)*2);
    }
}
/* Call every frame: redraws only the help row, when it has moved. */
static unsigned Slot_HelpMoved(const char *label)
{
    const char *text=Slot_SettingText(label);
    return text && Slot_HelpScroll(text)!=slot_help_offset;
}
static void Slot_PresentHelp(const char *label)
{
    Slot_HelpRow(label);slot_redraw_top=0;slot_redraw_bottom=160;Slot_Present();
}
static void Slot_TickHelp(const char *label)
{
    if(!Slot_HelpMoved(label))return;
    Slot_HelpRow(label);slot_redraw_top=SLOT_HELP_Y;slot_redraw_bottom=SLOT_HELP_Y+12;
    Slot_Present();slot_redraw_top=0;slot_redraw_bottom=160;
}

typedef struct {const char *head,*text;unsigned symbol;} SlotHelpItem; /* symbol: a feature + 1 */
/* Lay out one section as headings with their text. Draws the section's page
   `page` (none if out of range), numbered `number` of `pages` in the whole of
   Help, and returns how many pages the section has. */
static unsigned Slot_HelpSection(const char *section,const SlotHelpItem *items,unsigned count,
                                 unsigned page,unsigned number,unsigned pages)
{
    unsigned i,used=0,line=0,font=slot_chunky_font,draw=pages!=0,row;
    slot_chunky_font=0;
    if(draw){Slot_Background();Slot_Rect(2,8,236,134,Slot_PanelGround());}
    for(i=0;i<count;i++){
        const char *p=items[i].text;unsigned n=0;char lines[4][37];
        while(*p && n<4){
            unsigned length=strlen(p),cut=length;
            if(length>36){cut=36;while(cut && p[cut]!=' ')cut--;if(!cut)cut=36;}
            snprintf(lines[n++],sizeof(lines[0]),"%.*s",(int)cut,p);
            p+=cut;while(*p==' ')p++;
        }
        if(line && line+1+n>9){used++;line=0;}
        if(draw && used==page){
            int y=25+(int)line*11;
            Slot_Rect(4,y,232,12,Slot_SelectionGround());
            Slot_Text(items[i].head,7,y,Slot_SelectionInk());
            if(items[i].symbol>SLOT_FEATURES)Slot_SourceIcon(slot_frame+y*240+218,240,items[i].symbol-SLOT_FEATURES);
            else if(items[i].symbol)Slot_Symbol(slot_frame+(y+1)*240+220,240,items[i].symbol-1);
            for(row=0;row<n;row++)Slot_Text(lines[row],12,y+11*((int)row+1),Slot_PanelInk());
        }
        line+=1+n;
    }
    used+=line!=0;
    if(draw){
        char heading[36];snprintf(heading,sizeof(heading),"Help - %s %u/%u",section,number,pages);
        Slot_Centred(heading,11,Slot_PanelInk());
        Slot_Centred("Left/Right: pages   B: back",128,Slot_PanelInk());
        Slot_Clock();
    }
    slot_chunky_font=font;
    return used;
}
/* The sections about buttons and cartridge symbols. hold is 0 when holding to return is off. */
static unsigned Slot_HelpControls(unsigned page,unsigned number,unsigned pages,unsigned hold,unsigned chord)
{
    static const SlotHelpItem menu[]={
        {"Left / Right","Choose a game. Hold to scroll."},
        {"L / R","Tap: jump a letter. Hold 1 second: change system."},
        {"Up / Down","Change shelf, then system."},
        {"Select + L / R","Change system."},
        {"Select","Tap: game options. Hold: add a favourite, or go to Favourites."},
        {"A","Play the game. With other versions: Left/Right picks, A/Down plays, Up/B returns."},
        {"B","Tap: back. In Favourites, to the system you came from. Hold 1 second: choose a letter to jump to."},
        {"Start","Open Settings."},
        {"In menus","Up/Down chooses. A or Left/Right changes. B goes back."}};
    const SlotHelpItem symbols[]={
        {"Link cable","Can be played with others over a link cable.",SLOT_LINK+1},
        {"Clock","The game keeps real time.",SLOT_CLOCK+1},
        {"Rumble",SLOT_LACKING&(1u<<SLOT_RUMBLE)?"Can rumble. Amber cross: plays, but this cartridge can't shake.":"The game can rumble.",SLOT_RUMBLE+1},
        {"Motion",SLOT_MISSING&(1u<<SLOT_MOTION)?"Needs tilting or turning. Crossed out: this cartridge can't.":"Played by tilting or turning.",SLOT_MOTION+1},
        {"Solar",SLOT_MISSING&(1u<<SLOT_SOLAR)?"Needs sunlight. Crossed out: this cartridge can't sense it.":"The cartridge senses sunlight.",SLOT_SOLAR+1},
        {"Game Boy Color","A Game Boy game with extra colour.",SLOT_COLOUR+1},
        {"Advance","Has extra features on a Game Boy Advance.",SLOT_ADVANCE+1},
        {"Game Boy Player","Has extra features on a Game Boy Player. Shown when that is on in Appearance.",SLOT_PLAYER+1},
        {"3DS eShop","Copy from the Nintendo 3DS eShop.",SLOT_FEATURES+SLOT_FROM_3DS},
        {"Wii U eShop","Copy from the Wii U eShop.",SLOT_FEATURES+SLOT_FROM_WIIU},
        {"Switch","Copy from Nintendo Switch Online.",SLOT_FEATURES+SLOT_FROM_SWITCH},
        {"Steam","Copy from a Steam release.",SLOT_FEATURES+SLOT_FROM_STEAM},
        {"Evercade","Copy from an Evercade cartridge.",SLOT_FEATURES+SLOT_FROM_EVERCADE},
        {"itch.io","Bought from itch.io.",SLOT_FEATURES+SLOT_FROM_ITCH},
        {"Collection","Copy from a compilation release.",SLOT_FEATURES+SLOT_FROM_COLLECTION}};
    char hold_head[24],menu_head[24];unsigned first=chord&-chord,menu_pages,game_pages;
    SlotHelpItem game[3]={{0,0,0}};
    if(hold)snprintf(hold_head,sizeof(hold_head),"Hold %s 3 seconds",Slot_KeyName(hold));
    else snprintf(hold_head,sizeof(hold_head),"In-game reset");
    snprintf(menu_head,sizeof(menu_head),"%s + %s",Slot_KeyName(chord^first),Slot_KeyName(first));
    game[0].head=hold_head;game[0].text=hold?"In a game: return to the shelf.":"Off.";
    game[1].head=menu_head;game[1].text="In a game: open the in-game menu.";
    game[2].head="Where these work";game[2].text=CART_HOTKEYS_WHERE;
    menu_pages=Slot_HelpSection("Menu",menu,sizeof(menu)/sizeof(*menu),0,0,0);
    if(pages && page<menu_pages)Slot_HelpSection("Menu",menu,sizeof(menu)/sizeof(*menu),page,number,pages);
#if !CART_HAS_INGAME_MENU
    game_pages=0; /* nothing of ours runs inside a game */
    (void)game;
#else
    game_pages=Slot_HelpSection("In-game",game,3,0,0,0);
    if(pages && page>=menu_pages && page<menu_pages+game_pages)
        Slot_HelpSection("In-game",game,3,page-menu_pages,number,pages);
#endif
    return menu_pages+game_pages+Slot_HelpSection("Symbols",symbols,sizeof(symbols)/sizeof(*symbols),
        page>=menu_pages+game_pages?page-menu_pages-game_pages:0,number,page>=menu_pages+game_pages?pages:0);
}
static void Slot_Help(unsigned page,unsigned hold,unsigned chord)
{
    unsigned pages=Slot_HelpControls(0,0,0,hold,chord);
    Slot_HelpControls(page%pages,page%pages+1,pages,hold,chord);
}
/* Every setting, each menu's own settings following it. */
static unsigned Slot_HelpSettingItems(const char *const *labels,unsigned total,SlotHelpItem *items,unsigned capacity)
{
    static const char *const cartridge[]={"In-game RTC","Back up saves","GBA boot intro","Patch engine",
        "Mode B","LED settings","LED","Breathing","SD activity",0};
    static const char *const hotkeys[]={
#if CART_HAS_HOLD_TOGGLE
        "In-game reset",
#endif
        "- Button","- Button 1","- Button 2",0};
    unsigned i,count=0;
    for(i=0;i<total;i++){
        const char *text=Slot_SettingText(labels[i]),*const *child=0;
        if(!text || !strcmp(labels[i],"Help") || !strcmp(labels[i],"About"))continue;
        if(count<capacity){items[count].head=labels[i];items[count].symbol=0;items[count++].text=text;}
        if(!strcmp(labels[i],"Cartridge settings"))child=cartridge;
        if(!strcmp(labels[i],"In-game hotkeys"))child=hotkeys;
        for(;child && *child && count<capacity;child++){
            items[count].head=*child;items[count].symbol=0;items[count++].text=Slot_SettingText(*child);
        }
    }
    return count;
}
/* The whole of Help: how many pages there are, drawing `page` if draw is set. */
static unsigned Slot_HelpScreen(const char *const *labels,unsigned total,unsigned page,unsigned draw,
                                unsigned hold,unsigned chord)
{
    SlotHelpItem items[48];
    unsigned count=Slot_HelpSettingItems(labels,total,items,48);
    unsigned controls=Slot_HelpControls(0,0,0,hold,chord);
    unsigned pages=controls+Slot_HelpSection("Settings",items,count,0,0,0);
    if(draw){
        if(page<controls)Slot_HelpControls(page,page+1,pages,hold,chord);
        else Slot_HelpSection("Settings",items,count,page-controls,page+1,pages);
    }
    return pages;
}
static void Slot_RunHelp(const char *const *labels,unsigned total,unsigned hold,unsigned chord)
{
    unsigned armed=0,page=0,dirty=1,pages=Slot_HelpScreen(labels,total,0,0,hold,chord);
    while(1){
        unsigned down;
        if(dirty){Slot_HelpScreen(labels,total,page,1,hold,chord);Slot_Present();dirty=0;}
        VBlankIntrWait();UIAudio_Update();scanKeys();down=keysDown();
        if(Slot_DialogCanClose(&armed,keysHeld(),down))return;
        if(armed && (down&(KEY_LEFT|KEY_RIGHT))){page=(page+(down&KEY_LEFT?pages-1:1))%pages;dirty=1;}
    }
}
