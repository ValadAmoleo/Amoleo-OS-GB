/* Folder shelves, B-menu versions, titles and loading names on the Pro menu.
   Built on the Pro frontend harness:
   gcc -Icommon -Iplatform/everdrive-pro tests/everdrive_shelves_host.c
   Run with a card directory holding SYSTEM/ and no games. */
#define main frontend_main
#include "everdrive_frontend_host.c"
#undef main
static void shot(const char *name,const uint16_t *pixels)
{
    char path[1400];unsigned i;FILE *f;
    snprintf(path,sizeof(path),"%s/../%s.ppm",card_root,name);f=fopen(path,"wb");
    fprintf(f,"P6 240 160 255\n");
    for(i=0;i<240*160;i++){unsigned p=pixels[i];fputc((p&31)*255/31,f);fputc(((p>>5)&31)*255/31,f);fputc(((p>>10)&31)*255/31,f);}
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
static void returned(const char *path)
{
    strcpy(slot_return_path,path);strcpy(slot_return_filename,strrchr(path,'/')+1);
    slot_return_platform=0;slot_return_pending=1;
}
#define DOZER "/Games/GBA/Backups/Drill Dozer"
int main(int argc,char **argv)
{
    void *memory;unsigned boots,removed;
    if(argc!=2)return 2;snprintf(card_root,sizeof(card_root),"%s",argv[1]);
    memory=VirtualAlloc((void*)SLOT_FAVOURITE_BASE,0x09000000-SLOT_FAVOURITE_BASE,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if(memory!=(void*)SLOT_FAVOURITE_BASE)return 2;
    slot_frame=(uint16_t*)pReadCache;f_mkdir("/SLOTADV");f_mkdir("/GBASYS");f_mkdir("/GBASYS/SLOT");f_mkdir("/SYSTEM");f_mkdir(SLOT_DIR);
    slot_animations=0;slot_addon=1;slot_wrap=1;slot_remember=1;slot_theme=0;slot_skeuo=1;slot_show_titles=1;

    /* A flat library behaves as before: one unnamed shelf, no label. */
    make("/Games/GBA/Loose.gba");slot_platform=0;Slot_Scan();
    CHECK(slot_shelf_total==1 && slot_count==1 && !slot_label[0]);
    CHECK(!Slot_ChangeFolder(1));
    events(0,KEY_B,0,0,0);Slot_CartBack();CHECK(!slot_version_count || slot_version_count==1);

    make("/Games/GBA/Backups/Advance Wars/Advance Wars.gba");
    make(DOZER "/Drill Dozer.gba");
    make(DOZER "/Wii U eShop/Drill Dozer [Wii U eShop].gba");
    make(DOZER "/English Translation/Drill Dozer [English Translation].gba");
    make(DOZER "/No Rom Here/readme.txt");
    make("/Games/GBA/Backups-Demos/A Very Long Demo Name That Will Certainly Need To Scroll Across/A Very Long Demo Name That Will Certainly Need To Scroll Across.gba");
    f_mkdir("/Games/GBA/Nothing");

    Slot_Scan();
    CHECK(slot_shelf_total==3);CHECK(!slot_shelf_names[0][0]);
    CHECK(!strcmp(slot_shelf_names[1],"Backups") && !strcmp(slot_shelf_names[2],"Backups-Demos"));
    CHECK(slot_count==1 && !strcmp(slot_label,"GBA"));
    /* With one system, round from its first folder to its last. */
    CHECK(Slot_ChangeFolder(-1));CHECK(slot_shelf[0]==2 && Slot_ChangeFolder(1));CHECK(slot_shelf[0]==0);
    CHECK(Slot_ChangeFolder(1));CHECK(slot_count==2 && !strcmp(slot_label,"GBA - Backups"));
    CHECK(!strcmp(pFilename_buffer[1].filename,"Drill Dozer.gba"));
    slot_index[0]=1;Slot_ReadTitle();CHECK(!strcmp(slot_title,"Drill Dozer"));
    Slot_DrawShelf(1,0,0,0);shot("pro-shelf",slot_frame);
    Slot_ListVersions(1);CHECK(slot_version_count==3);
    CHECK(!strcmp(slot_version_names[1],"English Translation") && !strcmp(slot_version_names[2],"Wii U eShop"));
    Slot_ListVersions(0);CHECK(slot_version_count==1);

    boots=mock_boots;Slot_Play();CHECK(mock_boots==boots+1);
    CHECK(!strcmp(mock_launched,DOZER "/Drill Dozer.gba"));shot("pro-loading",loading_frame);
    pick(KEY_RIGHT,KEY_A);CHECK(!strcmp(mock_launched,DOZER "/English Translation/Drill Dozer [English Translation].gba"));
    shot("pro-loading-version",loading_frame);
    pick(KEY_LEFT,KEY_A);CHECK(!strcmp(mock_launched,DOZER "/Wii U eShop/Drill Dozer [Wii U eShop].gba"));
    boots=mock_boots;Slot_Play();CHECK(!strcmp(mock_launched,DOZER "/Drill Dozer.gba")); /* A is the original again */
    pick(KEY_RIGHT,KEY_UP);CHECK(mock_boots==boots+1); /* Up leaves without launching */
    events(0,0,0,0,0);mock_keys[100]=KEY_B;Slot_VersionMenu(1);shot("pro-back",slot_frame);

    /* Animated, as on the cart: nothing from the B screen may stay at the top. */
    {static uint16_t still[240*160];slot_animations=1;Slot_Scan();Slot_DrawShelf(1,0,0,0);Slot_Present();
    pick(KEY_RIGHT,KEY_A);memcpy(still,loading_frame,sizeof(still));shot("pro-loading-anim",still);
    Slot_Background();Slot_Chrome(0,0,0,0,0);CHECK(!memcmp(still,slot_frame,240*16*2));
    slot_animations=0;Slot_Scan();}
    /* Folder and position survive a restart; a return from a version finds its cart. */
    slot_config_dirty=1;CHECK(Slot_SaveConfig());slot_shelf[0]=0;slot_index[0]=0;Slot_ReadConfig();
    CHECK(slot_shelf[0]==1 && slot_index[0]==1);
    slot_shelf[0]=0;slot_index[0]=0;returned(DOZER "/Wii U eShop/Drill Dozer [Wii U eShop].gba");
    Slot_Scan();CHECK(slot_shelf[0]==1 && Slot_SelectReturnCart());CHECK(slot_index[0]==1);slot_return_pending=0;
    slot_shelf[0]=0;slot_index[0]=0;returned("/Games/GBA/Loose.gba");
    Slot_Scan();CHECK(slot_shelf[0]==0 && Slot_SelectReturnCart());slot_return_pending=0;

    /* Favourites: a game in a folder keeps its versions. */
    slot_shelf[0]=1;slot_index[0]=1;Slot_Scan();
    CHECK(!strcmp(Slot_ToggleFavourite(1,&removed),"Added to favourites"));
    slot_platform=SLOT_FAVOURITES;slot_index[SLOT_FAVOURITES]=0;slot_favourite_list_valid=0;Slot_Scan();
    CHECK(slot_count==1 && !strcmp(slot_label,"Favourites"));
    CHECK(!Slot_ChangeFolder(1));
    Slot_ReadTitle();boots=mock_boots;Slot_Play();CHECK(mock_boots==boots+1 && !strcmp(mock_launched,DOZER "/Drill Dozer.gba"));
    pick(KEY_RIGHT,KEY_A);CHECK(!strcmp(mock_launched,DOZER "/English Translation/Drill Dozer [English Translation].gba"));
    returned(DOZER "/English Translation/Drill Dozer [English Translation].gba");
    CHECK(Slot_SelectReturnCart());slot_return_pending=0;
    CHECK(!strcmp(Slot_ToggleFavourite(0,&removed),"Removed from favourites") && removed);

    /* Skipping empty systems must not leave another system's folder list behind. */
    slot_platform=0;slot_shelf[0]=1;slot_index[0]=1;Slot_Scan();
    CHECK(!Slot_ChangeShelf(1) || slot_platform!=0);
    slot_platform=0;Slot_Scan();CHECK(Slot_ChangeFolder(1));CHECK(!strcmp(slot_label,"GBA - Backups-Demos"));

    /* A long title scrolls; a folder with no game of its own name is refused. */
    CHECK(slot_count==1);Slot_DrawShelf(0,0,0,0);shot("pro-long-start",slot_frame);CHECK(Slot_TitleOverflow()>0);
    slot_vblanks=slot_title_start+SLOT_TITLE_PAUSE+2*Slot_TitleOverflow()+5;CHECK(Slot_TitleScroll()==Slot_TitleOverflow());
    Slot_DrawTitle();shot("pro-long-end",slot_frame);
    make("/Games/GBA/Backups/Broken/other.gba");
    slot_shelf[0]=1;slot_index[0]=1;Slot_Scan();CHECK(!strcmp(pFilename_buffer[1].filename,"Broken.gba"));
    boots=mock_boots;mock_waits=0;Slot_Play();CHECK(mock_boots==boots && mock_waits==1);

    /* A saved start shelf reads back, and the settings file stays valid. */
    slot_platform=0;slot_shelf[0]=1;Slot_Scan();slot_start=0;Slot_ToggleStart();
    slot_config_dirty=1;CHECK(Slot_SaveConfig());slot_start=0;slot_start_folder=0;slot_shelf[0]=0;
    CHECK(Slot_ReadConfigFile(SLOT_CONFIG));CHECK(slot_start==1);
    Slot_ApplyStart();CHECK(slot_platform==0 && slot_shelf[0]==1);slot_start=0;
    /* No rumble motor on the Pro: an amber cross. It has the sensors, so none there. */
    {
        uint16_t icon[11*10];
        Slot_Symbol(icon,11,SLOT_RUMBLE);CHECK(icon[0]==SLOT_RGB(255,160,0));
        Slot_Symbol(icon,11,SLOT_SOLAR);
#ifdef SLOT_X5 /* the X5 has no sensors: a red cross */
        CHECK(icon[0]==SLOT_RGB(220,20,30));
#else
        CHECK(icon[0]!=SLOT_RGB(220,20,30) && icon[0]!=SLOT_RGB(255,160,0));
#endif
    }
    printf("Pro shelf tests: %u checks, %u failed\n",checks,failed);
    return failed?1:0;
}
