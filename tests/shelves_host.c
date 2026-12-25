/* Folder shelves and B-menu versions (Omega). Built on the frontend harness:
   gcc -Icommon tests/shelves_host.c; run with an empty-library card directory. */
#define main frontend_main
#include "frontend_host.c"
#undef main
static void shot(const char *name)
{
    char path[1400];unsigned i;FILE *f;
    snprintf(path,sizeof(path),"%s/../%s.ppm",card_root,name);f=fopen(path,"wb");
    fprintf(f,"P6 240 160 255\n");
    for(i=0;i<240*160;i++){unsigned p=slot_frame[i];fputc((p&31)*255/31,f);fputc(((p>>5)&31)*255/31,f);fputc(((p>>10)&31)*255/31,f);}
    fclose(f);
}
static void make(const char *path)
{
    char part[512];char *p;snprintf(part,sizeof(part),"%s",path);
    for(p=part+1;*p;p++)if(*p=='/'){*p=0;f_mkdir(part);*p='/';}
    put_file(path,"ROM",3);
}
/* The menu ignores keys until one frame with nothing held. */
static void back(unsigned a,unsigned b,unsigned c){events(0,a,b,c,0);Slot_CartBack();}
/* A on the shelf, choose on the split cartridges, A or Down. */
static void pick(unsigned a,unsigned b){events(0,a,b,0,0);if(Slot_PickVersion())Slot_Play();}
static unsigned tap(unsigned key){Slot_ShoulderKeys(key,key);return Slot_ShoulderKeys(0,0);}
int main(int argc,char **argv)
{
    void *memory;unsigned boots,i;
    if(argc!=2)return 2;snprintf(card_root,sizeof(card_root),"%s",argv[1]);
    memory=VirtualAlloc((void*)SLOT_FAVOURITE_BASE,0x09000000-SLOT_FAVOURITE_BASE,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if(memory!=(void*)SLOT_FAVOURITE_BASE)return 2;
    slot_frame=(uint16_t*)pReadCache;f_mkdir("/SYSTEM");f_mkdir(SLOT_DIR);
    slot_animations=0;slot_addon=1;slot_wrap=1;slot_remember=1;slot_theme=0;slot_skeuo=1;slot_show_titles=1;

    /* A flat library behaves as before: one unnamed shelf, no label. */
    make("/Games/GBC/Flat.gbc");slot_platform=2;Slot_Scan();
    CHECK(slot_shelf_total==1 && slot_count==1 && !slot_label[0]);
    CHECK(!Slot_ChangeFolder(1));
    events(0,KEY_B,0,0,0);Slot_CartBack();CHECK(mock_event==2); /* GB/GBC without versions still has a menu */

    make("/Games/GBA/Loose.gba");
    make("/Games/GBA/Backups/Advance Wars/Advance Wars.gba");
    make("/Games/GBA/Backups/Drill Dozer/Drill Dozer.gba");
    make("/Games/GBA/Backups/Drill Dozer/Wii U eShop/Drill Dozer [Wii U eShop].gba");
    make("/Games/GBA/Backups/Drill Dozer/English Translation/Drill Dozer [English Translation].gba");
    make("/Games/GBA/Backups/Drill Dozer/No Rom Here/readme.txt");
    make("/Games/GBA/Backups-Demos/A Very Long Demo Name That Will Certainly Need To Scroll Across/A Very Long Demo Name That Will Certainly Need To Scroll Across.gba");
    f_mkdir("/Games/GBA/Nothing");

    slot_platform=0;slot_index[0]=0;Slot_Scan();
    CHECK(slot_shelf_total==3);CHECK(!slot_shelf_names[0][0]);
    CHECK(!strcmp(slot_shelf_names[1],"Backups") && !strcmp(slot_shelf_names[2],"Backups-Demos"));
    CHECK(slot_count==1 && !strcmp(pFilename_buffer[0].filename,"Loose.gba") && !strcmp(slot_label,"GBA"));

    CHECK(Slot_ChangeFolder(1));CHECK(slot_count==2 && !strcmp(slot_label,"GBA - Backups"));
    CHECK(!strcmp(pFilename_buffer[0].filename,"Advance Wars.gba"));
    CHECK(!strcmp(pFilename_buffer[1].filename,"Drill Dozer.gba"));
    slot_index[0]=1;Slot_ReadTitle();CHECK(!strcmp(slot_title,"Drill Dozer"));
    Slot_DrawShelf(1,0,0,0);shot("shelf");

    Slot_ListVersions(1);CHECK(slot_version_count==3);
    CHECK(!strcmp(slot_version_names[1],"English Translation") && !strcmp(slot_version_names[2],"Wii U eShop"));
    Slot_ListVersions(0);CHECK(slot_version_count==1);

    boots=mock_boots;Slot_Play();CHECK(mock_boots==boots+1);
    CHECK(!strcmp(mock_launched,"/Games/GBA/Backups/Drill Dozer/Drill Dozer.gba"));
    CHECK(!strcmp(pFilename_buffer[slot_index[0]].filename,"Drill Dozer.gba")); /* rescanned */
    memcpy(slot_frame,loading_frame,sizeof(loading_frame));shot("loading");
    pick(KEY_RIGHT,KEY_A);CHECK(!strcmp(mock_launched,"/Games/GBA/Backups/Drill Dozer/English Translation/Drill Dozer [English Translation].gba"));
    memcpy(slot_frame,loading_frame,sizeof(loading_frame));shot("loading-version");
    /* Animated, as on the cart: nothing from the B screen may survive at the top. */
    {static uint16_t still[240*160];slot_animations=1;Slot_Scan();Slot_DrawShelf(1,0,0,0);
    pick(KEY_RIGHT,KEY_A);memcpy(still,loading_frame,sizeof(still));
    memcpy(slot_frame,still,sizeof(still));shot("loading-anim");
    Slot_Background();Slot_Chrome(0,0,0,0,0);CHECK(!memcmp(still,slot_frame,240*16*2));
    slot_animations=0;Slot_Scan();}
    pick(KEY_LEFT,KEY_A);CHECK(!strcmp(mock_launched,"/Games/GBA/Backups/Drill Dozer/Wii U eShop/Drill Dozer [Wii U eShop].gba"));
    boots=mock_boots;Slot_Play();CHECK(!strcmp(mock_launched,"/Games/GBA/Backups/Drill Dozer/Drill Dozer.gba"));
    pick(KEY_RIGHT,KEY_UP);CHECK(mock_boots==boots+1); /* Up leaves without launching */
    slot_chunky_font=1;Slot_Scan();Slot_DrawShelf(1,0,0,0);shot("shelf-chunky");slot_chunky_font=0;
    /* A on a game with versions splits it: the original first, Up backs out. */
    events(0,KEY_UP,0,0,0);CHECK(!Slot_PickVersion() && !slot_launch_version);
    events(0,KEY_A,0,0,0);CHECK(Slot_PickVersion() && slot_launch_version==0);
    events(0,KEY_B,0,0,0);CHECK(!Slot_PickVersion() && !slot_launch_version);
    events(0,KEY_RIGHT,KEY_DOWN,0,0);CHECK(Slot_PickVersion() && slot_launch_version==1); /* Down inserts */
    events(0,KEY_RIGHT,KEY_A,0,0);CHECK(Slot_PickVersion() && slot_launch_version==1);
    events(0,KEY_LEFT,KEY_A,0,0);CHECK(Slot_PickVersion() && slot_launch_version==2);
    boots=mock_boots;Slot_Play();CHECK(mock_boots==boots+1 && !slot_launch_version);
    CHECK(!strcmp(mock_launched,"/Games/GBA/Backups/Drill Dozer/Wii U eShop/Drill Dozer [Wii U eShop].gba"));
    Slot_DrawShelf(1,0,0,0);Slot_ListVersions(1);
    {
        const uint16_t *art[SLOT_SPLIT_BANKS]={0};
        unsigned v,w=slot_widths[0];
        /* Version folders named for regions fly their own flag. */
        snprintf(slot_version_names[1],SLOT_SHELF_NAME,"[Japan]");
        for(v=0;v<3;v++)art[v]=Slot_VersionArt(1,v,v);
        CHECK(art[1][(18+4)*w+17+5]==SLOT_RGB(206,30,48));
        CHECK(art[0][(18+4)*w+17+5]!=SLOT_RGB(206,30,48));
        Slot_SplitDraw(art,0,1,256);shot("split");
        Slot_SplitDraw(art,0,0,128);shot("split-opening");
        /* The chosen font, and a name too long for its column scrolls inside it. */
        {
            static uint16_t still[240*13];
            const int y=66+(71*74/120)/2+4;
            snprintf(slot_version_names[1],SLOT_SHELF_NAME,"Fire Emblem Sacred Echoes Demake");
            slot_chunky_font=1;slot_split_start=slot_vblanks;
            Slot_SplitDraw(art,0,1,256);shot("split-chunky");
            memcpy(still,slot_frame+y*240,sizeof(still));
            slot_vblanks+=SLOT_TITLE_PAUSE+40;
            CHECK(Slot_SplitNames(0,1));shot("split-scrolled");
            CHECK(memcmp(still,slot_frame+y*240,sizeof(still)));
            CHECK(!memcmp(still,slot_frame+y*240,3*2)); /* nothing spills out of its column */
            CHECK(slot_clip_left==0 && slot_clip_right==240 && !slot_scrolling_text);
            slot_chunky_font=0;
        }
        Slot_ListVersions(1);
    }
    /* Start on a split cartridge opens that copy's menu; back from it, the split is still there. */
    {
        SlotGameOptions game;
        events(0,KEY_RIGHT,KEY_SELECT,0,KEY_RIGHT);mock_keys[5]=KEY_B;mock_keys[7]=KEY_B;
        CHECK(!Slot_PickVersion() && !slot_launch_version);
        CHECK(Slot_GameLoad("/Games/GBA/Backups/Drill Dozer/English Translation/Drill Dozer [English Translation].gba",&game) && game.features==1);
        CHECK(Slot_GameLoad("/Games/GBA/Backups/Drill Dozer/Drill Dozer.gba",&game) && game.features==0);
        events(0,0,0,0,0);
    }
    /* Tags become pictures: sources and regions leave the name, others stay. */
    {
        char plain[100];unsigned region,w=slot_widths[0],s;
        static uint16_t sheet[240*160];
        CHECK(Slot_PlainName("Drill Dozer [Wii U eShop]",plain,sizeof(plain),0,0)==SLOT_FROM_WIIU && !strcmp(plain,"Drill Dozer"));
        CHECK(Slot_PlainName("Tetris [3DS eShop] [Unreleased]",plain,sizeof(plain),0,0)==SLOT_FROM_3DS && !strcmp(plain,"Tetris [Unreleased]"));
        CHECK(Slot_PlainName("Qwak (Demo) [No-Intro]",plain,sizeof(plain),0,0)==SLOT_FROM_UNKNOWN && !strcmp(plain,"Qwak (Demo)"));
        CHECK(Slot_PlainName("Contra [Contra Anniversary Collection]",plain,sizeof(plain),0,0)==SLOT_FROM_COLLECTION);
        CHECK(Slot_PlainName("A [Wii Disc]",plain,sizeof(plain),0,0)==SLOT_FROM_COLLECTION);
        Slot_VersionLabel("[Japan]",plain,sizeof(plain));CHECK(!strcmp(plain,"Original"));
        Slot_VersionLabel("[Europe] [Spanish & Italian]",plain,sizeof(plain));CHECK(!strcmp(plain,"Original"));
        Slot_VersionLabel("[USA, Australia]",plain,sizeof(plain));CHECK(!strcmp(plain,"Original"));
        Slot_VersionLabel("[French]",plain,sizeof(plain));CHECK(!strcmp(plain,"Original"));
        Slot_VersionLabel("[Alt 1]",plain,sizeof(plain));CHECK(!strcmp(plain,"[Alt 1]"));
        Slot_VersionLabel("Pocket Rumble",plain,sizeof(plain));CHECK(!strcmp(plain,"Pocket Rumble"));
        Slot_PlainName("[French]",plain,sizeof(plain),1,&region);CHECK(region==SLOT_FRANCE);
        /* Every icon side by side, to look at. */
        for(s=0;s<240*160;s++)sheet[s]=SLOT_RGB(240,232,228);
        for(s=1;s<SLOT_SOURCES;s++)Slot_SourceIcon(sheet+10*240+10+(s-1)*20,240,s);
        memcpy(slot_frame,sheet,sizeof(sheet));shot("source-icons");
        (void)w;
    }
    /* One version: straight in, no screen. */
    slot_index[0]=0;events(0,0,0,0,0);CHECK(Slot_PickVersion() && !slot_launch_version);slot_index[0]=1;
    /* The menu on the second version. */
    events(0,0,0,0,0);mock_keys[100]=KEY_B;Slot_VersionMenu(1);shot("back");
    slot_index[0]=0;events(0,KEY_B,0,0,0);Slot_CartBack();shot("back-single");slot_index[0]=1;

    /* Each copy keeps its own options. */
    {
        SlotGameOptions game;
        events(0,KEY_RIGHT,KEY_B,0,0);Slot_VersionMenu(1);
        CHECK(Slot_GameLoad("/Games/GBA/Backups/Drill Dozer/English Translation/Drill Dozer [English Translation].gba",&game) && game.features==2);
        CHECK(Slot_GameLoad("/Games/GBA/Backups/Drill Dozer/Drill Dozer.gba",&game) && game.features==0);
    }

    /* "Put in NOR" is above the favourite row: two Ups from the first. */
    nor_calls=0;boots=mock_boots;
    events(0,KEY_UP,KEY_UP,KEY_A,0);mock_keys[5]=KEY_B;Slot_CartBack();CHECK(!nor_calls); /* cancelled */
    events(0,KEY_UP,KEY_UP,KEY_A,KEY_A);mock_keys[6]=KEY_B;Slot_CartBack();CHECK(!nor_calls); /* A held from before is not a yes */
    nor_result=0;nor_calls=0;events(0,KEY_UP,KEY_UP,KEY_A,0);mock_keys[6]=KEY_A;
    if(!setjmp(nor_off)){Slot_VersionMenu(1);CHECK(!"ready screen should wait for power off");}
    else shot("nor-ready");
    CHECK(nor_calls==1 && !strcmp(nor_asked,"/Games/GBA/Backups/Drill Dozer/English Translation/Drill Dozer [English Translation].gba"));
    nor_result=1;mock_waits=0;events(0,KEY_UP,KEY_UP,KEY_A,0);mock_keys[5]=KEY_A;Slot_CartBack();CHECK(mock_waits==1);shot("nor-pending");
    CHECK(slot_count==2 && mock_boots==boots); /* back at the shelf, nothing launched */
    nor_result=2;events(0,KEY_UP,KEY_UP,KEY_A,0);mock_keys[5]=KEY_A;Slot_CartBack();CHECK(mock_waits==2);
    events(0,KEY_UP,KEY_UP,KEY_A,0);mock_keys[100]=KEY_B;mock_keys[101]=KEY_B;
    Slot_CartBack();shot("nor-ask");
    nor_result=0;

    /* Folder and position survive a restart; so does the return from a game. */
    slot_config_dirty=1;CHECK(Slot_SaveConfig());slot_shelf[0]=0;slot_index[0]=0;Slot_ReadConfig();
    CHECK(slot_shelf[0]==1 && slot_index[0]==1);
    slot_remember=0;slot_config_dirty=1;CHECK(Slot_SaveConfig());
    slot_return_pending=1;slot_return_platform=0;strcpy(slot_return_filename,"Drill Dozer.gba");
    slot_shelf[0]=0;eject_sounds=0;loop_calls=240;loop_active=1;
    if(!setjmp(loop_exit))Slot_Run();
    loop_active=0;Slot_CancelArt();
    CHECK(slot_shelf[0]==1 && eject_sounds==1 && !strcmp(pFilename_buffer[slot_index[0]].filename,"Drill Dozer.gba"));
    slot_return_pending=0;Slot_ReadConfig();CHECK(slot_shelf[0]==0); /* remember off, normal start */
    slot_remember=1;

    /* Wrap, long title, and a folder with no game of its own name. */
    slot_platform=0;slot_shelf[0]=2;slot_index[0]=0;Slot_Scan();
    CHECK(slot_count==1);slot_show_titles=1;
    Slot_DrawShelf(0,0,0,0);shot("long-start");CHECK(Slot_TitleOverflow()>0);
    slot_vblanks=slot_title_start+SLOT_TITLE_PAUSE+Slot_TitleOverflow();CHECK(Slot_TitleScroll()==Slot_TitleOverflow()/2);
    slot_vblanks=slot_title_start+SLOT_TITLE_PAUSE+2*Slot_TitleOverflow()+5;CHECK(Slot_TitleScroll()==Slot_TitleOverflow());
    Slot_DrawTitle();shot("long-end");
    Slot_Play();memcpy(slot_frame,loading_frame,sizeof(loading_frame));shot("loading-long");Slot_Scan();
    /* Past the last folder, the next system with games: GB has none. */
    CHECK(Slot_ChangeFolder(1));CHECK(slot_platform==2 && slot_last_platform==2 && !strcmp(pFilename_buffer[0].filename,"Flat.gbc"));
    /* Then round to the first of GBA, not the one it was left on, and back to its last. */
    CHECK(slot_shelf[0]==2 && Slot_ChangeFolder(1));CHECK(slot_platform==0 && slot_shelf[0]==0 && !strcmp(slot_label,"GBA"));
    CHECK(Slot_ChangeFolder(1));CHECK(slot_shelf[0]==1);slot_index[0]=1;
    CHECK(Slot_ChangeFolder(-1) && slot_shelf[0]==0 && Slot_ChangeFolder(-1));CHECK(slot_platform==2);
    CHECK(Slot_ChangeFolder(-1));CHECK(slot_platform==0 && slot_shelf[0]==2 && slot_shelf_index[0][1]==1);
    CHECK(Slot_ChangeFolder(-1));CHECK(slot_shelf[0]==1 && slot_index[0]==1); /* each keeps its place */
    /* L and R still go to the folder a system was left on. */
    CHECK(Slot_ChangeShelf(-1) && Slot_ChangeShelf(1));CHECK(slot_platform==0 && slot_shelf[0]==1);
    make("/Games/GBA/Backups/Broken/other.gba");
    slot_shelf[0]=1;slot_index[0]=1;Slot_Scan();CHECK(!strcmp(pFilename_buffer[1].filename,"Broken.gba"));
    boots=mock_boots;mock_waits=0;Slot_Play();CHECK(mock_boots==boots && mock_waits==1);

    /* L/R jump by letter; Select favourites; Select + L/R changes system. */
    {
        static const char *const names[]={"1942","Advance Wars","Astro Boy","Bomberman","Castlevania","Contra"};
        unsigned n;
        for(n=0;n<6;n++){char path[200];snprintf(path,sizeof(path),"/Games/GBA/Letters/%s.gba",names[n]);make(path);}
        slot_platform=0;slot_shelf[0]=0;slot_index[0]=0;Slot_Scan();
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Letters"))CHECK(Slot_ChangeFolder(1));
        CHECK(slot_count==6);slot_index[0]=1;slot_select_up=1;slot_select_alone=0;
        CHECK(tap(KEY_R));CHECK(slot_index[0]==3 && !strcmp(slot_title,"Bomberman"));
        tap(KEY_R);CHECK(slot_index[0]==4);
        tap(KEY_R);CHECK(slot_index[0]==0); /* wraps to the numbers */
        tap(KEY_L);CHECK(slot_index[0]==4); /* wraps back to C */
        slot_index[0]=5;tap(KEY_L);CHECK(slot_index[0]==4); /* start of this letter */
        tap(KEY_L);CHECK(slot_index[0]==3);
        slot_index[0]=2;tap(KEY_L);CHECK(slot_index[0]==1);
        Slot_DrawShelf(1,0,0,0);shot("letters");

        CHECK(!Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT));
        CHECK(Slot_ShoulderKeys(KEY_R,KEY_SELECT|KEY_R)==3);CHECK(slot_platform!=0); /* held Select + R: next system */
        CHECK(!Slot_ShoulderKeys(0,0));CHECK(!slot_favourite_count); /* letting go favourites nothing */
        CHECK(!Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT));
        CHECK(Slot_ShoulderKeys(KEY_L,KEY_SELECT|KEY_L)==3);CHECK(slot_platform==0);
        CHECK(!Slot_ShoulderKeys(0,0));
        slot_select_up=0;Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT);CHECK(!Slot_ShoulderKeys(0,0)); /* held on arrival */
    }

    /* Favourites, as on the Pro: a mixed shelf that keeps versions. */
    {
        static const char *const dozer="/Games/GBA/Backups/Drill Dozer/Drill Dozer.gba";
        unsigned removed;char actual[256];
        slot_platform=0;slot_shelf[0]=0;slot_index[0]=0;Slot_Scan();
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Backups"))CHECK(Slot_ChangeFolder(1));
        for(i=0;i<slot_count && strcmp(pFilename_buffer[i].filename,"Drill Dozer.gba");i++){}
        CHECK(i<slot_count);slot_index[0]=i;Slot_ReadTitle();
        /* A tap of Select, let go, opens the game's menu; its last row adds it. */
        slot_select_up=1;Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT);CHECK(!slot_favourite_count && !slot_toast);
        events(0,KEY_UP,KEY_A,0,KEY_B);CHECK(Slot_ShoulderKeys(0,0)==1);shot("select-menu");CHECK(slot_toast && !strcmp(slot_toast,"Added to favourites"));
        Slot_DrawShelf(i,0,0,0);Slot_PresentShelf();shot("favourite-added");
        slot_platform=2;slot_index[2]=0;Slot_Scan();CHECK(slot_count==1);
        CHECK(!strcmp(Slot_ToggleFavourite(0,&removed),"Added to favourites"));
        slot_platform=SLOT_FAVOURITES;slot_index[SLOT_FAVOURITES]=0;Slot_Scan();
        CHECK(slot_count==2 && !strcmp(slot_label,"Favourites"));CHECK(!Slot_ChangeFolder(1));
        CHECK(Slot_GamePlatform(0)==0 && Slot_GamePlatform(1)==2); /* sorted by name, systems mixed */
        CHECK(!strcmp(slot_title,"Drill Dozer"));CHECK(Slot_OptionsPath(actual) && !strcmp(actual,dozer));
        Slot_DrawShelf(0,0,0,0);shot("favourites");
        boots=mock_boots;Slot_Play();CHECK(mock_boots==boots+1 && !strcmp(mock_launched,dozer));
        CHECK(slot_platform==SLOT_FAVOURITES && slot_count==2);
        pick(KEY_RIGHT,KEY_A);CHECK(!strcmp(mock_launched,"/Games/GBA/Backups/Drill Dozer/English Translation/Drill Dozer [English Translation].gba"));
        /* The shelf and position survive a restart. */
        slot_index[SLOT_FAVOURITES]=1;slot_config_dirty=1;CHECK(Slot_SaveConfig());
        slot_platform=0;slot_index[SLOT_FAVOURITES]=0;slot_last_shelf=0;Slot_ReadConfig();
        CHECK(slot_platform==SLOT_FAVOURITES && slot_index[SLOT_FAVOURITES]==1);
        /* Select + L/R reaches the shelf from a system and leaves it again. */
        Slot_Scan();slot_select_up=1;Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT);
        CHECK(Slot_ShoulderKeys(KEY_R,KEY_SELECT|KEY_R)==3);CHECK(slot_platform==0);
        CHECK(Slot_ShoulderKeys(KEY_L,KEY_SELECT|KEY_L)==3);CHECK(slot_platform==SLOT_FAVOURITES && slot_count==2);
        Slot_ShoulderKeys(0,0);
        /* Holding Select opens the favourites menu: remove, then add back. */
        slot_platform=0;Slot_Scan();
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Backups"))CHECK(Slot_ChangeFolder(1));
        for(i=0;i<slot_count && strcmp(pFilename_buffer[i].filename,"Drill Dozer.gba");i++){}
        slot_index[0]=i;Slot_ReadTitle();
        for(i=0;i<2;i++){
            slot_select_up=1;CHECK(!Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT));
            CHECK(!Slot_ShoulderKeys(0,KEY_SELECT));slot_vblanks+=SLOT_SELECT_HOLD;
            events(0,KEY_A,0,0,0);CHECK(Slot_ShoulderKeys(0,KEY_SELECT)==1);
            CHECK(!strcmp(slot_toast,i?"Added to favourites":"Removed from favourites"));
            CHECK(!Slot_ShoulderKeys(0,0));
        }
        /* Its other row goes to Favourites, and B comes back. */
        slot_select_up=1;Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT);slot_vblanks+=SLOT_SELECT_HOLD;
        events(0,KEY_DOWN,KEY_A,0,0);CHECK(Slot_ShoulderKeys(0,KEY_SELECT)==3);
        CHECK(slot_platform==SLOT_FAVOURITES && slot_count==2);Slot_ShoulderKeys(0,0);
        Slot_LeaveFavourites();CHECK(slot_platform==0 && slot_count);
        slot_platform=SLOT_FAVOURITES;Slot_Scan();
        /* Removing the last one leaves for a system shelf. */
        slot_index[SLOT_FAVOURITES]=0;Slot_ReadTitle();CHECK(Slot_FavouriteKey());CHECK(slot_count==1 && slot_platform==SLOT_FAVOURITES);
        CHECK(Slot_FavouriteKey());CHECK(slot_platform!=SLOT_FAVOURITES && slot_count);
    }

    /* A favourite carries a star on its cartridge, on any shelf. */
    {
        unsigned w=slot_widths[0],gold=SLOT_RGB(255,206,48),at=(18+4)*w+(16+88-12)+5;SlotCache *cache;
        slot_platform=0;slot_shelf[0]=0;slot_index[0]=0;Slot_Scan();
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Letters"))CHECK(Slot_ChangeFolder(1));
        CHECK(!Slot_IsFavourite(1));cache=Slot_GetCache(1);CHECK(cache && Slot_CachedPixels(cache)[at]!=gold);
        slot_index[0]=1;Slot_ReadTitle();Slot_FavouriteKey();
        CHECK(Slot_IsFavourite(1) && !Slot_IsFavourite(0));
        cache=Slot_GetCache(1);CHECK(cache && Slot_CachedPixels(cache)[at]==gold);
        Slot_DrawShelf(1,0,0,0);slot_toast=0;shot("star");
        Slot_FavouriteKey();cache=Slot_GetCache(1);CHECK(cache && Slot_CachedPixels(cache)[at]!=gold);
    }

    /* The start shelf: a system and folder, applied at power on. */
    {
        unsigned backups;
        slot_start=0;CHECK(!strcmp(Slot_StartName(),"Last used"));
        slot_platform=0;Slot_Scan();
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Backups"))CHECK(Slot_ChangeFolder(1));
        backups=slot_shelf[0];Slot_ToggleStart();CHECK(slot_start==1 && !strcmp(Slot_StartName(),"This shelf"));
        CHECK(Slot_ChangeFolder(1));CHECK(!strcmp(Slot_StartName(),"GBA"));
        slot_config_dirty=1;CHECK(Slot_SaveConfig());slot_start=0;slot_start_folder=0;
        Slot_ReadConfig();CHECK(slot_start==1 && slot_shelf[0]!=backups);
        Slot_ApplyStart();CHECK(slot_platform==0 && slot_shelf[0]==backups && slot_index[0]==0);
        Slot_Scan();Slot_ToggleStart();CHECK(!slot_start);
        slot_start=SLOT_FAVOURITES+1;slot_start_folder=Slot_FolderHash("");Slot_ApplyStart();CHECK(slot_platform==SLOT_FAVOURITES);
        slot_platform=0;slot_start=0;Slot_ApplyStart();CHECK(slot_platform==0);
        Slot_Scan();
    }

    /* Every setting has its text, and the Help pages list them. */
    {
        unsigned total=sizeof(slot_setting_labels)/sizeof(*slot_setting_labels),pages,n;
        for(n=0;n<total;n++)CHECK(Slot_SettingText(slot_setting_labels[n])!=0);
        pages=Slot_HelpScreen(slot_setting_labels,total,0,0,KEY_SELECT,KEY_START|KEY_SELECT);CHECK(pages>5 && pages<24);
        for(n=0;n<pages;n++){
            char name[24];Slot_HelpScreen(slot_setting_labels,total,n,1,KEY_SELECT,KEY_START|KEY_SELECT);
            snprintf(name,sizeof(name),"help-%u",n);shot(name);
        }
        {
            const char *values[sizeof(slot_setting_labels)/sizeof(*slot_setting_labels)];
            for(n=0;n<total;n++)values[n]="On";
            values[10]="This shelf";
            slot_vblanks=1000;Slot_Settings(slot_setting_labels,values,total,10);Slot_HelpRow(slot_setting_labels[10]);shot("settings-help");
            CHECK(!Slot_HelpMoved(slot_setting_labels[10]));
            slot_vblanks=1000+60+40;CHECK(Slot_HelpMoved(slot_setting_labels[10]));
            Slot_HelpRow(slot_setting_labels[10]);CHECK(slot_help_offset==20);shot("settings-help-scrolled");
        }
    }

    /* Select held for a second opens the menu; held less, or with another
       button, it does not. */
    {
        unsigned before;
        slot_platform=0;Slot_Scan();if(!slot_favourite_count){slot_index[0]=0;Slot_FavouriteKey();}
        before=slot_favourite_count;CHECK(before);
        slot_select_up=1;slot_vblanks=5000;CHECK(!Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT));
        slot_vblanks=5059;CHECK(!Slot_ShoulderKeys(0,KEY_SELECT));
        slot_vblanks=5060;events(0,KEY_B,0,0,0);CHECK(Slot_ShoulderKeys(0,KEY_SELECT)==1);shot("hold-menu");
        CHECK(!Slot_ShoulderKeys(0,0) && slot_favourite_count==before && slot_platform==0);
        slot_select_up=1;Slot_ShoulderKeys(KEY_SELECT,KEY_SELECT);slot_vblanks+=300;
        Slot_ShoulderKeys(KEY_A,KEY_SELECT|KEY_A);CHECK(!Slot_ShoulderKeys(0,0) && slot_platform==0);
    }

    /* B only goes back when it is let go; held for a second it lists the
       letters the shelf has games for. */
    {
        static uint16_t before[240*160];unsigned n,wrong,x,y,drawn=slot_animations;char letters[SLOT_LETTER_MAX];uint16_t starts[SLOT_LETTER_MAX];
        slot_platform=0;slot_shelf[0]=0;slot_index[0]=0;Slot_Scan();slot_toast=0;
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Letters"))CHECK(Slot_ChangeFolder(1));
        CHECK(Slot_ListLetters(letters,starts)==4 && !memcmp(letters,"#ABC",4));
        CHECK(starts[0]==0 && starts[1]==1 && starts[2]==3 && starts[3]==4);
        slot_index[0]=2;Slot_ReadTitle();
        CHECK(!tap(KEY_B) && slot_platform==0 && slot_index[0]==2); /* a tap does nothing on a shelf */
        slot_vblanks=7000;CHECK(!Slot_ShoulderKeys(KEY_B,KEY_B));
        slot_vblanks=7059;CHECK(!Slot_ShoulderKeys(0,KEY_B));
        slot_vblanks=7060;events(0,KEY_B,0,0,0);CHECK(Slot_ShoulderKeys(0,KEY_B)==1 && mock_event==2);
        CHECK(slot_index[0]==2 && !Slot_ShoulderKeys(0,0)); /* B closes it, on the same game */
        #define HOLD_B() (Slot_ShoulderKeys(0,0),Slot_ShoulderKeys(KEY_B,KEY_B),slot_vblanks+=SLOT_BACK_HOLD,Slot_ShoulderKeys(0,KEY_B))
        for(slot_animations=0;slot_animations<2;slot_animations++) {
            slot_index[0]=2;Slot_ReadTitle();
            Slot_DrawShelf(2,0,0,0);Slot_PresentShelf();memcpy(before,VideoBuffer,sizeof(before));
            events(0,KEY_B,0,0,0);HOLD_B();
            Slot_DrawShelf(2,0,0,0);CHECK(!memcmp(VideoBuffer,slot_frame,sizeof(before))); /* no trace of the panel */
            CHECK(!memcmp(before,slot_frame,sizeof(before)));
            events(0,KEY_DOWN,KEY_A,0,0);HOLD_B();CHECK(slot_index[0]==3 && !strcmp(slot_title,"Bomberman"));
            Slot_DrawShelf(3,0,0,0);CHECK(!memcmp(VideoBuffer,slot_frame,sizeof(before)));
            events(0,KEY_DOWN,KEY_DOWN,KEY_A,0);HOLD_B();CHECK(slot_index[0]==0); /* round to # */
            events(0,KEY_UP,KEY_A,0,0);HOLD_B();CHECK(slot_index[0]==4);         /* and back to C */
            slot_index[0]=5;events(0,KEY_A,0,0,0);HOLD_B();CHECK(slot_index[0]==4); /* its first game */
            slot_index[0]=5;events(0,KEY_LEFT,KEY_RIGHT,KEY_B,0);HOLD_B();CHECK(slot_index[0]==5); /* one column */
        }
        slot_animations=drawn;
        /* The panel leaves the rest of the shelf alone. */
        slot_index[0]=2;Slot_ReadTitle();Slot_DrawShelf(2,0,0,0);memcpy(before,slot_frame,sizeof(before));
        Slot_DrawLetters(letters,4,1);shot("letter-list");
        for(wrong=0,y=0;y<160;y++)for(x=Slot_LetterWidth(4);x<240;x++)wrong+=before[y*240+x]!=slot_frame[y*240+x];
        CHECK(!wrong);
        /* Pressing something else calls it off, and B already held is no press. */
        Slot_ShoulderKeys(0,0);Slot_ShoulderKeys(KEY_B,KEY_B);slot_vblanks+=90;
        CHECK(!Slot_ShoulderKeys(KEY_RIGHT,KEY_B|KEY_RIGHT) && !Slot_ShoulderKeys(0,KEY_B));
        Slot_ShoulderKeys(0,0);slot_back_up=0;Slot_ShoulderKeys(KEY_B,KEY_B);slot_vblanks+=90;CHECK(!Slot_ShoulderKeys(0,KEY_B));
        Slot_ShoulderKeys(0,0);
        /* Every letter, in two columns. */
        for(n=0;n<27;n++){char path[200];snprintf(path,sizeof(path),"/Games/GBA/Alphabet/%c Game.gba",n?'A'+n-1:'7');make(path);}
        slot_platform=0;slot_shelf[0]=0;slot_index[0]=0;Slot_Scan();
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Alphabet"))CHECK(Slot_ChangeFolder(1));
        CHECK(slot_count==27 && Slot_ListLetters(letters,starts)==27 && letters[26]=='Z');
        slot_index[0]=0;events(0,KEY_RIGHT,KEY_A,0,0);HOLD_B();CHECK(slot_index[0]==14);
        events(0,KEY_LEFT,KEY_A,0,0);HOLD_B();CHECK(slot_index[0]==0);
        slot_index[0]=13;events(0,KEY_RIGHT,KEY_A,0,0);HOLD_B();CHECK(slot_index[0]==26); /* the second column is one shorter */
        for(i=0;i<2;i++){
            slot_chunky_font=i;slot_index[0]=13;Slot_ReadTitle();Slot_DrawShelf(13,0,0,0);
            Slot_DrawLetters(letters,27,13);shot(i?"letter-list-chunky":"letter-list-full");
        }
        slot_chunky_font=0;
        /* On Favourites a tap still leaves, and a hold lists its letters. */
        slot_platform=0;slot_index[0]=0;slot_toast=0;Slot_ReadTitle();
        CHECK(Slot_ShowFavourites() && slot_platform==SLOT_FAVOURITES);
        events(0,KEY_B,0,0,0);CHECK(HOLD_B()==1 && slot_platform==SLOT_FAVOURITES);CHECK(!Slot_ShoulderKeys(0,0) && slot_platform==SLOT_FAVOURITES);
        CHECK(!Slot_ShoulderKeys(KEY_B,KEY_B) && slot_platform==SLOT_FAVOURITES);
        CHECK(Slot_ShoulderKeys(0,0)==3 && slot_platform==0);
        #undef HOLD_B
    }

    /* Holding L or R changes system when let go; a tap does not. */
    {
        slot_platform=0;Slot_Scan();slot_toast=0;slot_vblanks=9000;
        CHECK(!Slot_ShoulderKeys(KEY_R,KEY_R));slot_vblanks=9059;CHECK(!Slot_ShoulderKeys(0,KEY_R));
        slot_vblanks=9060;CHECK(Slot_ShoulderKeys(0,KEY_R)==1 && !strcmp(slot_toast,"Release for next system"));
        slot_vblanks=9300;CHECK(!Slot_ShoulderKeys(0,KEY_R) && slot_toast_start==9300 && slot_platform==0);
        CHECK(Slot_ShoulderKeys(0,0)==3 && slot_platform!=0 && !slot_busy && !slot_toast);
        CHECK(!Slot_ShoulderKeys(KEY_L,KEY_L));slot_vblanks+=60;CHECK(Slot_ShoulderKeys(0,0)==3 && slot_platform==0);
        /* Pressing something else calls it off. */
        Slot_ShoulderKeys(KEY_R,KEY_R);slot_vblanks+=90;Slot_ShoulderKeys(KEY_A,KEY_A|KEY_R);
        CHECK(!Slot_ShoulderKeys(0,0) && slot_platform==0);
    }

    /* A flag in the corner, from the tag file in the game's folder. */
    {
        unsigned w=slot_widths[0],at=(18+4)*w+17+3,i,n;char path[MAX_path_len];
        static const struct {const char *tag;unsigned region;} tags[]={
            {"[Europe].txt",SLOT_EUROPE},{"[USA, Europe].txt",SLOT_USA|SLOT_EUROPE<<8},{"[Japan].txt",SLOT_JAPAN},
            {"[World].txt",SLOT_WORLD},{"[USA, Australia].txt",SLOT_USA|SLOT_AUSTRALIA<<8}};
        CHECK(!Slot_TagRegion("[Rumble Support].txt") && !Slot_TagRegion("[Europe].sav") && !Slot_TagRegion("Europe.txt"));
        slot_platform=0;slot_shelf[0]=0;Slot_Scan();
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Backups"))CHECK(Slot_ChangeFolder(1));
        for(n=0;n<slot_count && strcmp(pFilename_buffer[n].filename,"Drill Dozer.gba");n++){}
        CHECK(n<slot_count);CHECK(!Slot_Region(n));
        for(i=0;i<sizeof(tags)/sizeof(*tags);i++){
            FIL out;SlotCache *cache;char name[16];
            snprintf(path,sizeof(path),"/Games/GBA/Backups/Drill Dozer/%s",tags[i].tag);
            CHECK(f_open(&out,path,FA_WRITE|FA_CREATE_ALWAYS)==FR_OK);f_close(&out);
            CHECK(Slot_Region(n)==tags[i].region);
            slot_index[0]=n;Slot_ResetCache();Slot_FillCache();cache=Slot_GetCache(n);
            CHECK(cache && Slot_CachedPixels(cache)[at]==Slot_FlagPixel(tags[i].region&255,2,3));
            Slot_ReadTitle();Slot_DrawShelf(n,0,0,0);snprintf(name,sizeof(name),"flag-%u",i);shot(name);
            CHECK(f_unlink(path)==FR_OK);
        }
        /* A loose game has no folder of its own, so no flag. */
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Letters"))CHECK(Slot_ChangeFolder(1));
        CHECK(!Slot_Region(0));
    }

    /* Symbols along the bottom of the label, one for each feature tag. */
    {
        unsigned w=slot_widths[0],i,n;char path[MAX_path_len];SlotCache *cache;
        static const char *const tags[]={"[Link Cable Supported - Split Screen].txt","[Real-Time Clock].txt",
            "[Rumble Support].txt","[Motion Sensor].txt","[Solar Sensor].txt","[GBC Enhanced].txt","[GBA Enhanced].txt",
            "[Game Boy Player Enhanced].txt"};
        CHECK(!Slot_TagFeature("[SGB Enhanced].txt") && !Slot_TagFeature("[GB Compatible].txt") &&
              !Slot_TagFeature("[Not My Rip].txt"));
        slot_platform=0;slot_shelf[0]=0;Slot_Scan();
        while(strcmp(slot_shelf_names[slot_shelf[0]],"Backups"))CHECK(Slot_ChangeFolder(1));
        for(n=0;n<slot_count && strcmp(pFilename_buffer[n].filename,"Drill Dozer.gba");n++){}
        CHECK(n<slot_count);
        for(i=0;i<sizeof(tags)/sizeof(*tags);i++){
            FIL out;snprintf(path,sizeof(path),"/Games/GBA/Backups/Drill Dozer/%s",tags[i]);
            CHECK(f_open(&out,path,FA_WRITE|FA_CREATE_ALWAYS)==FR_OK);f_close(&out);
        }
        CHECK(Slot_Tags(n)==((1u<<SLOT_FEATURES)-1)<<16);
        slot_index[0]=n;Slot_ResetCache();Slot_FillCache();cache=Slot_GetCache(n);
        /* Six fit; the clock is the second symbol, its top edge dark. */
        CHECK(cache && Slot_CachedPixels(cache)[(17+45-11)*w+17+12+5]==SLOT_RGB(48,32,8));
        CHECK(Slot_CachedPixels(cache)[(17+45-11+1)*w+17+12+4]==SLOT_RGB(40,40,47));
        /* The Omega DE has no sensors: motion and solar are crossed out, rumble is not. */
        CHECK(Slot_CachedPixels(cache)[(17+45-11)*w+17+36]==SLOT_RGB(220,20,30));
        CHECK(Slot_CachedPixels(cache)[(17+45-11)*w+17+48]==SLOT_RGB(220,20,30));
        CHECK(Slot_CachedPixels(cache)[(17+45-11)*w+17+24]!=SLOT_RGB(220,20,30));
        Slot_ReadTitle();Slot_DrawShelf(n,0,0,0);shot("symbols");
        /* The Game Boy Player's shows only with the setting for one. */
        for(i=0;i+1<sizeof(tags)/sizeof(*tags);i++){
            snprintf(path,sizeof(path),"/Games/GBA/Backups/Drill Dozer/%s",tags[i]);CHECK(f_unlink(path)==FR_OK);
        }
        {
            uint16_t off;
            slot_gb_player=0;Slot_ResetCache();Slot_FillCache();cache=Slot_GetCache(n);CHECK(cache);
            off=Slot_CachedPixels(cache)[(17+45-11+1)*w+17+3];
            slot_gb_player=1;Slot_ResetCache();Slot_FillCache();cache=Slot_GetCache(n);
            CHECK(cache && Slot_CachedPixels(cache)[(17+45-11+1)*w+17+3]==SLOT_RGB(94,66,160) && off!=SLOT_RGB(94,66,160));
            slot_gb_player=0;
        }
        snprintf(path,sizeof(path),"/Games/GBA/Backups/Drill Dozer/%s",tags[i]);CHECK(f_unlink(path)==FR_OK);
    }

    /* While a shelf is read: its name and a spinner. */
    {
        slot_platform=0;slot_shelf[0]=0;Slot_Scan();
        Slot_Busy(0);CHECK(slot_busy);shot("busy-system");
        slot_vblanks+=10;Slot_BusyTick();CHECK(VideoBuffer[(79-9)*240+120]!=VideoBuffer[65*240+105]);
        Slot_Busy(1);memcpy(slot_frame,VideoBuffer,240*160*2);shot("busy-folder");slot_busy=0;
    }

    printf("Shelf tests: %u checks, %u failed\n",checks,failed);
    return failed?1:0;
}
