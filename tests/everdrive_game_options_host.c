/* Exercise the production bridge's config transactions with a disposable SD. */
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <direct.h>
#ifndef _Static_assert
#define _Static_assert(c,m) typedef char game_layout_check[(c)?1:-1]
#endif
#include "bridge.h"
typedef unsigned char u8;
#define FA_READ 1
#define FA_WRITE 2
#define FA_CREATE_NEW 4
#define FA_CREATE_ALWAYS 8
static char root[1024];static FILE *file;
static unsigned checks,failed,prepare_error,save_error,write_error,auto_hw=0xb2,starts,mode,hotkeys;
static unsigned partial_copy;static char blocked_delete[100];
#define CHECK(x) do{checks++;if(!(x)){failed++;printf("FAIL %d: %s\n",__LINE__,#x);}}while(0)
static void local(const char *path,char out[1400])
{snprintf(out,1400,"%s/%s",root,path[0]=='/'?path+1:path);}
static unsigned ed_fs_file_close(void){unsigned r=file?fclose(file):0;file=0;return r?1:0;}
static unsigned ed_fs_file_open(u8 *path,u8 flags)
{
    char name[1400];ed_fs_file_close();local((char*)path,name);
    file=fopen(name,flags&FA_WRITE?"wb":"rb");return file?0:4;
}
static unsigned ed_fs_file_available(void){long n,at=ftell(file);fseek(file,0,SEEK_END);n=ftell(file);fseek(file,at,SEEK_SET);return n-at;}
static unsigned ed_fs_file_read(void *data,unsigned n){return fread(data,1,n,file)==n?0:1;}
static unsigned ed_fs_file_write(void *data,unsigned n){if(write_error)return 1;return fwrite(data,1,n,file)==n?0:1;}
static unsigned ed_fs_file_test(u8 *path){char name[1400];local((char*)path,name);return GetFileAttributesA(name)==INVALID_FILE_ATTRIBUTES?4:0;}
static unsigned ed_fs_file_del(u8 *path){char name[1400];if(blocked_delete[0] && !strcmp((char*)path,blocked_delete))return 1;
 local((char*)path,name);return remove(name)?4:0;}
static unsigned ed_fs_file_copy(u8 *from,u8 *to,unsigned flags)
{
    char a[1400],b[1400];unsigned stage=strstr((char*)from,".CFG.tmp")?2:strstr((char*)from,".CFG.bak")?4:1;
    local((char*)from,a);local((char*)to,b);
    if((partial_copy&stage) && GetFileAttributesA(a)!=INVALID_FILE_ATTRIBUTES && GetFileAttributesA(b)==INVALID_FILE_ATTRIBUTES){
        FILE *broken=fopen(b,"wb");CHECK(broken!=0);if(broken){fwrite("BAD",1,3,broken);fclose(broken);}return 1;
    }
    return CopyFileA(a,b,(flags&FA_CREATE_NEW)!=0)?0:1;
}
static void ed_fci_wr(unsigned address,void *data,unsigned length)
{memcpy((void*)(uintptr_t)(address+0x04000000u),data,length);}
static void native_hotkeys(unsigned resume){CHECK(!resume);hotkeys++;}
static void put(const char *path,const void *data,unsigned n)
{CHECK(!ed_fs_file_open((u8*)path,FA_WRITE));CHECK(fwrite(data,1,n,file)==n);CHECK(!ed_fs_file_close());}
static void config(unsigned hardware)
{
    unsigned char bytes[8]={1,0,0,0};uint32_t crc;bytes[1]=hardware;crc=Slot_GameCRC(bytes,4);memcpy(bytes+4,&crc,4);
    put("/edgba/gamedata/Probe.gba/romcfg.dat",bytes,8);
}
static unsigned prepare(const char *path,unsigned load)
{
    unsigned char bytes[8];u8 *game=(void*)0x03000100;
    CHECK(!strcmp(path,"/Games/GBA/Probe.gba") && load==1);game[0x21a]=auto_hw;
    if(!ed_fs_file_open((u8*)"/edgba/gamedata/Probe.gba/romcfg.dat",FA_READ)){
        if(ed_fs_file_available()==8 && !ed_fs_file_read(bytes,8) && Slot_ProConfigValid(bytes))game[0x21a]=bytes[1];
        ed_fs_file_close();
    }
    return prepare_error;
}
static unsigned save_config(const void *metadata,const char *path)
{
    unsigned char bytes[8]={1,0,0,0};uint32_t crc;CHECK(!strcmp(path,"/Games/GBA/Probe.gba"));
    bytes[1]=((u8*)metadata)[26];crc=Slot_GameCRC(bytes,4);memcpy(bytes+4,&crc,4);
    put("/edgba/gamedata/Probe.gba/romcfg.dat",bytes,save_error?3:8);return save_error;
}
static unsigned start(unsigned choice){mode=choice;starts++;return 0;}
#define SLOT_ED_PREPARE prepare
#define SLOT_ED_START start
#define SLOT_ED_SAVE_CONFIG save_config
#include "game_options_bridge.h"
static void request(SlotGameOptions *game,unsigned features,unsigned choice)
{
    char path[96];Slot_GameDefaults(game,"/Games/GBA/Probe.gba");game->features=features;
    game->save_choice=choice;game->save_stamp=choice==SLOT_GAME_NATIVE?0:SLOT_GAME_PENDING;
    Slot_GameSeal(game);Slot_GameFile(game,path,sizeof(path));put(path,game,sizeof(*game));
    memcpy((void*)SLOT_ED_GAME_ADDRESS,game,sizeof(*game));
}
static unsigned launch(void)
{
    SlotEdMailbox box={0};strcpy(box.path,"/Games/GBA/Probe.gba");
    return native_game_launch(&box);
}
__declspec(dllexport) unsigned Slot_HostCheckCount(void){return checks;}
__declspec(dllexport) int main(int argc,char **argv)
{
    SlotGameOptions game,saved;char name[1400],path[96];unsigned features,choice;
    void *iwram,*ram;unsigned char bytes[8];
    if(argc!=2)return 2;strcpy(root,argv[1]);
    iwram=VirtualAlloc((void*)0x03000000,0x10000,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    ram=VirtualAlloc((void*)0x08060000,0x10000,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if(iwram!=(void*)0x03000000 || ram!=(void*)0x08060000)return 2;
    *(u8**)0x03000078=(void*)0x03000100;
    {const char *dirs[]={"/SYSTEM","/SYSTEM/SLOT","/SYSTEM/SLOT/GAMES","/edgba","/edgba/gamedata","/edgba/gamedata/Probe.gba"};unsigned i;
     for(i=0;i<sizeof(dirs)/sizeof(*dirs);i++){local(dirs[i],name);_mkdir(name);}}
    put("/edgba/gamedata/Probe.gba/save.sav","SAVE DATA",9);
    for(features=0;features<3;features++)for(choice=0;choice<6;choice++){
        config(0xf1);request(&game,features,choice);starts=hotkeys=0;
        CHECK(!launch());CHECK(starts==1 && mode==(features==2?1:0));CHECK(hotkeys==(features==2?0:1));
        CHECK(*(uint32_t*)SLOT_ED_GAME_ADDRESS==0);
        CHECK(*((u8*)0x03000100+0x21a)==(0xf0|(choice?(choice==5?0:choice):2)));
        CHECK(native_game_read("/edgba/gamedata/Probe.gba/romcfg.dat",bytes,8) && Slot_ProConfigValid(bytes));
        CHECK(bytes[1]==*((u8*)0x03000100+0x21a));
        Slot_GameFile(&game,path,sizeof(path));CHECK(native_game_read(path,&saved,sizeof(saved)) && Slot_GameValid(&saved));
        CHECK(saved.features==features && saved.save_choice==choice && saved.save_stamp==Slot_GameHash(bytes,8));
    }
    /* Auto needs no override when no manually chosen hardware flags differ. */
    ed_fs_file_del((u8*)"/edgba/gamedata/Probe.gba/romcfg.dat");request(&game,0,0);
    CHECK(!launch());CHECK(!native_game_exists("/edgba/gamedata/Probe.gba/romcfg.dat"));
    /* Missing/corrupt requests retain the established Normal path. */
    memset((void*)SLOT_ED_GAME_ADDRESS,0,sizeof(game));starts=hotkeys=0;CHECK(!launch());CHECK(mode==0 && hotkeys==1);
    request(&game,2,SLOT_GAME_NATIVE);((SlotGameOptions*)SLOT_ED_GAME_ADDRESS)->checksum^=1;
    CHECK(!launch() && mode==0);
    /* A native write error restores the previous complete ROM config. */
    config(0xf1);request(&game,0,4);save_error=1;starts=0;
    CHECK(launch()==1 && starts==0);save_error=0;
    CHECK(native_game_read("/edgba/gamedata/Probe.gba/romcfg.dat",bytes,8) && Slot_ProConfigValid(bytes) && bytes[1]==0xf1);
    /* Auto also restores its temporary backup when preparation fails. */
    request(&game,0,0);prepare_error=1;CHECK(launch()==1);prepare_error=0;
    CHECK(native_game_read("/edgba/gamedata/Probe.gba/romcfg.dat",bytes,8) && bytes[1]==0xf1);
    /* An interrupted native write is recovered before the next attempt. */
    CHECK(!ed_fs_file_copy((u8*)"/edgba/gamedata/Probe.gba/romcfg.dat",(u8*)"/edgba/gamedata/Probe.gba/romcfg.dat.slotbak",0));
    put("/edgba/gamedata/Probe.gba/romcfg.dat","bad",3);request(&game,0,3);CHECK(!launch());
    CHECK(native_game_read("/edgba/gamedata/Probe.gba/romcfg.dat",bytes,8) && bytes[1]==0xf3);
    /* A failed profile commit leaves a retryable pending choice. */
    request(&game,0,4);write_error=1;starts=0;CHECK(launch()==1 && !starts);write_error=0;
    Slot_GameFile(&game,path,sizeof(path));CHECK(native_game_read(path,&saved,sizeof(saved)) && saved.save_stamp==SLOT_GAME_PENDING);
    /* Copy failures can leave a partial destination at each transaction stage. */
    {
        char backup[100],temp[100];unsigned attempt;
        request(&game,0,4);Slot_GameFile(&game,path,sizeof(path));
        snprintf(backup,sizeof(backup),"%s.bak",path);snprintf(temp,sizeof(temp),"%s.tmp",path);
        game.save_stamp=123;
        for(attempt=0;attempt<3;attempt++){
            partial_copy=2;CHECK(native_game_commit(&game)==1);partial_copy=0;
            CHECK(native_game_read(path,&saved,sizeof(saved)) && Slot_GameValid(&saved) && saved.save_stamp==SLOT_GAME_PENDING);
        }
        partial_copy=1;CHECK(native_game_commit(&game)==1);partial_copy=0;
        CHECK(!native_game_exists(backup));
        CHECK(native_game_read(path,&saved,sizeof(saved)) && Slot_GameValid(&saved) && saved.save_stamp==SLOT_GAME_PENDING);
        /* If rollback also fails, the good backup remains across retries. */
        partial_copy=2|4;CHECK(native_game_commit(&game)==1);
        CHECK(!native_game_exists(path));
        CHECK(native_game_read(backup,&saved,sizeof(saved)) && Slot_GameValid(&saved) && saved.save_stamp==SLOT_GAME_PENDING);
        CHECK(native_game_commit(&game)==1);
        CHECK(native_game_read(backup,&saved,sizeof(saved)) && Slot_GameValid(&saved));
        partial_copy=0;CHECK(!native_game_commit(&game));
        CHECK(native_game_read(path,&saved,sizeof(saved)) && Slot_GameValid(&saved) && saved.save_stamp==123);
        /* Even failed cleanup cannot let a later retry overwrite a good backup. */
        request(&game,0,4);game.save_stamp=456;strcpy(blocked_delete,(char*)native_game_path(path));partial_copy=2;
        CHECK(native_game_commit(&game)==1);
        CHECK(native_game_commit(&game)==1);
        CHECK(native_game_read(backup,&saved,sizeof(saved)) && Slot_GameValid(&saved) && saved.save_stamp==SLOT_GAME_PENDING);
        blocked_delete[0]=0;partial_copy=0;CHECK(!native_game_commit(&game));
        CHECK(native_game_read(path,&saved,sizeof(saved)) && Slot_GameValid(&saved) && saved.save_stamp==456);
        /* A completed copy with a failed source removal is also retryable. */
        request(&game,0,4);game.save_stamp=789;strcpy(blocked_delete,(char*)native_game_path(temp));
        CHECK(native_game_commit(&game)==1);blocked_delete[0]=0;
        CHECK(native_game_read(path,&saved,sizeof(saved)) && Slot_GameValid(&saved) && saved.save_stamp==789);
        CHECK(!native_game_commit(&game));
        /* CREATE_NEW must leave an existing destination intact. */
        put(temp,"SOURCE",6);CHECK(native_game_move(temp,path)!=0);
        CHECK(native_game_read(path,&saved,sizeof(saved)) && Slot_GameValid(&saved) && saved.save_stamp==789);
        CHECK(native_game_exists(temp));ed_fs_file_del(native_game_path(temp));
    }
    {char save[9];CHECK(native_game_read("/edgba/gamedata/Probe.gba/save.sav",save,9) && !memcmp(save,"SAVE DATA",9));}
    ed_fs_file_close();VirtualFree(iwram,0,MEM_RELEASE);VirtualFree(ram,0,MEM_RELEASE);
    printf("EverDrive game-option bridge: %u checks, %u failed\n",checks,failed);return failed?1:0;
}
