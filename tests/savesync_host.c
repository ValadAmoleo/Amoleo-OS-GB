/* Save sharing rules, on the Omega frontend harness's mock card:
   gcc -Icommon tests/savesync_host.c ; run with an empty card directory. */
#define main frontend_main
#include "frontend_host.c"
#undef main
#include "slot_savesync.h"

#define ROM "Drill Dozer.gba"
#define OMEGA "/SYSTEM/SAVER/Drill Dozer.sav"
#define PRO "/edgba/gamedata/Drill Dozer.gba/bram.srm"
static unsigned char scratch[0x1000];
static void save(const char *path,const char *text){put_file(path,text,strlen(text));}
static unsigned holds(const char *path,const char *text)
{
    char got[64]={0};
    return read_file(path,(unsigned char*)got,sizeof(got)-1)==(int)strlen(text) && !strcmp(got,text);
}
int main(int argc,char **argv)
{
    static SlotSync s;
    if(argc!=2)return 2;snprintf(card_root,sizeof(card_root),"%s",argv[1]);
    f_mkdir("/SYSTEM");f_mkdir("/SYSTEM/SAVER");f_mkdir("/edgba");f_mkdir("/edgba/gamedata");f_mkdir("/edgba/gamedata/Drill Dozer.gba");

    CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_NOTHING);
    /* The Pro's file can't be invented: its name says the save type. */
    save(OMEGA,"one");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_NOTHING);

    /* Never matched, and both real: ask. */
    save(PRO,"two");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_CONFLICT);
    CHECK(Slot_SyncApply(&s,SLOT_SYNC_OMEGA,scratch));CHECK(holds(PRO,"one") && holds(OMEGA,"one"));
    CHECK(holds(SLOT_SYNC_DIR "/BACKUP/Drill Dozer.pro.1","two"));
    CHECK(Slot_SyncCheck(&s,"/Games/GBA/" ROM,scratch)==SLOT_SYNC_SAME);

    /* One side moves on. */
    save(PRO,"thr");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_TO_OMEGA);
    CHECK(Slot_SyncApply(&s,SLOT_SYNC_OMEGA==0?SLOT_SYNC_PRO:0,scratch));CHECK(holds(OMEGA,"thr"));
    save(OMEGA,"fou");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_TO_PRO);
    CHECK(Slot_SyncApply(&s,SLOT_SYNC_OMEGA,scratch));CHECK(holds(PRO,"fou"));

    /* The Pro writes back the version it had cached: that is not progress. */
    save(PRO,"thr");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_TO_PRO);
    save(PRO,"fou");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_SAME);

    /* Both move on: ask, and keep what is replaced under a new number. */
    save(OMEGA,"aaa");save(PRO,"bbb");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_CONFLICT);
    CHECK(Slot_SyncApply(&s,SLOT_SYNC_PRO,scratch));CHECK(holds(OMEGA,"bbb"));
    CHECK(holds(SLOT_SYNC_DIR "/BACKUP/Drill Dozer.omega.2","aaa") || holds(SLOT_SYNC_DIR "/BACKUP/Drill Dozer.omega.1","aaa"));

    /* A blank save never replaces progress unasked. */
    put_file(PRO,"\xff\xff\xff",3);CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_CONFLICT);
    save(PRO,"longer");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_MISMATCH);

    /* No Omega save yet: it is made from the Pro's. */
    f_unlink(OMEGA);save(PRO,"ccc");CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_TO_OMEGA);
    CHECK(Slot_SyncApply(&s,SLOT_SYNC_PRO,scratch));CHECK(holds(OMEGA,"ccc"));

    /* A leftover file from another save type: the matching size is used. */
    save("/edgba/gamedata/Drill Dozer.gba/bram.eep","old eeprom");
    CHECK(Slot_SyncCheck(&s,ROM,scratch)==SLOT_SYNC_SAME);

    printf("Save sync tests: %u checks, %u failed\n",checks,failed);
    return failed?1:0;
}
