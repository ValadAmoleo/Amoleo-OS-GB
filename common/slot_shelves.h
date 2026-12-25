#ifndef SLOT_SHELVES_H
#define SLOT_SHELVES_H
/* Folder shelves and versions. A shelf is a folder of
   Games/<system> that holds games. ROMs left directly in Games/<system> are the
   unnamed first shelf. Inside a shelf folder, a sub-folder is one game:
   <Game>/<Game>.<ext>, and <Game>/<Version>/<rom> for other versions. */
#define SLOT_SHELVES 16
#define SLOT_SHELF_NAME 64
#define SLOT_VERSIONS 16
#define SLOT_FOLDER_ENTRY 0xFFFFFFFFu
static char slot_shelf_names[SLOT_SHELVES][SLOT_SHELF_NAME] EWRAM_BSS;
static unsigned slot_shelf_total,slot_shelf[3];
static unsigned short slot_shelf_index[3][SLOT_SHELVES] EWRAM_BSS;
static char slot_folder[MAX_path_len] EWRAM_BSS;
static char slot_version_names[SLOT_VERSIONS][SLOT_SHELF_NAME] EWRAM_BSS;
static char slot_version_files[SLOT_VERSIONS][100] EWRAM_BSS;
static unsigned slot_version_count,slot_launch_version;
static char slot_boot_path[MAX_path_len] EWRAM_BSS; /* the file being launched */
static DIR slot_subdir EWRAM_BSS;
static FILINFO slot_subinfo EWRAM_BSS;

static FRESULT Slot_OpenShelfDirectory(void)
{
    const char *patterns[3]={"/Games/%s","/ROMS/%s","/%s"}; unsigned n;
    FRESULT first=FR_NO_PATH;
    for(n=0;n<3;n++) {
        FRESULT result;
        snprintf(slot_library[slot_platform],MAX_path_len,patterns[n],slot_platform_names[slot_platform]);
        result=f_opendir(&dir,slot_library[slot_platform]);
        if(result==FR_OK)return result;
        if(!n)first=result;
    }
    snprintf(slot_library[slot_platform],MAX_path_len,"/Games/%s",slot_platform_names[slot_platform]);
    return first;
}

static unsigned Slot_Hidden(const FILINFO *info)
{return (info->fattrib&(AM_HID|AM_SYS)) || info->fname[0]=='.';}
static unsigned Slot_IsRom(const char *name,unsigned platform)
{return Slot_ROMPlatform(name)==(int)platform;}
static unsigned Slot_HasGames(const char *path)
{
    unsigned found=0;
    if(f_opendir(&slot_subdir,path)!=FR_OK)return 0;
    while(!found && f_readdir(&slot_subdir,&slot_subinfo)==FR_OK && slot_subinfo.fname[0])
        if(!Slot_Hidden(&slot_subinfo) &&
           ((slot_subinfo.fattrib&AM_DIR) || Slot_IsRom(slot_subinfo.fname,slot_platform)))found=1;
    f_closedir(&slot_subdir);return found;
}
static FRESULT Slot_ListShelves(void)
{
    FRESULT result;unsigned loose=0,i;
    slot_shelf_total=0;
    result=Slot_OpenShelfDirectory();
    if(result!=FR_OK)return result;
    while((result=f_readdir(&dir,&fileinfo))==FR_OK && fileinfo.fname[0]) {
        Slot_BusyTick();
        if(Slot_Hidden(&fileinfo))continue;
        if(!(fileinfo.fattrib&AM_DIR)){if(Slot_IsRom(fileinfo.fname,slot_platform))loose=1;continue;}
        if(strlen(fileinfo.fname)>=SLOT_SHELF_NAME || slot_shelf_total>=SLOT_SHELVES-1)continue;
        snprintf(slot_path,sizeof(slot_path),"%s/%s",slot_library[slot_platform],fileinfo.fname);
        if(!Slot_HasGames(slot_path))continue;
        for(i=slot_shelf_total;i && strcasecmp(slot_shelf_names[i-1],fileinfo.fname)>0;i--)
            memcpy(slot_shelf_names[i],slot_shelf_names[i-1],SLOT_SHELF_NAME);
        snprintf(slot_shelf_names[i],SLOT_SHELF_NAME,"%s",fileinfo.fname);slot_shelf_total++;
    }
    f_closedir(&dir);
    if(loose) {
        memmove(slot_shelf_names[1],slot_shelf_names[0],slot_shelf_total*SLOT_SHELF_NAME);
        slot_shelf_names[0][0]=0;slot_shelf_total++;
    }
    return result;
}
/* The folder the current shelf reads, and the name drawn at the top. */
static void Slot_SetFolder(void)
{
    slot_label[0]=0;
    if(slot_platform==SLOT_FAVOURITES){strcpy(slot_label,"Favourites");return;}
    snprintf(slot_folder,sizeof(slot_folder),"%s",slot_library[slot_platform]);
    if(!slot_shelf_total)return;
    if(slot_shelf[slot_platform]>=slot_shelf_total)slot_shelf[slot_platform]=0;
    const char *shelf=slot_shelf_names[slot_shelf[slot_platform]];
    if(shelf[0]) {
        snprintf(slot_folder,sizeof(slot_folder),"%s/%s",slot_library[slot_platform],shelf);
        snprintf(slot_label,sizeof(slot_label),"%s - %s",slot_platform_names[slot_platform],shelf);
    } else if(slot_shelf_total>1)snprintf(slot_label,sizeof(slot_label),"%s",slot_platform_names[slot_platform]);
    if(strlen(slot_label)>38)strcpy(slot_label+35,"...");
}
/* Is path inside folder? */
static unsigned Slot_Within(const char *path,const char *folder)
{
    size_t length=strlen(folder);
    return !strncasecmp(path,folder,length) && path[length]=='/';
}
#if CART_RETURN_HAS_PATH
/* After a game: open the folder it was launched from, remembered or not. */
static void Slot_ReturnShelf(void)
{
    unsigned i;
    for(i=0;i<slot_shelf_total;i++) {
        if(!slot_shelf_names[i][0])continue;
        snprintf(slot_path,sizeof(slot_path),"%s/%s",slot_library[slot_platform],slot_shelf_names[i]);
        if(Slot_Within(slot_return_path,slot_path)){slot_shelf[slot_platform]=i;return;}
    }
}
#endif
/* The folder holding this cart's versions; 0 if the cart is a plain file. */
static unsigned Slot_GameFolder(unsigned index,char *out)
{
    char stem[100];
    Slot_Stem(index,stem,sizeof(stem));
    if(slot_platform==SLOT_FAVOURITES) {
        char *slash,*name;
        snprintf(out,MAX_path_len,"%s",Slot_FavouriteAt(index)->path);
        slash=strrchr(out,'/');if(!slash)return 0;
        *slash=0;name=strrchr(out,'/');
        return name && !strcasecmp(name+1,stem);
    }
    if(pFilename_buffer[index].filesize!=SLOT_FOLDER_ENTRY)return 0;
    return snprintf(out,MAX_path_len,"%s/%s",slot_folder,stem)<MAX_path_len;
}
/* Version 0 is the game itself. */
static void Slot_ListVersions(unsigned index)
{
    char path[MAX_path_len];unsigned i,platform=Slot_GamePlatform(index);
    slot_version_count=1;snprintf(slot_version_names[0],SLOT_SHELF_NAME,"Original");
    if(!Slot_GameFolder(index,path))return;
    if(f_opendir(&dir,path)!=FR_OK)return;
    while(slot_version_count<SLOT_VERSIONS && f_readdir(&dir,&fileinfo)==FR_OK && fileinfo.fname[0]) {
        char best[100];
        if(Slot_Hidden(&fileinfo) || !(fileinfo.fattrib&AM_DIR) || strlen(fileinfo.fname)>=SLOT_SHELF_NAME)continue;
        snprintf(slot_path,sizeof(slot_path),"%s/%s",path,fileinfo.fname);
        if(f_opendir(&slot_subdir,slot_path)!=FR_OK)continue;
        best[0]=0;
        while(f_readdir(&slot_subdir,&slot_subinfo)==FR_OK && slot_subinfo.fname[0])
            if(!(slot_subinfo.fattrib&AM_DIR) && !Slot_Hidden(&slot_subinfo) && Slot_IsRom(slot_subinfo.fname,platform) &&
               strlen(slot_subinfo.fname)<sizeof(best) && (!best[0] || strcasecmp(slot_subinfo.fname,best)<0))
                snprintf(best,sizeof(best),"%s",slot_subinfo.fname);
        f_closedir(&slot_subdir);
        if(!best[0])continue;
        for(i=slot_version_count;i>1 && strcasecmp(slot_version_names[i-1],fileinfo.fname)>0;i--) {
            memcpy(slot_version_names[i],slot_version_names[i-1],SLOT_SHELF_NAME);
            memcpy(slot_version_files[i],slot_version_files[i-1],100);
        }
        snprintf(slot_version_names[i],SLOT_SHELF_NAME,"%s",fileinfo.fname);
        snprintf(slot_version_files[i],100,"%s",best);slot_version_count++;
    }
    f_closedir(&dir);
}
/* The full path of one version of a cart (MAX_path_len bytes). 0 if it is
   missing or too long to pass to the loader. */
static unsigned Slot_Target(unsigned index,unsigned version,char *path)
{
    char game[MAX_path_len];
    unsigned folder=Slot_GameFolder(index,game);
    int length;
    if(folder && version && version<slot_version_count)
        length=snprintf(path,MAX_path_len,"%s/%s/%s",game,slot_version_names[version],slot_version_files[version]);
    else if(slot_platform==SLOT_FAVOURITES)
        length=snprintf(path,MAX_path_len,"%s",Slot_FavouriteAt(index)->path);
    else length=snprintf(path,MAX_path_len,"%s/%s",folder?game:slot_folder,Slot_GameFilename(index));
    if(length<0 || length>=MAX_path_len)return 0;
    return !folder || f_stat(path,0)==FR_OK;
}
static unsigned Slot_FavouritePath(unsigned index,char *path){return Slot_Target(index,0,path);}
#endif
