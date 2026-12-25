static void game_options_tests(void)
{
    SlotGameOptions game,loaded;char file[96],backup[100],path[320];unsigned i,before=mock_boots;
    unsigned char bytes[16]={0};char sentinel[16];
    Slot_GameDefaults(&game,"/Games/GBA/Options test.gba");CHECK(Slot_GameValid(&game));
    CHECK(!strcmp(game.path,"/games/gba/options test.gba"));
    CHECK(Slot_GameLoad(game.path,&loaded) && !loaded.features);
    game.features=2;CHECK(Slot_GameSave(&game));
    CHECK(Slot_GameLoad("Games/GBA/OPTIONS TEST.GBA",&loaded) && loaded.features==2);
    Slot_GameFile(&game,file,sizeof(file));snprintf(backup,sizeof(backup),"%s.bak",file);
    loaded.features=1;io_short_write=1;CHECK(!Slot_GameSave(&loaded));io_short_write=0;
    CHECK(Slot_GameLoad(game.path,&loaded) && loaded.features==2);
    CHECK(f_rename(file,backup)==FR_OK);CHECK(Slot_GameLoad(game.path,&loaded) && loaded.features==2);
    loaded.features=1;CHECK(Slot_GameSave(&loaded));CHECK(Slot_GameLoad(game.path,&loaded) && loaded.features==1);
    game=loaded;loaded.features=3;Slot_GameSeal(&loaded);CHECK(!Slot_GameValid(&loaded));CHECK(!Slot_GameSave(&loaded));
    loaded=game;strcpy(loaded.path,"/another/game.gba");Slot_GameSeal(&loaded);put_file(file,&loaded,sizeof(loaded));
    CHECK(!Slot_GameLoad(game.path,&loaded));CHECK(!Slot_GameSave(&game));
    put_file(file,&game,sizeof(game));
    f_mkdir("/SYSTEM/SAVER");put_file("/SYSTEM/SAVER/options test.sav","SAVE DATA",9);
#ifdef SLOT_EVERDRIVE_PRO
    f_mkdir("/edgba/gamedata");f_mkdir("/edgba/gamedata/options test.gba");
    CHECK(Slot_ProConfigPath(game.path,path,sizeof(path)));
    CHECK(!strcmp(path,"/edgba/gamedata/options test.gba/romcfg.dat"));
    CHECK(Slot_GameSaveType(&game)==0);
    bytes[0]=1;bytes[1]=0xf2;
    {uint32_t crc=Slot_GameCRC(bytes,4);memcpy(bytes+4,&crc,4);}
    CHECK(Slot_ProConfigValid(bytes));put_file(path,bytes,8);CHECK(Slot_GameSaveType(&game)==2);
    game.save_choice=0;game.save_stamp=Slot_GameHash(bytes,8);CHECK(Slot_GameSaveType(&game)==0);
    bytes[1]=0xf4;{uint32_t crc=Slot_GameCRC(bytes,4);memcpy(bytes+4,&crc,4);}
    put_file(path,bytes,8);CHECK(Slot_GameSaveType(&game)==4); /* Stock menu changes win after application. */
    for(i=0;i<6;i++){
        game.save_choice=i;game.save_stamp=SLOT_GAME_PENDING;CHECK(Slot_GameSave(&game));
        CHECK(Slot_GameLoad(game.path,&loaded) && Slot_GameSaveType(&loaded)==i);
    }
    bytes[7]^=1;CHECK(!Slot_ProConfigValid(bytes));
    game.save_choice=SLOT_GAME_NATIVE;game.save_stamp=0;CHECK(Slot_GameSave(&game));
#else
    CHECK(Slot_GameMdePath(game.path,path,sizeof(path)));
    for(i=0;i<6;i++){
        CHECK(Slot_GameSetSaveType(&game,i));CHECK(Slot_GameSaveType(&game)==i);
        CHECK(Slot_GameReadBytes(path,bytes,16) && bytes[0]==i);
    }
    io_short_write=1;CHECK(!Slot_GameSetSaveType(&game,2));io_short_write=0;
    CHECK(Slot_GameSaveType(&game)==5);
    CHECK(!Slot_GameSetSaveType(&game,6));
    {char copy[304];snprintf(copy,sizeof(copy),"%s.bak",path);
     CHECK(f_rename(path,copy)==FR_OK);CHECK(Slot_GameSaveType(&game)==5);
     CHECK(Slot_GamePrepareSave(&game));CHECK(Slot_GameReadBytes(path,bytes,16) && bytes[0]==5);}
#endif
    CHECK(read_file("/SYSTEM/SAVER/options test.sav",sentinel,sizeof(sentinel))==9);
    CHECK(!memcmp(sentinel,"SAVE DATA",9));
    slot_platform=0;slot_count=1;slot_index[0]=0;slot_addon=0;
    strcpy(currentpath,"/Games/GBA");strcpy(pFilename_buffer[0].filename,"Options test.gba");
    strcpy(slot_folder,"/Games/GBA");pFilename_buffer[0].filesize=1; /* the menu resolves the copy as a launch does */
    game.features=0;
#ifdef SLOT_EVERDRIVE_PRO
    game.save_choice=5;game.save_stamp=SLOT_GAME_PENDING;
#endif
    CHECK(Slot_GameSave(&game));
#ifndef SLOT_X5 /* no per-game features rows on the X5 */
    events(KEY_B,KEY_B,0,KEY_A,KEY_DOWN);mock_keys[5]=KEY_LEFT;mock_keys[6]=KEY_B;
    Slot_CartBack();CHECK(mock_event==7);CHECK(!slot_addon && mock_boots==before);
    CHECK(Slot_GameLoad(game.path,&loaded) && loaded.features==1);
    CHECK(Slot_GameSaveType(&loaded)==4); /* 5 -> 4, or Pro 5 -> 4. */
    events(0,KEY_LEFT,KEY_B,0,0);Slot_CartBack();CHECK(Slot_GameLoad(game.path,&loaded) && !loaded.features);
    slot_platform=1;events(0,KEY_B,0,0,0);Slot_CartBack();CHECK(mock_event==2); /* GB: only the favourite row */
    slot_platform=2;events(0,KEY_B,0,0,0);Slot_CartBack();CHECK(mock_event==2);
#ifdef SLOT_EVERDRIVE_PRO
    {
        SlotFavourite *fav=&SLOT_FAVOURITE_ROWS[0];
        memset(fav,0,sizeof(*fav));strcpy(fav->path,"/Games/GBA/Options test.gba");
        fav->name_offset=11;fav->stem_length=12;slot_favourite_order[0]=0;
        slot_platform=SLOT_FAVOURITES;slot_count=1;slot_index[SLOT_FAVOURITES]=0;
        {char actual[256];CHECK(Slot_OptionsPath(actual) && !strcmp(actual,fav->path));}
        events(0,KEY_A,KEY_B,0,0);Slot_CartBack();
        CHECK(Slot_GameLoad(game.path,&loaded) && loaded.features==1);
        fav->platform=2;events(0,KEY_B,0,0,0);Slot_CartBack();CHECK(mock_event==2);
    }
#else
    for(i=0;i<3;i++){
        slot_platform=0;slot_count=1;slot_index[0]=0;slot_addon=1;slot_animations=0;
        strcpy(currentpath,"/Games/GBA");strcpy(pFilename_buffer[0].filename,"Options test.gba");
    strcpy(slot_folder,"/Games/GBA");pFilename_buffer[0].filesize=1; /* the menu resolves the copy as a launch does */
        game.features=i;CHECK(Slot_GameSave(&game));Slot_Play();
        CHECK(gl_boot_mode_pref==(i==2?1:2) && slot_addon==1);
    }
#endif
#endif
#ifdef SLOT_X5
    {
        SlotGameOptions now;
#define X5_SHELF() do{slot_platform=0;slot_count=1;slot_index[0]=0;strcpy(currentpath,"/Games/GBA"); \
    strcpy(slot_folder,"/Games/GBA");strcpy(pFilename_buffer[0].filename,"Options test.gba"); \
    pFilename_buffer[0].filesize=1;}while(0)
        slot_addon=1;gl_reset_on=1;slot_animations=0;
        X5_SHELF();events(0,KEY_LEFT,KEY_B,0,0);Slot_CartBack(); /* features: Default to No */
        CHECK(Slot_GameLoad(game.path,&now) && now.features==2);
        X5_SHELF();Slot_Play();CHECK(!slot_launch_reset && !slot_launch_on);
        now.features=1;CHECK(Slot_GameSave(&now));slot_addon=0;
        X5_SHELF();Slot_Play();CHECK(slot_launch_reset && slot_launch_on);
        slot_addon=1;
#undef X5_SHELF
    }
#endif
#ifndef SLOT_X5
    /* A GB game's In-game features only reach the reset. */
    {
        SlotGameOptions gb;char name[]="/Games/GB/Features.gb";unsigned pass;
        put_file(name,"ROM",3);
        for(pass=0;pass<4;pass++){
            /* Settings, then the game: yes/Default, no/Default, no/Yes, yes/No */
            static const unsigned char usual[]={1,0,0,1},own[]={0,0,1,2},on[]={1,0,1,0};
            CHECK(Slot_GameLoad(name,&gb));gb.features=own[pass];CHECK(Slot_GameSave(&gb));
            slot_addon=usual[pass];gl_reset_on=1;slot_animations=0;
            slot_platform=1;Slot_Scan();slot_index[1]=0;Slot_Play();
            CHECK(slot_launch_reset==on[pass] && gl_reset_on==1);
        }
        f_unlink(name);slot_addon=1;slot_platform=0;
    }
#endif
    slot_platform=0;slot_count=0;events(0,0,0,0,0);Slot_CartBack();CHECK(mock_event==0);
    f_unlink(file);f_unlink(backup);slot_index[0]=0;
}
