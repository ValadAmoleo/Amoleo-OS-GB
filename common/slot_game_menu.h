/* Included after each frontend's shelf renderer and path adapter.
   The adapter provides Slot_OptionsPath (for slot_menu_version) and
   Slot_MenuPlatform. Select opens, for one copy of the game: for GBA games the
   features and save type, on the Omega DE "Put in NOR" and the box art, and
   for every game whether it is a favourite. From the shelf that copy is the
   original; from the split, the chosen one. Holding Select on the shelf opens
   the favourites menu. */
enum { SLOT_ROW_FEATURES, SLOT_ROW_SAVE, SLOT_ROW_NOR, SLOT_ROW_BOX, SLOT_ROW_FAVOURITE, SLOT_ROW_MANUAL, SLOT_ROW_INFO };
static const char *Slot_FavouriteLabel(void)
{return Slot_IsFavourite(slot_index[slot_platform])?"Remove favourite":"Add to favourites";}
/* 0 if there was nothing to show; 2 if the game has left the shelf. */
static unsigned Slot_VersionMenu(unsigned version)
{
    static const char *const choices[]={"Default","Yes","No"};
#if CART_SAVE_IN_OPTIONS
    static const char *const saves[]={"Auto","EEPROM","SRAM","Flash 64K","Flash 128K","None"};
#else
    static const char *const saves[]={"Auto","SRAM","EEPROM 8K","EEPROM 512","Flash 64K","Flash 128K"};
#endif
    SlotGameOptions game,next;char path[256];unsigned selected=0,dirty=1,armed=0,save_type=0;
    unsigned char rows[7];unsigned count=0,gba,features,versions;
    if(!slot_count)return 0;
    gba=Slot_MenuPlatform()==0;
#if !CART_HAS_GAME_FEATURES
    gba=0; /* no per-game features to choose */
#endif
    slot_menu_version=version;
    Slot_CancelArt();
    Slot_ListVersions(slot_index[slot_platform]);
    versions=slot_version_count>1;
    features=gba || CART_HAS_INGAME_MENU; /* in GB and GBC games too */
    if(features)rows[count++]=SLOT_ROW_FEATURES;
    if(gba)rows[count++]=SLOT_ROW_SAVE;
    if(gba){
#if CART_HAS_NOR
        rows[count++]=SLOT_ROW_NOR;
#endif
    }
    if(Slot_HasBox())rows[count++]=SLOT_ROW_BOX; /* no scans, no row */
    if(Slot_HasManual())rows[count++]=SLOT_ROW_MANUAL;
    if(Slot_HasInfo())rows[count++]=SLOT_ROW_INFO;
    rows[count++]=SLOT_ROW_FAVOURITE;
    memset(&game,0,sizeof(game));
    if(features){
        if(!Slot_OptionsPath(path) || !Slot_GameLoad(path,&game)){
            Slot_Message("Game options unavailable","Check the SD card");wait_btn();return 1;
        }
        if(gba)save_type=Slot_GameSaveType(&game);
    }
    while(1){
        unsigned down,row=rows[selected],i;
        if(dirty){
            const char *labels[7],*values[7];
            for(i=0;i<count;i++){
                if(rows[i]==SLOT_ROW_FEATURES){labels[i]="In-game features";values[i]=choices[game.features];}
                else if(rows[i]==SLOT_ROW_SAVE){labels[i]="Save type";values[i]=saves[save_type];}
                else if(rows[i]==SLOT_ROW_FAVOURITE){labels[i]=Slot_FavouriteLabel();values[i]="A";}
                else if(rows[i]==SLOT_ROW_BOX){labels[i]="View box art";values[i]="A";}
                else if(rows[i]==SLOT_ROW_MANUAL){labels[i]="Read manual";values[i]="A";}
                else if(rows[i]==SLOT_ROW_INFO){labels[i]="About this game";values[i]="A";}
                else {labels[i]="Put in NOR (Mode B)";values[i]="A";}
            }
            Slot_DrawShelf(slot_index[slot_platform],0,0,0);
            {
                char label[SLOT_SHELF_NAME];
                if(versions)Slot_VersionLabel(slot_version_names[slot_menu_version],label,sizeof(label));
                Slot_GameOptionsPanel(selected,labels,values,count,versions?label:0);
            }
            slot_redraw_top=0;slot_redraw_bottom=160;
            Slot_Present();dirty=0;
        }
        VBlankIntrWait();UIAudio_Update();scanKeys();down=keysDown();
        if(!armed){if(!keysHeld())armed=1;continue;}
        if(down&KEY_B){UIAudio_PlayBack();return 1;}
        if(down&(KEY_UP|KEY_DOWN)){
            selected=(selected+(down&KEY_UP?count-1:1))%count;dirty=1;UIAudio_PlaySfx(UI_SFX_MOVE);
        }else if(down&(KEY_A|KEY_LEFT|KEY_RIGHT)){
            if(row==SLOT_ROW_FAVOURITE){
                if(down&KEY_A){
                    if(Slot_FavouriteKey())return 2;
                    dirty=1;
                }
            }else if(row==SLOT_ROW_BOX || row==SLOT_ROW_MANUAL){
                if(down&KEY_A){
                    if(row==SLOT_ROW_BOX) Slot_ViewBox(); else Slot_ReadManual();
                    /* draw the menu before leaving the viewer's screen mode */
                    Slot_DrawShelf(slot_index[slot_platform],0,0,0);
                    slot_redraw_top=0;slot_redraw_bottom=160;
                    Slot_Present();Box_Leave();armed=0;dirty=1;
                }
            }else if(row==SLOT_ROW_INFO){
                if(down&KEY_A){Slot_ReadInfo();armed=0;dirty=1;}
            }else if(row==SLOT_ROW_NOR){
#if CART_HAS_NOR
                if(down&KEY_A){
                    if(!Slot_GamePrepareSave(&game)){
                        Slot_Message("Game options unavailable","Check the SD card");wait_btn();return 1;
                    }
                    Slot_SendToNor(slot_menu_version);return 1;
                }
#endif
            }else{
                unsigned save=row==SLOT_ROW_SAVE,value=save?save_type:game.features,limit=save?6:3;
                value=(value+(down&KEY_LEFT?limit-1:1))%limit;next=game;
                if(!save)next.features=value;
#if CART_SAVE_IN_OPTIONS
                else {next.save_choice=value;next.save_stamp=SLOT_GAME_PENDING;}
                if(!Slot_GameSave(&next)){
#else
                if(save?!Slot_GameSetSaveType(&game,value):!Slot_GameSave(&next)){
#endif
                    Slot_Message("Options could not be saved","Check card space");wait_btn();
                }else{game=next;if(save)save_type=value;UIAudio_PlaySfx(UI_SFX_MOVE);}
                dirty=1;
            }
        }
    }
}
static void Slot_CartBack(void){Slot_VersionMenu(0);}
static void Slot_SelectTap(void)
{
    Slot_CancelArt();Slot_ClearNav();Slot_CartBack();Slot_SaveConfig();
}
/* 1: redraw the shelf. 3: redraw, and the system changed. */
static unsigned Slot_HoldMenu(void)
{
    unsigned selected=0,dirty=1,armed=0,count=0,i;
    const char *labels[2],*values[2]={"A","A"};unsigned char go[2];
    Slot_CancelArt();Slot_ClearNav();
    if(slot_count){go[count]=0;labels[count++]=Slot_FavouriteLabel();}
    if(slot_platform!=SLOT_FAVOURITES){go[count]=1;labels[count++]="Go to Favourites";}
    if(!count)return 1;
    UIAudio_PlaySfx(UI_SFX_MOVE);
    while(1){
        unsigned down,held;
        if(dirty){
            if(slot_count)Slot_DrawShelf(slot_index[slot_platform],0,0,0);
            slot_panel_title="Favourites";
            Slot_GameOptionsPanel(selected,labels,values,count,0);
            slot_panel_title="Game options";
            slot_redraw_top=0;slot_redraw_bottom=160;
            Slot_Present();dirty=0;
        }
        VBlankIntrWait();UIAudio_Update();scanKeys();down=keysDown();held=keysHeld();
        /* Select still held from opening this: L/R changes system as usual. */
        if(!armed && held&KEY_SELECT && down&(KEY_L|KEY_R))
            return Slot_ChangeShelf(down&KEY_L?-1:1)?3:1;
        if(!armed){if(!held)armed=1;continue;}
        if(down&KEY_B){UIAudio_PlayBack();return 1;}
        if(down&(KEY_UP|KEY_DOWN)){
            selected=(selected+(down&KEY_UP?count-1:1))%count;dirty=1;UIAudio_PlaySfx(UI_SFX_MOVE);
        }else if(down&KEY_A){
            i=go[selected];
            if(!i){Slot_FavouriteKey();return 1;}
            if(Slot_ShowFavourites())return 3;
            Slot_Toast("No favourites yet");return 1;
        }
    }
}
