/* GBA saves shared between an Omega DE and a GBA Pro using one card.
   Each cartridge keeps its own file; this copies whichever side changed since
   they last matched. Nothing is replaced without keeping a copy, and anything
   unclear is left for the player. Not yet called at launch: see
   docs/SAVE_SYNC.md. */
#ifndef SLOT_SAVESYNC_H
#define SLOT_SAVESYNC_H
#include <stdint.h>
#include <string.h>
#include <stdio.h>

#define SLOT_SYNC_DIR "/SYSTEM/SLOT/SYNC"
#define SLOT_SYNC_MAGIC 0x314e5953u
/* Older matched versions. A file that returns to one of these is a cartridge
   writing back what it had cached, not new progress. */
#define SLOT_SYNC_HISTORY 8
#define SLOT_SYNC_MAX 0x20000u

enum { SLOT_SYNC_OMEGA, SLOT_SYNC_PRO };
enum {
    SLOT_SYNC_NOTHING,   /* one side or both have no save to compare */
    SLOT_SYNC_SAME,
    SLOT_SYNC_TO_OMEGA,
    SLOT_SYNC_TO_PRO,
    SLOT_SYNC_CONFLICT,  /* both changed: ask */
    SLOT_SYNC_MISMATCH,  /* different sizes: never truncate or pad */
    SLOT_SYNC_ERROR
};
typedef struct {
    unsigned exists,size,blank;
    uint32_t hash;
} SlotSyncFile;
typedef struct {
    uint32_t magic,count,hash[SLOT_SYNC_HISTORY],checksum; /* hash[0] is the last match */
} SlotSyncRecord;
typedef struct {
    char path[2][320];     /* indexed by SLOT_SYNC_OMEGA / SLOT_SYNC_PRO */
    char record[64],stem[256];
    SlotSyncFile file[2];
    SlotSyncRecord history;
} SlotSync;

static uint32_t Slot_SyncHash(uint32_t hash,const unsigned char *p,unsigned size)
{
    while(size--)hash=(hash^*p++)*16777619u;
    return hash;
}
/* buffer: any scratch of at least 4 KiB. */
static unsigned Slot_SyncRead(const char *path,SlotSyncFile *out,unsigned char *buffer)
{
    FIL file;UINT got;FRESULT result;unsigned i,zeros=1,ones=1;
    memset(out,0,sizeof(*out));out->hash=2166136261u;
    result=f_open(&file,path,FA_READ);
    if(result==FR_NO_FILE || result==FR_NO_PATH)return 1;
    if(result!=FR_OK)return 0;
    while(1) {
        if(f_read(&file,buffer,0x1000,&got)!=FR_OK){f_close(&file);return 0;}
        if(!got)break;
        out->hash=Slot_SyncHash(out->hash,buffer,got);out->size+=got;
        for(i=0;i<got;i++){if(buffer[i])zeros=0;if(buffer[i]!=0xff)ones=0;}
        if(out->size>SLOT_SYNC_MAX)break;
    }
    if(f_close(&file)!=FR_OK || out->size>SLOT_SYNC_MAX)return 0;
    out->exists=out->size!=0;out->blank=zeros || ones;
    return 1;
}
static void Slot_SyncLoadRecord(SlotSync *sync)
{
    FIL file;UINT got=0;
    SlotSyncRecord *r=&sync->history;
    if(f_open(&file,sync->record,FA_READ)==FR_OK) {
        if(f_read(&file,r,sizeof(*r),&got)!=FR_OK)got=0;
        f_close(&file);
    }
    if(got!=sizeof(*r) || r->magic!=SLOT_SYNC_MAGIC || r->count>SLOT_SYNC_HISTORY ||
       r->checksum!=Slot_SyncHash(2166136261u,(const unsigned char*)r,sizeof(*r)-4))
        memset(r,0,sizeof(*r));
}
/* Note that both sides hold `hash`. Losing a record only means asking again. */
static unsigned Slot_SyncRemember(SlotSync *sync,uint32_t hash)
{
    FIL file;UINT written=0;unsigned i,from,ok;
    SlotSyncRecord *r=&sync->history;
    if(r->count && r->hash[0]==hash)return 1;
    from=r->count<SLOT_SYNC_HISTORY?r->count:SLOT_SYNC_HISTORY-1;
    for(i=0;i<r->count;i++)if(r->hash[i]==hash){from=i;break;}
    if(from==r->count)r->count++;
    for(i=from;i;i--)r->hash[i]=r->hash[i-1];
    r->hash[0]=hash;r->magic=SLOT_SYNC_MAGIC;
    r->checksum=Slot_SyncHash(2166136261u,(const unsigned char*)r,sizeof(*r)-4);
    f_mkdir("/SYSTEM");f_mkdir("/SYSTEM/SLOT");f_mkdir(SLOT_SYNC_DIR);
    if(f_open(&file,sync->record,FA_WRITE|FA_CREATE_ALWAYS)!=FR_OK)return 0;
    ok=f_write(&file,r,sizeof(*r),&written)==FR_OK && written==sizeof(*r);
    return f_close(&file)==FR_OK && ok;
}
static unsigned Slot_SyncSeen(const SlotSyncRecord *r,uint32_t hash)
{
    unsigned i;
    for(i=0;i<r->count;i++)if(r->hash[i]==hash)return 1;
    return 0;
}
/* rom: the ROM's file name. The Pro names its file by save type, so it must
   already have created it (by running the game once). */
static unsigned Slot_SyncCheck(SlotSync *sync,const char *rom,unsigned char *buffer)
{
    static const char *const suffix[]={"eep","srm","fla"};
    const char *name=strrchr(rom,'/');char *dot;unsigned i,found=0;
    SlotSyncFile *omega=&sync->file[SLOT_SYNC_OMEGA],*pro=&sync->file[SLOT_SYNC_PRO],candidate;
    const SlotSyncRecord *r=&sync->history;
    uint32_t a=2166136261u,b=5381;const unsigned char *p;int n;
    name=name?name+1:rom;
    memset(sync,0,sizeof(*sync));
    n=snprintf(sync->stem,sizeof(sync->stem),"%s",name);
    if(n<=0 || n>=(int)sizeof(sync->stem))return SLOT_SYNC_ERROR;
    dot=strrchr(sync->stem,'.');if(dot)*dot=0;
    n=snprintf(sync->path[SLOT_SYNC_OMEGA],sizeof(sync->path[0]),"/SYSTEM/SAVER/%s.sav",sync->stem);
    if(n<=0 || n>=(int)sizeof(sync->path[0]))return SLOT_SYNC_ERROR;
    for(p=(const unsigned char*)name;*p;p++){a=(a^*p)*16777619u;b=(b*33)^*p;}
    snprintf(sync->record,sizeof(sync->record),SLOT_SYNC_DIR "/%08lx%08lx.SYN",(unsigned long)a,(unsigned long)b);
    if(!Slot_SyncRead(sync->path[SLOT_SYNC_OMEGA],omega,buffer))return SLOT_SYNC_ERROR;
    for(i=0;i<3;i++) {
        char path[320];
        n=snprintf(path,sizeof(path),"/edgba/gamedata/%s/bram.%s",name,suffix[i]);
        if(n<=0 || n>=(int)sizeof(path))return SLOT_SYNC_ERROR;
        if(!Slot_SyncRead(path,&candidate,buffer))return SLOT_SYNC_ERROR;
        if(!candidate.exists)continue;
        /* More than one (the save type was changed): only the one the size of
           the Omega's can be meant, and two of those cannot be told apart. */
        if(found && (!omega->exists || (candidate.size==omega->size)==(pro->size==omega->size))) {
            if(!omega->exists || candidate.size==omega->size)return SLOT_SYNC_MISMATCH;
            continue;
        }
        if(found && candidate.size!=omega->size)continue;
        *pro=candidate;memcpy(sync->path[SLOT_SYNC_PRO],path,sizeof(path));found=1;
    }
    Slot_SyncLoadRecord(sync);
    if(!found)return SLOT_SYNC_NOTHING;
    if(!omega->exists) return pro->blank?SLOT_SYNC_NOTHING:SLOT_SYNC_TO_OMEGA;
    if(omega->size!=pro->size)return SLOT_SYNC_MISMATCH;
    if(omega->hash==pro->hash){Slot_SyncRemember(sync,omega->hash);return SLOT_SYNC_SAME;}
    /* A blank save never wins over a real one unasked. */
    if(!r->count)return pro->blank?SLOT_SYNC_TO_PRO:omega->blank?SLOT_SYNC_TO_OMEGA:SLOT_SYNC_CONFLICT;
    if(Slot_SyncSeen(r,pro->hash) && !Slot_SyncSeen(r,omega->hash))return omega->blank?SLOT_SYNC_CONFLICT:SLOT_SYNC_TO_PRO;
    if(Slot_SyncSeen(r,omega->hash) && !Slot_SyncSeen(r,pro->hash))return pro->blank?SLOT_SYNC_CONFLICT:SLOT_SYNC_TO_OMEGA;
    /* Both known: the older one is the write-back. */
    if(r->hash[0]==omega->hash)return SLOT_SYNC_TO_PRO;
    if(r->hash[0]==pro->hash)return SLOT_SYNC_TO_OMEGA;
    return SLOT_SYNC_CONFLICT;
}
static unsigned Slot_SyncCopyFile(const char *from,const char *to,unsigned char *buffer)
{
    FIL in,out;UINT got,written;unsigned ok=1;
    if(f_open(&in,from,FA_READ)!=FR_OK)return 0;
    if(f_open(&out,to,FA_WRITE|FA_CREATE_ALWAYS)!=FR_OK){f_close(&in);return 0;}
    while(ok) {
        if(f_read(&in,buffer,0x1000,&got)!=FR_OK){ok=0;break;}
        if(!got)break;
        ok=f_write(&out,buffer,got,&written)==FR_OK && written==got;
    }
    if(f_close(&out)!=FR_OK)ok=0;
    f_close(&in);
    return ok;
}
/* Copy the chosen side over the other. The replaced file is kept first, under
   a number that is never reused. */
static unsigned Slot_SyncApply(SlotSync *sync,unsigned winner,unsigned char *buffer)
{
    unsigned loser=!winner,n;
    const SlotSyncFile *source=&sync->file[winner];
    char target[320],temp[328],old[328],kept[384];SlotSyncFile check;
    if(!source->exists)return 0;
    memcpy(target,sync->path[loser],sizeof(target));
    if(!target[0])return 0; /* only the Omega's file can be created */
    f_mkdir("/SYSTEM");f_mkdir("/SYSTEM/SLOT");f_mkdir(SLOT_SYNC_DIR);f_mkdir(SLOT_SYNC_DIR "/BACKUP");
    if(!sync->file[loser].exists)f_mkdir("/SYSTEM/SAVER");
    else {
        for(n=1;n<1000;n++) {
            snprintf(kept,sizeof(kept),SLOT_SYNC_DIR "/BACKUP/%.200s.%s.%u",sync->stem,loser==SLOT_SYNC_OMEGA?"omega":"pro",n);
            if(f_stat(kept,0)==FR_NO_FILE)break;
        }
        if(n==1000 || !Slot_SyncCopyFile(target,kept,buffer))return 0;
        if(!Slot_SyncRead(kept,&check,buffer) || check.hash!=sync->file[loser].hash)return 0;
    }
    snprintf(temp,sizeof(temp),"%s.tmp",target);snprintf(old,sizeof(old),"%s.old",target);
    if(!Slot_SyncCopyFile(sync->path[winner],temp,buffer))return 0;
    if(!Slot_SyncRead(temp,&check,buffer) || check.hash!=source->hash || check.size!=source->size){f_unlink(temp);return 0;}
    f_unlink(old);
    if(sync->file[loser].exists && f_rename(target,old)!=FR_OK){f_unlink(temp);return 0;}
    if(f_rename(temp,target)!=FR_OK){if(sync->file[loser].exists)f_rename(old,target);return 0;}
    f_unlink(old);
    /* Remember the version being replaced too, so that it is recognised if a
       cartridge writes it back. */
    if(sync->file[loser].exists)Slot_SyncRemember(sync,sync->file[loser].hash);
    Slot_SyncRemember(sync,source->hash);
    sync->file[loser]=*source;
    return 1;
}
#endif
