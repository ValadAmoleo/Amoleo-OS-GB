/* Per-ROM launch preferences. Native save files are never modified here. */
#ifndef SLOT_GAME_OPTIONS_H
#define SLOT_GAME_OPTIONS_H
#include <stdint.h>
#include <string.h>
#define SLOT_GAME_MAGIC 0x314f4753u
#define SLOT_GAME_NATIVE 255u
#define SLOT_GAME_PENDING 0xffffffffu
/* A byte of path past the name's end: set, the features are really "Default". */
#define SLOT_GAME_MARK 254
typedef struct {
    uint32_t magic,features,save_choice,save_stamp;
    char path[256];
    uint32_t checksum;
} SlotGameOptions;
_Static_assert(sizeof(SlotGameOptions)==276,"Game preferences layout");
static uint32_t Slot_GameHash(const void *data,unsigned size)
{
    const unsigned char *p=data;uint32_t hash=2166136261u;
    while(size--)hash=(hash^*p++)*16777619u;
    return hash;
}
static unsigned Slot_GamePath(const char *path,char out[256])
{
    unsigned n=0;
    while(*path=='/')path++;
    if(!*path)return 0;
    out[n++]='/';
    while(*path && n<255){unsigned c=(unsigned char)*path++;if(c<32 || c=='\\')return 0;out[n++]=c>='A'&&c<='Z'?c+32:c;}
    out[n]=0;return !*path;
}
static void Slot_GameSeal(SlotGameOptions *game)
{game->checksum=Slot_GameHash(game,sizeof(*game)-4);}
static unsigned Slot_GameValid(const SlotGameOptions *game)
{
    char path[256];
    return game->magic==SLOT_GAME_MAGIC && game->features<=2 &&
        (game->save_choice<=5 || game->save_choice==SLOT_GAME_NATIVE) &&
        game->path[0]=='/' && !game->path[255] && Slot_GamePath(game->path,path) &&
        !strcmp(game->path,path) && game->checksum==Slot_GameHash(game,sizeof(*game)-4);
}
static void Slot_GameDefaults(SlotGameOptions *game,const char *path)
{
    memset(game,0,sizeof(*game));game->magic=SLOT_GAME_MAGIC;
    game->save_choice=SLOT_GAME_NATIVE;
    if(!Slot_GamePath(path,game->path))memset(game->path,0,sizeof(game->path));
    Slot_GameSeal(game);
}
static void Slot_GameFile(const SlotGameOptions *game,char *out,unsigned size)
{
    uint32_t a=Slot_GameHash(game->path,strlen(game->path)),b=5381;const unsigned char *p=(const unsigned char*)game->path;
    static const char prefix[]="/SYSTEM/SLOT/GAMES/",hex[]="0123456789abcdef";unsigned i;
    while(*p)b=(b*33)^*p++;
    if(size<sizeof(prefix)+20){if(size)out[0]=0;return;}
    memcpy(out,prefix,sizeof(prefix)-1);out+=sizeof(prefix)-1;
    for(i=0;i<8;i++){out[i]=hex[(a>>(28-i*4))&15];out[8+i]=hex[(b>>(28-i*4))&15];}
    memcpy(out+16,".CFG",5);
}
/* Stock Pro romcfg.dat: version, complete GpakHW, two reserved bytes, CRC32. */
static uint32_t Slot_GameCRC(const unsigned char *data,unsigned size)
{
    uint32_t crc=0xffffffffu;unsigned bit;
    while(size--){crc^=*data++;for(bit=0;bit<8;bit++)crc=(crc>>1)^((crc&1)?0xedb88320u:0);}
    return crc^0xffffffffu;
}
static unsigned Slot_ProConfigValid(const unsigned char data[8])
{
    uint32_t crc=(uint32_t)data[4]|(uint32_t)data[5]<<8|(uint32_t)data[6]<<16|(uint32_t)data[7]<<24;
    return data[0]==1 && (data[1]&7)<=4 && crc==Slot_GameCRC(data,4);
}
static unsigned Slot_ProConfigPath(const char *rom,char *out,unsigned size)
{
    static const char prefix[]="/edgba/gamedata/",suffix[]="/romcfg.dat";
    const char *name=strrchr(rom,'/');unsigned length;
    name=name?name+1:rom;if(!*name)return 0;
    length=strlen(name);if(sizeof(prefix)-1+length+sizeof(suffix)>size)return 0;
    memcpy(out,prefix,sizeof(prefix)-1);memcpy(out+sizeof(prefix)-1,name,length);
    memcpy(out+sizeof(prefix)-1+length,suffix,sizeof(suffix));return 1;
}
#endif
