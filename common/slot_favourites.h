#ifndef SLOT_FAVOURITES_H
#define SLOT_FAVOURITES_H

/* Import DS Style's absolute ROM paths. Keep edits separate so an older
   DS Style kernel cannot truncate the larger list when saving its own. */
#define SLOT_FAVOURITE_FILE SLOT_DIR "/FAVOURITES.TXT"
#define SLOT_FAVOURITE_TEMP SLOT_DIR "/FAVOURITES.TMP"
#define SLOT_FAVOURITE_BACKUP SLOT_DIR "/FAVOURITES.BAK"
#ifndef SLOT_FAVOURITE_BASE
#define SLOT_FAVOURITE_BASE 0x08600000
#endif
#define SLOT_FAVOURITE_CAPACITY (MAX_files*SLOT_FAVOURITES)
typedef struct {
    unsigned size;
    unsigned char platform,name_offset,stem_length;
    char path[MAX_path_len];
} SlotFavourite;
#define SLOT_FAVOURITE_ROWS ((SlotFavourite*)SLOT_FAVOURITE_BASE)
_Static_assert(SLOT_FAVOURITE_BASE+SLOT_FAVOURITE_CAPACITY*sizeof(SlotFavourite)<=SLOT_CACHE_BASE,"Favourites overlap artwork");
static unsigned slot_favourite_list_valid,slot_favourite_count,slot_favourite_warning;
static uint16_t slot_favourite_order[SLOT_FAVOURITE_CAPACITY] EWRAM_BSS;

static const SlotFavourite *Slot_FavouriteAt(unsigned index)
{
    return &SLOT_FAVOURITE_ROWS[slot_favourite_order[index]];
}

static int Slot_CompareFavourites(const void *left,const void *right)
{
    const SlotFavourite *a=&SLOT_FAVOURITE_ROWS[*(const uint16_t*)left];
    const SlotFavourite *b=&SLOT_FAVOURITE_ROWS[*(const uint16_t*)right];
    unsigned length=a->stem_length<b->stem_length?a->stem_length:b->stem_length;
    int order=strncasecmp(a->path+a->name_offset,b->path+b->name_offset,length);
    if(order)return order;
    if(a->stem_length!=b->stem_length)return (int)a->stem_length-b->stem_length;
    return strcasecmp(a->path,b->path);
}

static unsigned Slot_FileMissing(FRESULT result)
{
    return result==FR_NO_FILE || result==FR_NO_PATH;
}

static unsigned Slot_CommitSnapshot(const char *path,const char *temp,const char *backup)
{
    FRESULT result=f_stat(path,0);
    if(result==FR_OK) {
        result=f_unlink(backup);
        if(result!=FR_OK && !Slot_FileMissing(result))return 0;
        if(f_rename(path,backup)!=FR_OK)return 0;
        if(f_rename(temp,path)==FR_OK)return 1;
        f_rename(backup,path);
        return 0;
    }
    return Slot_FileMissing(result) && f_rename(temp,path)==FR_OK;
}

static FRESULT Slot_OpenFavourites(FIL *file)
{
    FRESULT result=f_open(file,SLOT_FAVOURITE_FILE,FA_READ);
    if(Slot_FileMissing(result))result=f_open(file,SLOT_FAVOURITE_BACKUP,FA_READ);
    if(Slot_FileMissing(result))result=f_open(file,"/SYSTEM/FAVOURITES.TXT",FA_READ);
    return result;
}

static unsigned Slot_GamePlatform(unsigned index)
{
    return slot_platform==SLOT_FAVOURITES ? Slot_FavouriteAt(index)->platform : slot_platform;
}

static const char *Slot_GameFilename(unsigned index)
{
    if(slot_platform!=SLOT_FAVOURITES)return pFilename_buffer[index].filename;
    const SlotFavourite *favourite=Slot_FavouriteAt(index);
    return favourite->path+favourite->name_offset;
}

static int Slot_ROMPlatform(const char *name)
{
    const char *extension=strrchr(name,'.');
    if(!extension || name[0]=='.')return -1;
    if(!strcasecmp(extension,".gba") || !strcasecmp(extension,".agb"))return 0;
    if(!strcasecmp(extension,".gb"))return 1;
    if(!strcasecmp(extension,".gbc"))return 2;
    return -1;
}

static unsigned Slot_ScanFavourites(void)
{
    unsigned count=0,buffered=0;
    SlotFavourite *batch=(SlotFavourite*)pReadCache;
    char path[MAX_path_len+2];
    SlotFavourite favourite={0};
    FRESULT result;
    if(slot_favourite_list_valid){
        slot_warning=slot_favourite_warning;
        return slot_favourite_count;
    }
    result=Slot_OpenFavourites(&gfile);
    if(result!=FR_OK) {
        slot_scan_error=!Slot_FileMissing(result);
        if(!slot_scan_error){
            slot_favourite_count=slot_favourite_warning=0;
            slot_favourite_list_valid=1;
        }
        return 0;
    }
    while(f_gets(path,sizeof(path),&gfile)) {
        Slot_BusyTick();
        char *name;
        int platform;
        path[strcspn(path,"\r\n")]=0;
        if(path[0]!='/' || strlen(path)>=MAX_path_len)continue;
        name=strrchr(path,'/')+1;
        platform=Slot_ROMPlatform(name);
        if(platform<0 || strlen(name)>=sizeof(pFilename_temp.filename))continue;
        if(f_stat(path,&fileinfo)!=FR_OK || (fileinfo.fattrib&(AM_DIR|AM_HID|AM_SYS)))continue;
        if(count>=SLOT_FAVOURITE_CAPACITY){slot_warning=1;break;}
        favourite.size=fileinfo.fsize;
        favourite.platform=platform;
        favourite.name_offset=name-path;
        favourite.stem_length=strrchr(name,'.')-name;
        strcpy(favourite.path,path);
        slot_favourite_order[count]=count;
        memcpy(&batch[buffered++],&favourite,sizeof(favourite));count++;
        if(buffered==64){
            dmaCopy(batch,&SLOT_FAVOURITE_ROWS[count-buffered],buffered*sizeof(favourite));buffered=0;
        }
    }
    if(f_error(&gfile))slot_scan_error=1;
    if(f_close(&gfile)!=FR_OK)slot_scan_error=1;
    if(buffered)dmaCopy(batch,&SLOT_FAVOURITE_ROWS[count-buffered],buffered*sizeof(favourite));
    if(count>1){
        unsigned i,unique=1;
        qsort(slot_favourite_order,count,sizeof(*slot_favourite_order),Slot_CompareFavourites);
        for(i=1;i<count;i++)if(strcasecmp(Slot_FavouriteAt(i)->path,Slot_FavouriteAt(unique-1)->path))
            slot_favourite_order[unique++]=slot_favourite_order[i];
        count=unique;
    }
    if(!slot_scan_error){
        slot_favourite_count=count;
        slot_favourite_warning=slot_warning;
        slot_favourite_list_valid=1;
    }
    return count;
}

static unsigned Slot_WriteFavouriteLine(FIL *file,const char *line)
{
    UINT written,length=strlen(line);
    return f_write(file,line,length,&written)==FR_OK && written==length;
}

/* The file a cart stands for, in the form stored in the list. */
static unsigned Slot_FavouritePath(unsigned index,char *path);
/* Return the message to show after the card transaction has completed. */
static const char *Slot_ToggleFavourite(unsigned index,unsigned *removed)
{
    char path[MAX_path_len],line[MAX_path_len+2];
    unsigned found=0,ok=1,needs_newline=0;
    FRESULT result;
    *removed=0;
    if(slot_platform==SLOT_FAVOURITES)strcpy(path,Slot_FavouriteAt(index)->path);
    else if(!Slot_FavouritePath(index,path))
        return "Could not save favourites";
    Slot_CancelArt();
    f_mkdir("/SYSTEM");
    f_mkdir(SLOT_DIR);
    result=Slot_OpenFavourites(&gfile);
    if(result!=FR_OK && !Slot_FileMissing(result))return "Could not save favourites";
    if(f_open(&slot_art_file,SLOT_FAVOURITE_TEMP,FA_WRITE|FA_CREATE_ALWAYS)!=FR_OK){
        if(result==FR_OK)f_close(&gfile);
        return "Could not save favourites";
    }
    if(result==FR_OK){
        while(ok && f_gets(line,sizeof(line),&gfile)){
            size_t end=strcspn(line,"\r\n");
            char ending=line[end];
            line[end]=0;
            if(!strcasecmp(line,path))found=1;
            else {
                line[end]=ending;
                ok=Slot_WriteFavouriteLine(&slot_art_file,line);
                needs_newline=strchr(line,'\n')==0;
            }
        }
        if(f_error(&gfile))ok=0;
        if(f_close(&gfile)!=FR_OK)ok=0;
    }
    if(ok && !found)ok=(!needs_newline || Slot_WriteFavouriteLine(&slot_art_file,"\n")) &&
                       Slot_WriteFavouriteLine(&slot_art_file,path) &&
                       Slot_WriteFavouriteLine(&slot_art_file,"\n");
    if(f_close(&slot_art_file)!=FR_OK)ok=0;
    if(ok)ok=Slot_CommitSnapshot(SLOT_FAVOURITE_FILE,SLOT_FAVOURITE_TEMP,SLOT_FAVOURITE_BACKUP);
    if(!ok){f_unlink(SLOT_FAVOURITE_TEMP);return "Could not save favourites";}
    if(slot_platform!=SLOT_FAVOURITES || !found || slot_favourite_warning)slot_favourite_list_valid=0;
    *removed=found;
    return found?"Removed from favourites":"Added to favourites";
}
#endif
