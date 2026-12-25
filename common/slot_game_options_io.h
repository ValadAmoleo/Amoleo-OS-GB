#ifndef SLOT_GAME_OPTIONS_IO_H
#define SLOT_GAME_OPTIONS_IO_H
#include "slot_game_options.h"
static unsigned Slot_GameReadBytes(const char *path,void *data,unsigned size)
{
    FIL file;UINT got;unsigned ok;
    if(f_open(&file,path,FA_READ)!=FR_OK)return 0;
    ok=f_size(&file)==size && f_read(&file,data,size,&got)==FR_OK && got==size;
    if(f_close(&file)!=FR_OK)ok=0;
    return ok;
}
/* Keep the previous complete record until the replacement is closed. */
static unsigned Slot_GameWriteBytes(const char *path,const void *data,unsigned size)
{
    FIL file;UINT written;char temp[336],backup[336];unsigned ok,had_old;
    if(strlen(path)>320)return 0;
    snprintf(temp,sizeof(temp),"%s.tmp",path);snprintf(backup,sizeof(backup),"%s.bak",path);
    had_old=f_stat(path,0)==FR_OK;
    if(!had_old && f_stat(backup,0)==FR_OK){if(f_rename(backup,path)!=FR_OK)return 0;had_old=1;}
    if(f_open(&file,temp,FA_WRITE|FA_CREATE_ALWAYS)!=FR_OK)return 0;
    ok=f_write(&file,data,size,&written)==FR_OK && written==size;
    if(f_close(&file)!=FR_OK)ok=0;
    if(!ok){f_unlink(temp);return 0;}
    if(had_old){
        if(f_stat(backup,0)==FR_OK && f_unlink(backup)!=FR_OK){f_unlink(temp);return 0;}
        if(f_rename(path,backup)!=FR_OK){f_unlink(temp);return 0;}
    }
    if(f_rename(temp,path)!=FR_OK){if(had_old)f_rename(backup,path);f_unlink(temp);return 0;}
    if(had_old)f_unlink(backup);
    return 1;
}
static void Slot_GameUnmark(SlotGameOptions *game)
{
    if(strlen(game->path)<SLOT_GAME_MARK && game->path[SLOT_GAME_MARK]){
        game->features=0;game->path[SLOT_GAME_MARK]=0;Slot_GameSeal(game);
    }
}
/* 1 valid/default, 0 damaged, unreadable, or a path collision. */
static unsigned Slot_GameLoad(const char *path,SlotGameOptions *game)
{
    SlotGameOptions loaded;char file[96],backup[100];
    Slot_GameDefaults(game,path);if(!game->path[1])return 0;
    Slot_GameFile(game,file,sizeof(file));snprintf(backup,sizeof(backup),"%s.bak",file);
    if(Slot_GameReadBytes(file,&loaded,sizeof(loaded)) && Slot_GameValid(&loaded)){
        if(strcmp(loaded.path,game->path))return 0;
        *game=loaded;Slot_GameUnmark(game);return 1;
    }
    if(Slot_GameReadBytes(backup,&loaded,sizeof(loaded)) && Slot_GameValid(&loaded)){
        if(strcmp(loaded.path,game->path))return 0;
        *game=loaded;Slot_GameUnmark(game);return 1;
    }
    {unsigned a=f_stat(file,0),b=f_stat(backup,0);
     return (a==FR_NO_FILE || a==FR_NO_PATH) && (b==FR_NO_FILE || b==FR_NO_PATH);}
}
static unsigned Slot_GameSave(SlotGameOptions *game)
{
    char file[96],backup[100];SlotGameOptions existing,disk;
    if(!Slot_GameLoad(game->path,&existing))return 0;
    Slot_GameSeal(game);if(!Slot_GameValid(game))return 0;
    f_mkdir("/SYSTEM");f_mkdir("/SYSTEM/SLOT");f_mkdir("/SYSTEM/SLOT/GAMES");
    Slot_GameFile(game,file,sizeof(file));snprintf(backup,sizeof(backup),"%s.bak",file);
    if((!Slot_GameReadBytes(file,&disk,sizeof(disk)) || !Slot_GameValid(&disk)) &&
       Slot_GameReadBytes(backup,&disk,sizeof(disk)) && Slot_GameValid(&disk)){
        if(f_stat(file,0)==FR_OK && f_unlink(file)!=FR_OK)return 0;
        if(f_rename(backup,file)!=FR_OK)return 0;
    }
    return Slot_GameWriteBytes(file,game,sizeof(*game));
}
#if CART_SAVE_IN_OPTIONS
static unsigned Slot_GameNativeType(const SlotGameOptions *game,unsigned *stamp)
{
    char path[320];unsigned char data[8];*stamp=0;
    if(!Slot_ProConfigPath(game->path,path,sizeof(path)) || !Slot_GameReadBytes(path,data,8) || !Slot_ProConfigValid(data))return 0;
    *stamp=Slot_GameHash(data,8);return (data[1]&7)?data[1]&7:5;
}
static unsigned Slot_GameSaveType(const SlotGameOptions *game)
{
    unsigned stamp,type=Slot_GameNativeType(game,&stamp);
    if(game->save_choice!=SLOT_GAME_NATIVE && (game->save_stamp==SLOT_GAME_PENDING || game->save_stamp==stamp))return game->save_choice;
    return type;
}
#else
static unsigned Slot_GameMdePath(const char *rom,char *out,unsigned size)
{
    char name[256];char *dot;const char *base=strrchr(rom,'/');int n;
    snprintf(name,sizeof(name),"%s",base?base+1:rom);dot=strrchr(name,'.');if(dot)*dot=0;
    n=snprintf(out,size,"/SYSTEM/SAVER/%s.mde",name);return n>0 && (unsigned)n<size;
}
static unsigned Slot_GameSaveType(const SlotGameOptions *game)
{
    unsigned char data[16];char path[300],backup[304];
    if(!Slot_GameMdePath(game->path,path,sizeof(path)))return 0;
    if(Slot_GameReadBytes(path,data,16) && data[0]<=5)return data[0];
    snprintf(backup,sizeof(backup),"%s.bak",path);
    if(Slot_GameReadBytes(backup,data,16) && data[0]<=5)return data[0];
    return 0;
}
static unsigned Slot_GamePrepareSave(const SlotGameOptions *game)
{
    unsigned char data[16];char path[300],backup[304];unsigned a,b;
    if(!Slot_GameMdePath(game->path,path,sizeof(path)))return 0;
    if(Slot_GameReadBytes(path,data,16) && data[0]<=5)return 1;
    snprintf(backup,sizeof(backup),"%s.bak",path);
    if(Slot_GameReadBytes(backup,data,16) && data[0]<=5){
        if(f_stat(path,0)==FR_OK && f_unlink(path)!=FR_OK)return 0;
        return f_rename(backup,path)==FR_OK;
    }
    a=f_stat(path,0);b=f_stat(backup,0);
    return (a==FR_NO_FILE || a==FR_NO_PATH) && (b==FR_NO_FILE || b==FR_NO_PATH);
}
static unsigned Slot_GameSetSaveType(const SlotGameOptions *game,unsigned choice)
{
    unsigned char data[16]={0};char path[300];data[0]=choice;
    f_mkdir("/SYSTEM");f_mkdir("/SYSTEM/SAVER");
    return choice<=5 && Slot_GameMdePath(game->path,path,sizeof(path)) && Slot_GameWriteBytes(path,data,sizeof(data));
}
#endif
#endif
