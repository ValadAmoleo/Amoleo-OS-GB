/* Stock v26.1026 ROM configuration adapter. Called with the stock CRT live.
   These operations touch romcfg.dat and slot preferences, never game saves. */
#ifndef SLOT_ED_PREPARE
#define SLOT_ED_PREPARE ((PrepareRom)0x02003071)
#define SLOT_ED_START ((StartRom)0x02003275)
#define SLOT_ED_SAVE_CONFIG ((unsigned(*)(const void*,const char*))0x02009f1d)
#endif
#include "file_move.h"
static u8 *native_game_path(const char *path)
{return (u8*)(path+(*path=='/'));}
static unsigned native_game_read(const char *path,void *data,unsigned size)
{
    unsigned result=ed_fs_file_open(native_game_path(path),FA_READ);
    if(result)return 0;
    result=ed_fs_file_available()!=size || ed_fs_file_read(data,size);
    if(ed_fs_file_close())result=1;
    return !result;
}
static unsigned native_game_exists(const char *path)
{return !ed_fs_file_test(native_game_path(path));}
static unsigned native_game_move(const char *from,const char *to)
{
    return SlotEd_MoveFile(native_game_path(from),native_game_path(to));
}
static unsigned native_game_commit(SlotGameOptions *game)
{
    char path[96],temp[100],backup[100];unsigned result,exists;
    SlotGameOptions previous;
    Slot_GameSeal(game);if(!Slot_GameValid(game))return 1;
    Slot_GameFile(game,path,sizeof(path));
    strcpy(temp,path);strcat(temp,".tmp");strcpy(backup,path);strcat(backup,".bak");
    exists=native_game_exists(path);
    if(exists && native_game_read(path,&previous,sizeof(previous)) && Slot_GameValid(&previous)){
        if(strcmp(previous.path,game->path))return 1;
    }else if(exists || native_game_exists(backup)){
        /* Recover before replacing any backup. In particular, a partial
           primary must never be promoted over the last complete record. */
        if(!native_game_read(backup,&previous,sizeof(previous)) || !Slot_GameValid(&previous) ||
           strcmp(previous.path,game->path))return 1;
        if(exists && ed_fs_file_del(native_game_path(path)))return 1;
        if(native_game_move(backup,path))return 1;
        exists=1;
    }
    /* A pending choice was already saved by the frontend; leave it pending
       if a card write fails, so the next launch retries safely. */
    result=ed_fs_file_open(native_game_path(temp),FA_WRITE|FA_CREATE_ALWAYS);
    if(result)return result;
    result=ed_fs_file_write(game,sizeof(*game));if(ed_fs_file_close())result=1;
    if(result){ed_fs_file_del(native_game_path(temp));return result;}
    if(exists){
        if(native_game_exists(backup) && ed_fs_file_del(native_game_path(backup)))return 1;
        if(native_game_move(path,backup))return 1;
    }
    result=native_game_move(temp,path);
    if(result){if(exists)native_game_move(backup,path);return result;}
    if(exists)ed_fs_file_del(native_game_path(backup));
    return 0;
}
static unsigned native_game_launch(const SlotEdMailbox *mailbox)
{
    SlotGameOptions game;char normalized[256],path[320],backup[328];
    unsigned char old[8],saved[8];unsigned valid,pending,had_old=0,result,mode=0;
    volatile u8 *context;unsigned zero=0;
    memcpy(&game,(const void*)SLOT_ED_GAME_ADDRESS,sizeof(game));
    valid=!mailbox->platform && Slot_GameValid(&game) &&
        Slot_GamePath(mailbox->path,normalized) && !strcmp(game.path,normalized);
    ed_fci_wr(SLOT_ED_GAME_FCI,&zero,sizeof(zero));
    pending=valid && game.save_choice!=SLOT_GAME_NATIVE && game.save_stamp==SLOT_GAME_PENDING;
    if(valid && game.features==2)mode=SLOT_ED_NATIVE_SAFE;
    if(pending){
        if(!Slot_ProConfigPath(mailbox->path,path,sizeof(path)))return 1;
        strcpy(backup,path);strcat(backup,".slotbak");
        /* Recover an interrupted Auto operation before consulting the stock loader. */
        if((!native_game_read(path,saved,8) || !Slot_ProConfigValid(saved)) && native_game_exists(backup)){
            if(native_game_exists(path) && ed_fs_file_del(native_game_path(path)))return 1;
            if(native_game_move(backup,path))return 1;
        }
        had_old=native_game_read(path,old,8) && Slot_ProConfigValid(old);
        if(had_old){
            if(native_game_exists(backup) && ed_fs_file_del(native_game_path(backup)))return 1;
            if(ed_fs_file_copy(native_game_path(path),native_game_path(backup),FA_WRITE|FA_CREATE_NEW))return 1;
            if(!game.save_choice && ed_fs_file_del(native_game_path(path)))return 1;
        }
    }
    result=SLOT_ED_PREPARE(mailbox->path,1);
    if(result){
        if(pending && !game.save_choice && had_old)native_game_move(backup,path);
        return result;
    }
    context=*(volatile u8 *volatile*)0x03000078;
    if((unsigned)context<0x03000000 || (unsigned)context>0x030038c8-0x22f)return 1;
    if(mailbox->platform){
        if(!context[0x22e])return 1; /* A native GB/GBC EDAPP must have been selected. */
        context[0x21a]&=~0x10; /* Existing emulator Tilt-off guard. */
    }
    if(pending){
        unsigned automatic=context[0x21a];
        if(game.save_choice)context[0x21a]=(automatic&~7u)|(game.save_choice==5?0:game.save_choice);
        else if(had_old)context[0x21a]=(automatic&7u)|(old[1]&~7u);
        /* Keep RTC/sensor flags intact. Auto uses stock database detection;
           save a native override only if other manually selected flags need it. */
        if(game.save_choice || context[0x21a]!=automatic){
            result=SLOT_ED_SAVE_CONFIG((const void*)(context+0x200),mailbox->path);
            if(result){
                ed_fs_file_close();ed_fs_file_del(native_game_path(path));
                if(had_old)native_game_move(backup,path);
                return result;
            }
        }
        if(native_game_exists(backup))ed_fs_file_del(native_game_path(backup));
        game.save_stamp=native_game_read(path,saved,8) && Slot_ProConfigValid(saved)?Slot_GameHash(saved,8):0;
        /* A failure leaves the previous pending record, without losing the
           native configuration that has just been written successfully. */
        result=native_game_commit(&game);if(result)return result;
    }
    if(mode==SLOT_ED_NATIVE_NORMAL)native_hotkeys(0);
    return SLOT_ED_START(mode);
}
