/* Host integration harness for the Pro frontend, mixed shelves and streaming.
   Windows: tcc -Icommon -Iplatform/everdrive-pro tests/everdrive_frontend_host.c -o frontend-host.exe
   Run with a disposable fixture-card directory as the only argument. */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <direct.h>
#include <sys/stat.h>
#include <setjmp.h>
#ifndef _Static_assert
#define ASSERT_NAME2(a,b) a##b
#define ASSERT_NAME(a,b) ASSERT_NAME2(a,b)
#define _Static_assert(c,m) typedef char ASSERT_NAME(static_assertion_,__LINE__)[(c)?1:-1]
#endif
#define SLOT_EVERDRIVE_PRO 1
#ifdef SLOT_X5
#include "../platform/x5/cart.h"
#else
#include "../platform/everdrive-pro/cart.h"
#endif
#define EWRAM_BSS
#define MAX_files 512
#define MAX_path_len 256
#define MAX_pReadCache_size 0x20000
#define LAUNCHER_FILE_LIST_PSRAM_ADDRESS 0x087A0000
#define LAUNCHER_VIEW_LIST 0
#define SD_list 0
#define MODE_3 3
#define BG2_ENABLE 0x400
#define FA_READ 1
#define FA_WRITE 2
#define FA_CREATE_ALWAYS 8
#define AM_DIR 0x10
#define AM_HID 2
#define AM_SYS 4
#define FR_OK 0
#define FR_DISK_ERR 1
#define FR_NO_FILE 4
#define FR_NO_PATH 5
#define FR_EXIST 8
#define KEY_A 1
#define KEY_B 2
#define KEY_SELECT 4
#define KEY_START 8
#define KEY_RIGHT 16
#define KEY_LEFT 32
#define KEY_UP 64
#define KEY_DOWN 128
#define KEY_R 256
#define KEY_L 512
#define UI_SFX_MOVE 1
#define UI_SFX_TAB 2
#define UI_SFX_LAUNCH 3
#define UI_SFX_EJECT 4
#define strcasecmp _stricmp
#define strncasecmp _strnicmp
static unsigned cache_transfers;
static void mock_dma(const void *src,void *dst,unsigned n){
    if((uintptr_t)dst>=0x08680000 && (uintptr_t)dst<0x087a0000){cache_transfers++;if(n>65535)abort();}
    memcpy(dst,src,n);
}
#define dmaCopy(src,dst,n) mock_dma((src),(dst),(n))
typedef unsigned short u16;typedef unsigned u32;typedef unsigned UINT;typedef int FRESULT;
typedef struct { FILE *file; unsigned size; int error; } FIL;
typedef struct { HANDLE handle; WIN32_FIND_DATAA found; unsigned first; } DIR;
typedef struct { char fname[256]; unsigned fsize,fattrib; } FILINFO;
typedef struct { char filename[100];unsigned filesize; } FM_FILE_FS;
#define pFilename_buffer ((FM_FILE_FS*)LAUNCHER_FILE_LIST_PSRAM_ADDRESS)
static unsigned char pReadCache[MAX_pReadCache_size];
static uint16_t mock_video[240*160];
#define VideoBuffer mock_video
static FM_FILE_FS pFilename_temp;
static char currentpath[256];
static unsigned folder_total,game_total_SD,recents_view_active,launcher_active_page;
static unsigned gl_show_Thumbnail,launcher_sounds_enabled,launcher_carousel_animations;
static unsigned slot_loading_dark;
static unsigned gl_reset_on,gl_rts_on,gl_sleep_on,gl_cheat_on,gl_boot_mode_pref;
static FIL gfile;static DIR dir;static FILINFO fileinfo;
static char card_root[1024],mock_cwd[256]="/";
static unsigned io_short_write,io_fail_read,io_read_calls,io_fail_rename,io_dir_error,io_dir_calls;
static unsigned io_max_read;
static unsigned io_short_read;
static unsigned io_write_calls,io_stat_calls,loop_active,loop_calls;
static unsigned io_shelf_opens;
static jmp_buf loop_exit;
static void mock_carousel_key(void);
static unsigned mock_keys[128],mock_event,mock_key,mock_boots,mock_boot_index,mock_waits;
static char mock_boot_path[MAX_path_len],mock_boot_name[100],mock_launched[MAX_path_len];
static uint16_t loading_frame[240*160];
static void map_path(const char *name,char *out)
{
    if(name[0]=='/')snprintf(out,1400,"%s%s",card_root,name);
    else snprintf(out,1400,"%s%s/%s",card_root,mock_cwd,name);
}
static int f_open(FIL *f,const char *name,unsigned flags)
{
    char path[1400];map_path(name,path);f->error=0;
    f->file=fopen(path,flags&FA_WRITE?"wb":"rb");
    if(!f->file)return FR_NO_FILE;
    fseek(f->file,0,SEEK_END);f->size=(unsigned)ftell(f->file);rewind(f->file);return FR_OK;
}
static int f_close(FIL *f) { int r=fclose(f->file);f->file=0;return r?FR_DISK_ERR:FR_OK; }
static int f_read(FIL *f,void *p,unsigned n,UINT *got)
{
    io_read_calls++;if(n>io_max_read)io_max_read=n;
    if(io_fail_read && io_read_calls>=io_fail_read) { *got=0;f->error=1;return FR_DISK_ERR; }
    *got=(UINT)fread(p,1,io_short_read?n/2:n,f->file);return ferror(f->file)?FR_DISK_ERR:FR_OK;
}
#include "trace.h"
static int f_write(FIL *f,const void *p,unsigned n,UINT *got)
{ TRACE_WRITE(p,n); 
    io_write_calls++;
    if(io_short_write) n/=2;
    *got=(UINT)fwrite(p,1,n,f->file);return ferror(f->file)?FR_DISK_ERR:FR_OK;
}
static char *f_gets(char *p,int n,FIL *f) { return fgets(p,n,f->file); }
static unsigned f_size(FIL *f) { return f->size; }
static int f_error(FIL *f) { return f->error || ferror(f->file); }
static int f_lseek(FIL *f,unsigned n) { return fseek(f->file,n,SEEK_SET)?FR_DISK_ERR:FR_OK; }
static int f_mkdir(const char *name) { char p[1400];map_path(name,p);return _mkdir(p)?FR_EXIST:FR_OK; }
static int f_unlink(const char *name) { char p[1400];map_path(name,p);return remove(p)?FR_NO_FILE:FR_OK; }
static int f_rename(const char *from,const char *to)
{
    char a[1400],b[1400];map_path(from,a);map_path(to,b);
    if(io_fail_rename && (strstr(from,"SETTINGS.TMP") || strstr(from,"FAVOURITES.TMP")))return FR_DISK_ERR;
    return rename(a,b)?FR_NO_FILE:FR_OK;
}
static int f_opendir(DIR *d,const char *name)
{
    char p[1400];struct stat st;map_path(name,p);
    if(!strcmp(name,"/Games/GBC"))io_shelf_opens++;
    if(stat(p,&st) || !(st.st_mode&S_IFDIR))return FR_NO_PATH;
    strcat(p,"/*");d->handle=FindFirstFileA(p,&d->found);d->first=1;return FR_OK;
}
static int f_readdir(DIR *d,FILINFO *info)
{
    WIN32_FIND_DATAA *w=&d->found;unsigned have=d->first;d->first=0;io_dir_calls++;
    if(io_dir_error && io_dir_calls>=io_dir_error)return FR_DISK_ERR;
    if(!have)have=FindNextFileA(d->handle,w);
    if(d->handle==INVALID_HANDLE_VALUE || !have) { info->fname[0]=0;return FR_OK; }
    snprintf(info->fname,sizeof(info->fname),"%s",w->cFileName);info->fsize=w->nFileSizeLow;info->fattrib=0;
    if(w->dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)info->fattrib|=AM_DIR;
    if(w->dwFileAttributes&FILE_ATTRIBUTE_HIDDEN)info->fattrib|=AM_HID;
    if(w->dwFileAttributes&FILE_ATTRIBUTE_SYSTEM)info->fattrib|=AM_SYS;
    return FR_OK;
}
static int f_closedir(DIR *d) { if(d->handle!=INVALID_HANDLE_VALUE)FindClose(d->handle);return FR_OK; }
static int f_chdir(const char *p) { snprintf(mock_cwd,sizeof(mock_cwd),"%s",p);return FR_OK; }
static int f_stat(const char *name,FILINFO *info)
{
    char path[1400];struct stat data;
    io_stat_calls++;
    map_path(name,path);
    if(stat(path,&data))return FR_NO_FILE;
    if(info){
        info->fsize=(unsigned)data.st_size;
        info->fattrib=(data.st_mode&S_IFDIR)?AM_DIR:0;
    }
    return FR_OK;
}
static volatile unsigned slot_vblanks;
static unsigned capture_motion,capture_count,capture_hashes[128],eject_sounds;
static unsigned capture_reads[128],capture_writes[128];
static unsigned centre_hash(void)
{
    unsigned x,y,h=2166136261u;uint16_t *pixels=(uint16_t*)pReadCache;
    for(y=0;y<143;y++)for(x=80;x<160;x++)h=(h^pixels[y*240+x])*16777619u;
    return h;
}
static void VBlankIntrWait(void) {
    slot_vblanks++;
    TRACE_SCREEN(mock_video);
    if(capture_motion && capture_count<128){
        capture_reads[capture_count]=io_read_calls;
        capture_writes[capture_count]=io_write_calls;
        capture_hashes[capture_count++]=centre_hash();
    }
}
static void SetPSRampage(unsigned page) { (void)page; }
static void SetMode(unsigned mode) { (void)mode; }
static void setRepeat(unsigned a,unsigned b) { (void)a;(void)b; }
static void UIAudio_Update(void) {}
static void UIAudio_PlaySfx(unsigned id) { if(id==UI_SFX_EJECT)eject_sounds++; }
static void UIAudio_PlayBack(void) {}
static void scanKeys(void) {
    if(loop_active){mock_carousel_key();return;}
    mock_key=mock_keys[mock_event<127?mock_event++:127];
}
static unsigned keysHeld(void){return mock_key;}
static unsigned keysDown(void) { return mock_key; }
static unsigned keysDownRepeat(void) { return 0; } /* Assert first-press handling works. */
static void wait_btn(void) { mock_waits++; }
static unsigned mock_indicator_active,mock_indicator_frame,mock_indicator_writes;
static void Launcher_BeginLaunchScreen(void)
{
    mock_indicator_active=1;
    mock_indicator_frame=capture_count;
    mock_indicator_writes=io_write_calls;
}
static void Launcher_EndLaunchIndicator(void) { mock_indicator_active=0; }
static unsigned SD_list_MENU(unsigned,unsigned,unsigned);
static void Launcher_StoreFileRecord(unsigned index,const char *name,unsigned size)
{
    memset(&pFilename_temp,0,sizeof(pFilename_temp));strcpy(pFilename_temp.filename,name);pFilename_temp.filesize=size;
    memcpy(&pFilename_buffer[index],&pFilename_temp,sizeof(pFilename_temp));
}
static int filecmp(const void *a,const void *b) { return _stricmp(((const FM_FILE_FS*)a)->filename,((const FM_FILE_FS*)b)->filename); }
static void Sort_file(unsigned count) { qsort(pFilename_buffer,count,sizeof(FM_FILE_FS),filecmp); }
#define UNBCD(x) (((x)&15)+(((x)>>4)*10))
static void rtc_enable(void){}
static void rtc_disenable(void){}
static void rtc_gettime(unsigned char *time){time[0]=0x14;time[1]=0x32;time[2]=0;}
static unsigned native_menu_calls;
static void SlotEd_NativeMenu(void){native_menu_calls++;}
static void Slot_SetAddonOptions(unsigned a,unsigned b,unsigned c){(void)a;(void)b;(void)c;}
static void rtc_get(unsigned char *time){memset(time,0,7);time[1]=time[2]=1;}
#include "../platform/everdrive-pro/emulator_files.h"
#include "slot_frontend.h"
static unsigned SD_list_MENU(unsigned index,unsigned select,unsigned recent)
{
    if(select || recent!=0xbb || !mock_indicator_active)abort();mock_boots++;
    mock_boot_index=slot_platform==SLOT_FAVOURITES?0:index;
    strcpy(mock_boot_name,Slot_GameFilename(index));
    strcpy(mock_launched,slot_boot_path);
    strcpy(mock_boot_path,slot_boot_path);*strrchr(mock_boot_path,'/')=0;
    memcpy(loading_frame,pReadCache,sizeof(loading_frame));
    memset(pReadCache,0xdd,sizeof(pReadCache));return 0;
}
static void mock_carousel_key(void)
{
    if(++loop_calls>250)longjmp(loop_exit,1);
    mock_key=loop_calls==115 || loop_calls==119?KEY_RIGHT:loop_calls==117 && slot_platform!=0?KEY_B:0;
    SlotNav_Tick(&slot_navigation,mock_key,loop_calls*17);
}
static unsigned checks,failed;
#define CHECK(x) do {checks++;if(!(x)){failed++;printf("FAIL line %d: %s\n",__LINE__,#x);}} while(0)
static void put_file(const char *name,const void *data,unsigned bytes)
{
    FIL f;UINT wrote;if(f_open(&f,name,FA_WRITE)!=FR_OK)abort();f_write(&f,data,bytes,&wrote);f_close(&f);
}
static unsigned read_file(const char *name,char *data,unsigned bytes)
{
    FIL f;UINT got=0;if(f_open(&f,name,FA_READ)!=FR_OK)return 0;f_read(&f,data,bytes,&got);f_close(&f);return got;
}
static void events(unsigned a,unsigned b,unsigned c,unsigned d,unsigned e)
{
    memset(mock_keys,0,sizeof(mock_keys));mock_keys[0]=a;mock_keys[1]=b;mock_keys[2]=c;mock_keys[3]=d;mock_keys[4]=e;mock_event=0;
}
static void config_tests(void)
{
    static const char old_settings[]=
        "SlotOmega=3\nTheme=1\nAnimations=1\nWrap=1\nSounds=1\nRemember=1\nAddons=1\n"
        "Reset=1\nStates=1\nSleep=0\nPlatform=2\nGBA=3\nGB=4\nGBC=5\nSkeuomorphic=1\nEnd=1\n";
    char before[512],after[512],crlf[700];unsigned a,b,i,j;
    slot_theme=2;slot_platform=2;slot_index[0]=3;slot_index[1]=4;slot_index[2]=5;slot_addon=1;
    gl_reset_on=1;gl_rts_on=1;slot_config_dirty=1;
    CHECK(Slot_SaveConfig());CHECK(!slot_config_dirty);
    slot_theme=0;slot_platform=0;slot_index[1]=0;gl_reset_on=0;
    Slot_ReadConfig();CHECK(slot_theme==2);CHECK(slot_platform==2);CHECK(slot_index[1]==4);CHECK(gl_reset_on==1);
    a=read_file(SLOT_CONFIG,before,sizeof(before));CHECK(a>100);
    for(i=0,j=0;i<a;i++){if(before[i]=='\n')crlf[j++]='\r';crlf[j++]=before[i];}
    put_file(SLOT_CONFIG,crlf,j);slot_theme=0;Slot_ReadConfig();CHECK(slot_theme==2);
    slot_theme=0;slot_config_dirty=1;CHECK(Slot_SaveConfig());
    slot_theme=1;slot_config_dirty=1;CHECK(Slot_SaveConfig()); /* Backup is now theme=0. */
    put_file(SLOT_CONFIG,"SlotOmega=1\nTheme=2\n",19);
    slot_theme=2;Slot_ReadConfig();CHECK(slot_theme==0);
    slot_theme=1;slot_config_dirty=1;CHECK(Slot_SaveConfig());
    a=read_file(SLOT_CONFIG,before,sizeof(before));
    slot_theme=2;slot_config_dirty=1;io_short_write=1;CHECK(!Slot_SaveConfig());io_short_write=0;
    b=read_file(SLOT_CONFIG,after,sizeof(after));CHECK(a==b && !memcmp(before,after,a));
    io_fail_rename=1;CHECK(!Slot_SaveConfig());io_fail_rename=0;
    b=read_file(SLOT_CONFIG,after,sizeof(after));CHECK(a==b && !memcmp(before,after,a));
    CHECK(Slot_SaveConfig());CHECK(!slot_config_dirty);
    put_file(SLOT_CONFIG,"SlotOmega=1\nTheme=4294967296\nEnd=1\n",34);
    slot_theme=2;Slot_ReadConfig();CHECK(slot_theme==1); /* Restore complete backup. */
    put_file(SLOT_CONFIG,old_settings,sizeof(old_settings)-1);
    slot_clock_visible=0;slot_theme=2;Slot_ReadConfig();
    CHECK(slot_clock_visible && slot_theme==1 && slot_platform==2);
    f_unlink(SLOT_CONFIG);f_unlink(SLOT_CONFIG_BAK);
    slot_theme=2;Slot_ReadConfig();CHECK(slot_theme==2);
}
static void image_tests(void)
{
    uint16_t *dst=(uint16_t*)SLOT_CACHE_BASE;unsigned char bad[54];char path[200];unsigned i;
    slot_platform=0;io_read_calls=0;
    CHECK(Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBA/ORBIT RUNNER.bmp",dst,0));
    CHECK(dst[0]==SLOT_KEY);CHECK(dst[35*120+60]!=SLOT_KEY);
    for(i=0;i<SLOT_CACHE_PIXELS;i++)dst[i]=0x5555;
    io_fail_read=2;io_read_calls=0;
    CHECK(!Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBA/ORBIT RUNNER.bmp",dst,0));io_fail_read=0;
    CHECK(dst[0]==0x5555 && dst[SLOT_CACHE_PIXELS-1]==0x5555);
    memset(bad,0,sizeof(bad));bad[0]='B';bad[1]='M';put_file("/SYSTEM/SLOT/bad.bmp",bad,54);
    CHECK(!Slot_LoadBMP("/SYSTEM/SLOT/bad.bmp",dst,0));CHECK(dst[0]==0x5555);
    CHECK(!Slot_LoadBMP("/SYSTEM/SLOT/missing.bmp",dst,0));
    slot_platform=1;CHECK(!Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBA/ORBIT RUNNER.bmp",dst,1));
}
static void scan_tests(void)
{
    unsigned i;char path[200];
    f_mkdir("/Games");f_mkdir("/Games/GBA");f_mkdir("/Games/GB");
    put_file("/Games/GBA/zulu.gba","Z",1);put_file("/Games/GBA/alpha.gba","A",1);
    put_file("/Games/GBA/Bravo.agb","B",1);put_file("/Games/GBA/ignore.txt","X",1);
    slot_platform=0;slot_index[0]=0;slot_wrap=1;Slot_Scan();
    CHECK(slot_count==3);CHECK(!strcmp(pFilename_buffer[0].filename,"alpha.gba"));
    CHECK(!strcmp(pFilename_buffer[1].filename,"Bravo.agb"));CHECK(!slot_scan_error);
    CHECK(game_total_SD==3 && folder_total==0);
    CHECK(!strcmp(currentpath,"/Games/GBA"));CHECK(Slot_GetCache(0));CHECK(Slot_GetCache(-1));
    CHECK(Slot_GetCache(0)->missing);
    Slot_DrawShelf(0,0,0,0);CHECK(slot_frame==(uint16_t*)pReadCache);
    slot_platform=1;Slot_Scan();CHECK(slot_count==0 && !slot_scan_error);
    Slot_Play();CHECK(mock_boots==0); /* Empty shelf cannot launch. */
    slot_platform=2;Slot_Scan();CHECK(slot_count==0 && slot_scan_missing && !slot_scan_error);
    slot_platform=0;io_dir_error=4;io_dir_calls=0;Slot_Scan();CHECK(slot_scan_error);io_dir_error=0;
    for(i=0;i<515;i++){snprintf(path,sizeof(path),"/Games/GBA/Game %03u.gba",i);put_file(path,"G",1);}
    Slot_Scan();CHECK(slot_count==512);CHECK(slot_warning);
    for(i=0;i<512;i++)CHECK(strlen(pFilename_buffer[i].filename)<100);
    slot_animations=0;slot_addon=0;slot_index[0]=0;
    Slot_Play();CHECK(mock_boots==1 && mock_boot_index==0);CHECK(gl_boot_mode_pref==1);
    CHECK(slot_frame==(uint16_t*)pReadCache && slot_count==512);
    slot_addon=1;Slot_Play();CHECK(mock_boots==2 && gl_boot_mode_pref==2);
}
static void favourite_tests(void)
{
    static const char legacy[]="/Games/GB/Same.gb\n/Games/GBC/Same.gbc";
    char copy[sizeof(legacy)],path[100];
    unsigned i,removed,stats;
    SlotCache *retained;
    FIL output;
    f_mkdir("/Games/GBC");
    put_file("/Games/GB/Same.gb","B",1);
    put_file("/Games/GBC/Same.gbc","C",1);
    put_file("/SYSTEM/FAVOURITES.TXT",legacy,sizeof(legacy)-1);

    slot_platform=0;slot_index[0]=0;Slot_Scan();
    CHECK(!strcmp(Slot_ToggleFavourite(0,&removed),"Added to favourites") && !removed);
    CHECK(read_file("/SYSTEM/FAVOURITES.TXT",copy,sizeof(copy))==sizeof(legacy)-1);
    CHECK(!memcmp(copy,legacy,sizeof(legacy)-1));
    CHECK(Slot_ChangeShelf(-1) && slot_platform==SLOT_FAVOURITES);
    CHECK(slot_count==3);
    CHECK(Slot_GamePlatform(0)==0 && Slot_GamePlatform(1)==1 && Slot_GamePlatform(2)==2);
    Slot_DrawShelf(1,64,0,0);Slot_PresentShelf();
    CHECK(Slot_GetCache(0) && Slot_GetCache(1) && Slot_GetCache(2));
    slot_index[SLOT_FAVOURITES]=2;CHECK(Slot_SaveConfig());
    slot_platform=0;slot_index[SLOT_FAVOURITES]=0;Slot_ReadConfig();
    CHECK(slot_platform==SLOT_FAVOURITES && slot_index[SLOT_FAVOURITES]==2);
    Slot_Scan();
    slot_animations=0;Slot_Play();
    CHECK(mock_boot_index==0 && !strcmp(mock_boot_path,"/Games/GBC") && !strcmp(mock_boot_name,"Same.gbc"));
    CHECK(slot_platform==SLOT_FAVOURITES && slot_count==3);
    slot_return_platform=2;strcpy(slot_return_filename,"Same.gbc");
    slot_index[SLOT_FAVOURITES]=0;
    CHECK(Slot_SelectReturnCart() && slot_index[SLOT_FAVOURITES]==2);
    io_fail_rename=1;
    CHECK(!Slot_FavouriteKey() && slot_count==3 && !strcmp(slot_toast,"Could not save favourites"));
    io_fail_rename=0;
    retained=Slot_GetCache(0);stats=io_stat_calls;
    CHECK(Slot_FavouriteKey() && slot_count==2 && !strcmp(slot_toast,"Removed from favourites"));
    CHECK(retained && Slot_GetCache(0)==retained && io_stat_calls-stats==2);
    slot_index[SLOT_FAVOURITES]=0;CHECK(Slot_FavouriteKey() && slot_count==1);
    CHECK(Slot_FavouriteKey() && slot_platform==1 && slot_count==1);
    CHECK(!Slot_ScanFavourites()); /* The empty list takes precedence over the legacy file. */

    CHECK(f_open(&output,SLOT_FAVOURITE_FILE,FA_WRITE|FA_CREATE_ALWAYS)==FR_OK);
    for(i=0;i<MAX_files;i++){
        snprintf(path,sizeof(path),"/Games/GBA/Game %03u.gba\n",i);
        CHECK(Slot_WriteFavouriteLine(&output,path));
    }
    CHECK(Slot_WriteFavouriteLine(&output,"/Games/GB/Same.gb\n/Games/GBC/Same.gbc\n"));
    CHECK(f_close(&output)==FR_OK);
    slot_favourite_list_valid=0;
    slot_platform=SLOT_FAVOURITES;Slot_Scan();
    CHECK(slot_count==MAX_files+2 && !slot_warning);
    slot_index[SLOT_FAVOURITES]=MAX_files+1;Slot_Play();
    CHECK(!strcmp(mock_boot_name,"Same.gbc") && slot_count==MAX_files+2);
    f_unlink(SLOT_FAVOURITE_FILE);f_unlink(SLOT_FAVOURITE_BACKUP);f_unlink("/SYSTEM/FAVOURITES.TXT");
    f_unlink("/Games/GB/Same.gb");f_unlink("/Games/GBC/Same.gbc");
    slot_platform=0;slot_toast=0;slot_favourite_list_valid=0;
}
static void username_tests(void)
{
    uint16_t *before=malloc(240*160*2);unsigned x,y,changed=0;
    f_unlink("/USERNAME.TXT");strcpy(slot_username,"old");Slot_ReadUsername();CHECK(!slot_username[0]);
    put_file("/USERNAME.TXT","\xef\xbb\xbf  Frankie \r\nignored",23);Slot_ReadUsername();CHECK(!strcmp(slot_username,"Frankie"));
    put_file("/USERNAME.TXT","abcdefghijklmnop\n",17);Slot_ReadUsername();CHECK(!strcmp(slot_username,"abcdefghij"));
    slot_theme=2;slot_skeuo=1;slot_username[0]=0;Slot_BlankShelf();memcpy(before,slot_frame,240*160*2);
    Slot_ReadUsername();Slot_Clock();
    for(y=0;y<160;y++)for(x=0;x<240;x++)if(before[y*240+x]!=slot_frame[y*240+x])CHECK(x>=5 && x<69 && y>=144 && y<158); /* with the 1px edge */
    memcpy(before,slot_frame,240*160*2);
    slot_clock_visible=0;Slot_BlankShelf();
    for(y=0;y<160;y++)for(x=0;x<240;x++)if(before[y*240+x]!=slot_frame[y*240+x]){
        CHECK(x>=203 && x<235 && y>=144 && y<158);changed++;
    }
    CHECK(changed>0);slot_clock_visible=1;
    put_file("/USERNAME.TXT","J\xc3\xb6rg",5);Slot_ReadUsername();CHECK(!strcmp(slot_username,"J?rg"));
    put_file("/USERNAME.TXT","\nSECOND",7);Slot_ReadUsername();CHECK(!slot_username[0]);
    put_file("/USERNAME.TXT","\xff\xfeN\0",4);Slot_ReadUsername();CHECK(!slot_username[0]);
    io_fail_read=1;Slot_ReadUsername();CHECK(!slot_username[0] && !gfile.file);io_fail_read=0;
    f_unlink("/USERNAME.TXT");Slot_ReadUsername();free(before);
}
static void refinement_tests(void)
{
    unsigned i;
    Slot_ResumeNav(512,0,1,1);
    SlotNav_Tick(&slot_navigation,KEY_RIGHT,0);CHECK(slot_navigation.index==1);
    SlotNav_Tick(&slot_navigation,0,17);
    SlotNav_Tick(&slot_navigation,KEY_RIGHT,34);CHECK(slot_navigation.index==2);
    SlotNav_Tick(&slot_navigation,KEY_LEFT,51);CHECK(slot_navigation.index==1);
    SlotNav_Tick(&slot_navigation,KEY_LEFT,450);CHECK(slot_navigation.index==1);
    SlotNav_Tick(&slot_navigation,KEY_LEFT,451);CHECK(slot_navigation.index==0);
    SlotNav_Tick(&slot_navigation,0,468);
    for(i=0;i<90;i++)SlotNav_Tick(&slot_navigation,0,485+i*17);
    CHECK(slot_navigation.index==0 && !slot_navigation.offset && !slot_navigation.direction);
    Slot_ClearNav();SlotNav_Tick(&slot_navigation,KEY_RIGHT,3000);
    Slot_ResumeNav(512,0,1,1);SlotNav_Tick(&slot_navigation,KEY_RIGHT,3017);CHECK(slot_navigation.index==0);
    slot_platform=0;slot_index[0]=0;slot_wrap=1;slot_skeuo=1;Slot_Scan();
    /* GBA populated; GB empty; GBC missing. No cycling through blank shelves. */
    CHECK(!Slot_ChangeShelf(1));CHECK(slot_platform==0);
    f_mkdir("/Games/GBC");put_file("/Games/GBC/Test.gbc","G",1);
    io_shelf_opens=0;
    CHECK(Slot_ChangeShelf(1));CHECK(slot_platform==2 && slot_count==1);
    CHECK(io_shelf_opens==2); /* once to find its folders, once to list the games */
    CHECK(Slot_ChangeShelf(-1));CHECK(slot_platform==0);
    slot_skeuo=0;slot_config_dirty=1;CHECK(Slot_SaveConfig());slot_skeuo=1;Slot_ReadConfig();CHECK(slot_skeuo==0);
    Slot_About();CHECK(slot_redraw_top==0 && slot_redraw_bottom==160);
    {
        uint16_t *reference=malloc(240*160*2);unsigned style,theme,step,platform;char path[100];
        for(platform=1;platform<3;platform++) {
            snprintf(path,sizeof(path),"/Games/%s",slot_platform_names[platform]);f_mkdir(path);
            for(i=0;i<5;i++){snprintf(path,sizeof(path),"/Games/%s/Mould %u.%s",slot_platform_names[platform],i,platform==1?"gb":"gbc");put_file(path,"G",1);}
        }
        for(platform=0;platform<3;platform++) {
        slot_platform=platform;slot_index[platform]=0;Slot_Scan();
        for(style=0;style<2;style++)for(theme=0;theme<3;theme++) {
            slot_skeuo=style;slot_theme=theme;Slot_ResetCache();Slot_FillCache();
            slot_partial_motion=0;Slot_DrawShelf(0,0,0,0);
            memcpy(reference,slot_frame,240*160*2);
            for(i=0;i<2;i++) {
                Slot_DrawShelf(0,i?1:-1,0,0);
                CHECK(!memcmp(reference,slot_frame,240*160*2));
            }
            for(step=1;step<=16;step++) {
                int progress=(step<=8?1:-1)*(int)Slot_Ease((step-1)%8+1,8);
                slot_partial_motion=1;Slot_DrawShelf(0,progress,0,0);memcpy(reference,slot_frame,240*160*2);
                slot_partial_motion=0;Slot_DrawShelf(0,progress,0,0);
                CHECK(!memcmp(reference,slot_frame,240*160*2));
            }
        }
        }
        free(reference);
    }
}
static unsigned stream_steady_misses,stream_steady_frames;
static void draw_cache_tests(void)
{
    const uint16_t *left[5]={0},*right[5]={0},*saved[4];
    unsigned i;
    Slot_ResetCache();
    slot_platform=1;slot_partial_motion=0;
    for(i=1;i<5;i++){
        uint16_t *pixels=(uint16_t*)(SLOT_CACHE_BASE+i*SLOT_CACHE_STRIDE);
        memcpy(pixels,Slot_Fallback(1),104*112*2);
        right[i]=pixels;
        if(i<4)left[i+1]=pixels;
    }
    memcpy((void*)SLOT_CACHE_BASE,Slot_Fallback(1),104*112*2);
    left[1]=(const uint16_t*)SLOT_CACHE_BASE;
    Slot_DrawShelfCarts(right,0,128,0);
    memcpy(saved,slot_fast_source,sizeof(saved));
    Slot_DrawShelfCarts(left,0,128,0);
    for(i=0;i<4;i++)CHECK(slot_fast_source[i]==(saved[i]==right[4]?left[1]:saved[i]));
    Slot_DrawShelfCarts(right,0,128,0);
    for(i=0;i<4;i++)CHECK(slot_fast_source[i]==saved[i]);
    Slot_ResetCache();
}
static void mixed_draw_band_test(void)
{
    const uint16_t *short_carts[5]={0,0,slot_fallback_gba,0,0};
    const uint16_t *tall_carts[5]={0,0,slot_fallback_gbc,0,0};
    const unsigned short_platforms[5]={0,0,0,0,0};
    const unsigned tall_platforms[5]={0,0,2,0,0};
    uint16_t *expected=malloc(240*160*2);
    slot_platform=SLOT_FAVOURITES;slot_partial_motion=0;
    Slot_DrawShelfCarts(short_carts,short_platforms,32,0);
    memcpy(expected,slot_frame,240*160*2);
    Slot_DrawShelfCarts(tall_carts,tall_platforms,0,0);
    slot_partial_motion=1;
    Slot_DrawShelfCarts(short_carts,short_platforms,32,0);
    CHECK(slot_redraw_top==13 && !memcmp(expected,slot_frame,240*160*2));
    Slot_DrawShelfCarts(short_carts,short_platforms,32,0);
    CHECK(slot_redraw_top==44 && !memcmp(expected,slot_frame,240*160*2));
    {
        const char *messages[]={"Added to favourites","Removed from favourites"};
        unsigned i,y,width,left;
        for(i=0;i<2;i++) {
            width=strlen(messages[i])*6+20;left=(240-width)/2;
            slot_partial_motion=0;Slot_DrawShelfCarts(tall_carts,tall_platforms,128,0);
            Slot_Toast(messages[i]);Slot_PresentShelf();
            CHECK(!memcmp(slot_frame,VideoBuffer,240*160*2));
            memcpy(expected,VideoBuffer,240*160*2);
            slot_partial_motion=1;Slot_DrawShelfCarts(tall_carts,tall_platforms,0,0);Slot_PresentShelf();
            for(y=5;y<23;y++)CHECK(!memcmp(expected+y*240+left,VideoBuffer+y*240+left,width*2));
            CHECK(!memcmp(slot_frame,VideoBuffer,240*160*2));
        }
        slot_toast=0;slot_partial_motion=0;
        Slot_DrawShelfCarts(tall_carts,tall_platforms,0,0);Slot_PresentShelf();
        CHECK(memcmp(expected+5*240,VideoBuffer+5*240,18*240*2));
    }
    slot_partial_motion=0;
    free(expected);
    Slot_ResetCache();
}
static void streaming_tests(void)
{
    const char *names[3]={"ORBIT RUNNER","MOON POST","PRISM QUEST"};
    uint16_t *reference=malloc(SLOT_CACHE_PIXELS*2),*frame=malloc(240*160*2);
    unsigned platform,style,pumps,i;char name[110],path[220];
    for(platform=0;platform<3;platform++)for(style=0;style<2;style++) {
        Slot_ResetCache();slot_platform=platform;slot_skeuo=style;slot_count=1;slot_wrap=1;slot_index[platform]=0;
        snprintf(name,sizeof(name),"%s.%s",names[platform],platform==0?"gba":platform==1?"gb":"gbc");
        Launcher_StoreFileRecord(0,name,1);
        snprintf(path,sizeof(path),"/SYSTEM/SLOT/%s/%s/%s.bmp",style?"CARTS":"CARTS_FLAT",slot_platform_names[platform],names[platform]);
        CHECK(Slot_LoadBMP(path,reference,platform));
        io_max_read=0;Slot_RequestArtAround(0);
        CHECK(slot_art_active && !Slot_GetCache(0));CHECK(io_max_read==54);
        Slot_DrawShelf(0,0,0,0);memcpy(frame,slot_frame,240*160*2);
        pumps=0;cache_transfers=0;
        while(slot_art_active && pumps<10) {
            io_max_read=0;Slot_PumpArt();pumps++;
            CHECK(io_max_read<=slot_widths[platform]*SLOT_ART_ROWS*2);
            Slot_DrawShelf(0,0,0,0);
            if(slot_art_active) {
                CHECK(!Slot_GetCache(0));CHECK(cache_transfers==0); /* No partial PSRAM writes. */
                CHECK(!memcmp(frame,slot_frame,240*160*2));
            }
        }
        CHECK(pumps==(slot_heights[platform]+SLOT_ART_ROWS-1)/SLOT_ART_ROWS);
        CHECK(!slot_art_active && slot_art_file.file==0 && slot_art_changed);CHECK(cache_transfers==1);
        CHECK(Slot_GetCache(0) && !Slot_GetCache(0)->missing);
        CHECK(!memcmp(reference,Slot_CachedPixels(Slot_GetCache(0)),slot_widths[platform]*slot_heights[platform]*2));
        Slot_ResetCache();Slot_RequestArtAround(0);Slot_PumpArt();
        CHECK(slot_art_active);Slot_ResetCache();CHECK(!slot_art_active && !slot_art_file.file);
        Slot_RequestArtAround(0);pumps=0;
        while(slot_art_active && pumps++<10)Slot_PumpArt();
        CHECK(Slot_GetCache(0) && !Slot_GetCache(0)->missing);
        Slot_ResetCache();Slot_RequestArtAround(0);io_fail_read=1;Slot_PumpArt();io_fail_read=0;
        CHECK(!slot_art_active && !slot_art_file.file && Slot_GetCache(0)->missing);
        Slot_ResetCache();Slot_RequestArtAround(0);io_short_read=1;Slot_PumpArt();io_short_read=0;
        CHECK(!slot_art_active && !slot_art_file.file && Slot_GetCache(0)->missing);
    }
    /* A rapid jump cancels an irrelevant job and immediately services the new
       range. Native text fallback remains available for absent/malformed art. */
    Slot_ResetCache();slot_platform=0;slot_count=10;slot_skeuo=1;
    Launcher_StoreFileRecord(0,"ORBIT RUNNER.gba",1);
    for(i=1;i<10;i++){snprintf(name,sizeof(name),"Missing %u.gba",i);Launcher_StoreFileRecord(i,name,1);}
    Slot_RequestArtAround(0);CHECK(slot_art_active);Slot_RequestArtAround(5);
    CHECK(!slot_art_active && !slot_art_file.file && !Slot_GetCache(0));
    CHECK(Slot_GetCache(5) && Slot_GetCache(5)->missing);
    put_file("/SYSTEM/SLOT/CARTS/GBA/Missing 5.bmp","BM",2);
    Slot_ResetCache();Slot_RequestArtAround(5);
    CHECK(!slot_art_active && !slot_art_file.file && Slot_GetCache(5)->missing);
    /* A complete held-scroll/reversal run with the real cache, decoder and
       renderer. One chunk per displayed frame, as in the cartridge loop. */
    for(platform=0;platform<3;platform++)for(style=0;style<2;style++) {
        unsigned bytes,frame_number,ticks=0,misses=0;
        Slot_ResetCache();slot_platform=platform;slot_skeuo=style;slot_count=20;slot_wrap=1;slot_index[platform]=0;
        snprintf(path,sizeof(path),"/SYSTEM/SLOT/%s/%s/%s.bmp",style?"CARTS":"CARTS_FLAT",slot_platform_names[platform],names[platform]);
        bytes=read_file(path,(char*)reference,SLOT_CACHE_PIXELS*2);CHECK(bytes>54);
        for(i=0;i<20;i++) {
            snprintf(name,sizeof(name),"Stream %02u.%s",i,platform==0?"gba":platform==1?"gb":"gbc");
            Launcher_StoreFileRecord(i,name,1);
            snprintf(path,sizeof(path),"/SYSTEM/SLOT/%s/%s/Stream %02u.bmp",style?"CARTS":"CARTS_FLAT",slot_platform_names[platform],i);
            put_file(path,reference,bytes);
        }
        Slot_FillCache();Slot_ResumeNav(20,0,1,1);slot_navigation.previous=0;
        for(frame_number=0;frame_number<210;frame_number++) {
            unsigned selected,steps,held=frame_number<90?KEY_RIGHT:frame_number<180?KEY_LEFT:0;
            int pose,base,fraction,d;
            for(i=0;i<2;i++){ticks++;SlotNav_Tick(&slot_navigation,held,(unsigned)(((uint64_t)ticks*4389000)>>18));}
            Slot_NavSnapshot(&selected,&pose,&steps);slot_index[platform]=selected;
            base=(int)selected+(pose>>8);fraction=pose-(pose>>8)*256;
            if((frame_number>=20 && frame_number<85) || (frame_number>=115 && frame_number<175)) {
                for(d=-2;d<=2;d++) {
                    int relative=d*256-fraction,centre=Slot_CarouselCentre(platform,relative);
                    int half=Slot_ScaledExtent(slot_widths[platform],Slot_CarouselScale(relative))/2;
                    if(centre+half>0 && centre-half<240 && !Slot_GetCache(base+d))misses++;
                }
                stream_steady_frames++;
            }
            slot_partial_motion=frame_number!=0;Slot_DrawShelf(base,fraction,0,0);
            Slot_RequestArtAround(base+(fraction>=128));Slot_PumpArt();
            CHECK(slot_navigation.enabled); /* IO never controls navigation. */
        }
        stream_steady_misses+=misses;printf("Stream %u/%u: %u steady visible cache misses\n",platform,style,misses);
        CHECK(!misses);Slot_ResetCache();
    }
    free(reference);free(frame);
}

static void mixed_streaming_test(void)
{
    const char *names[]={"ORBIT RUNNER","MOON POST","PRISM QUEST"};
    const char *extensions[]={"gba","gb","gbc"};
    char path[160],line[100],bmp[SLOT_CACHE_PIXELS*2];
    unsigned i,ticks=0,misses=0;
    FIL list;
    CHECK(f_open(&list,SLOT_FAVOURITE_FILE,FA_WRITE|FA_CREATE_ALWAYS)==FR_OK);
    for(i=0;i<24;i++){
        unsigned platform=(i+1)%3,bytes;
        snprintf(path,sizeof(path),"/Games/%s/Mixed %02u.%s",slot_platform_names[platform],i,extensions[platform]);
        put_file(path,"G",1);
        snprintf(line,sizeof(line),"%s\n",path);CHECK(Slot_WriteFavouriteLine(&list,line));
        snprintf(path,sizeof(path),"/SYSTEM/SLOT/CARTS/%s/%s.bmp",slot_platform_names[platform],names[platform]);
        bytes=read_file(path,bmp,sizeof(bmp));CHECK(bytes>54);
        snprintf(path,sizeof(path),"/SYSTEM/SLOT/CARTS/%s/Mixed %02u.bmp",slot_platform_names[platform],i);
        put_file(path,bmp,bytes);
    }
    CHECK(f_close(&list)==FR_OK);
    slot_platform=SLOT_FAVOURITES;slot_favourite_list_valid=0;slot_index[slot_platform]=0;
    slot_skeuo=1;slot_wrap=1;slot_partial_motion=0;
    CHECK(Slot_ScanShelf(0,1) && slot_count==24 && Slot_GetCache(23) && Slot_GetCache(2));
    for(i=0;i<24;i++){Slot_RequestArtAround(0);Slot_PumpArt();}
    CHECK(Slot_GetCache(3) && Slot_GetCache(21));
    Slot_ResumeNav(slot_count,0,1,1);slot_navigation.previous=0;
    for(i=0;i<330;i++){
        unsigned j,index,steps,held=i<150?KEY_RIGHT:i<300?KEY_LEFT:0;
        int pose,base,fraction,d;
        /* Model a busy frame taking three VBlanks while the input timer runs. */
        for(j=0;j<3;j++){ticks++;SlotNav_Tick(&slot_navigation,held,(unsigned)(((uint64_t)ticks*4389000)>>18));}
        Slot_NavSnapshot(&index,&pose,&steps);
        base=(int)index+(pose>>8);fraction=pose-(pose>>8)*256;
        for(d=-2;d<=2;d++){
            int relative=d*256-fraction,centre=Slot_CarouselCentre(0,relative);
            unsigned cart=Slot_GamePlatform(Slot_Normalize(base+d));
            int width=Slot_ScaledExtent(slot_widths[cart],Slot_CarouselScale(relative));
            int left=centre-width/2;
            SlotCache *cache=Slot_GetCache(base+d);
            if(left+width>0 && left<240 && (!cache || cache->missing))misses++;
        }
        slot_partial_motion=i!=0;Slot_DrawShelf(base,fraction,0,0);Slot_PresentShelf();
        Slot_RequestArtAround(base+(fraction>=128));Slot_PumpArt();
    }
    printf("Mixed stream: %u visible cache misses across 330 frames\n",misses);
    CHECK(slot_navigation.steps>48 && !misses);
    Slot_ResetCache();slot_partial_motion=0;slot_favourite_list_valid=0;
    f_unlink(SLOT_FAVOURITE_FILE);
    for(i=0;i<24;i++){
        unsigned platform=(i+1)%3;
        snprintf(path,sizeof(path),"/Games/%s/Mixed %02u.%s",slot_platform_names[platform],i,extensions[platform]);f_unlink(path);
    }
}
__declspec(dllexport) unsigned Slot_HostStreamMisses(void){return stream_steady_misses;}
static void eject_tests(void)
{
    unsigned insert[64],i,rest,platform,reads,writes;
    for(platform=0;platform<3;platform++){
    slot_platform=platform;slot_index[platform]=0;slot_animations=1;slot_partial_motion=0;Slot_Scan();Slot_DrawShelf(0,0,0,0);rest=centre_hash();
    reads=io_read_calls;writes=io_write_calls;
    slot_title[0]=0; /* the loading names would sit over the frame compared below */
    capture_count=0;capture_motion=1;Slot_Play();capture_motion=0;
    CHECK(capture_count==SLOT_INSERT_FRAMES+1); /* Mock launch returns, then scans once. */
    CHECK(capture_reads[SLOT_INSERT_FRAMES-1]==reads && capture_writes[SLOT_INSERT_FRAMES-1]==writes);
    CHECK(mock_indicator_frame==SLOT_INSERT_FRAMES && mock_indicator_writes==writes);
    CHECK(!mock_indicator_active);
    CHECK(io_write_calls==writes+1);
    memcpy(insert,capture_hashes,sizeof(unsigned)*SLOT_INSERT_FRAMES);
    capture_count=0;capture_motion=1;slot_return_pending=1;eject_sounds=0;Slot_EjectReplay();capture_motion=0;
    CHECK(capture_count==1+SLOT_EJECT_HOLD_FRAMES+SLOT_EJECT_FRAMES);
    for(i=0;i<=SLOT_EJECT_HOLD_FRAMES;i++)CHECK(capture_hashes[i]==insert[SLOT_INSERT_FRAMES-1]);
    for(i=1;i<SLOT_EJECT_FRAMES;i++)CHECK(capture_hashes[SLOT_EJECT_HOLD_FRAMES+i]==insert[SLOT_INSERT_FRAMES-1-i]);
    CHECK(capture_hashes[capture_count-1]==rest);CHECK(!slot_return_pending);CHECK(eject_sounds==1);
    slot_animations=0;slot_return_pending=1;eject_sounds=0;Slot_EjectReplay();
    CHECK(centre_hash()==rest && !slot_return_pending && eject_sounds==1);
    }
}
__declspec(dllexport) unsigned Slot_HostStreamFrames(void){return stream_steady_frames;}
static void carousel_loop_tests(void)
{
    slot_platform=slot_last_platform=slot_last_shelf=0;slot_remember=1;
    slot_config_dirty=1;CHECK(Slot_SaveConfig());
    slot_config_dirty=1;io_write_calls=0;loop_calls=0;loop_active=1;native_menu_calls=0;
    if(!setjmp(loop_exit))Slot_Run();
    loop_active=0;Slot_CancelArt();
    CHECK(loop_calls==251);CHECK(slot_platform==0 && slot_count);CHECK(slot_navigation.steps==2);CHECK(!native_menu_calls);
    CHECK(io_write_calls==0);CHECK(slot_config_dirty);
    CHECK(slot_navigation.enabled);
    {
        unsigned platform;
        for(platform=1;platform<3;platform++){
            slot_platform=platform;Slot_Scan();
            strcpy(slot_return_filename,pFilename_buffer[0].filename);
            slot_return_platform=platform;slot_return_pending=1;
            slot_animations=0;eject_sounds=0;loop_calls=0;loop_active=1;
            if(!setjmp(loop_exit))Slot_Run();
            loop_active=0;Slot_CancelArt();
            CHECK(slot_platform==platform);CHECK(!slot_return_pending);CHECK(eject_sounds==1);
        }
    }
}
static void favourite_capacity_test(void)
{
    static const char *const extensions[]={"gba","gb","gbc"};
    char path[100];
    unsigned platform,i;
    FIL output;
    CHECK(f_open(&output,SLOT_FAVOURITE_FILE,FA_WRITE|FA_CREATE_ALWAYS)==FR_OK);
    for(platform=0;platform<3;platform++){
        for(i=0;i<=MAX_files;i++){
            snprintf(path,sizeof(path),"/Games/%s/Game %03u.%s",
                     slot_platform_names[platform],i,extensions[platform]);
            if(platform!=0)put_file(path,"G",1);
            if(i<MAX_files)CHECK(Slot_WriteFavouriteLine(&output,path) &&
                                 Slot_WriteFavouriteLine(&output,"\n"));
        }
        slot_platform=platform;Slot_Scan();
        CHECK(slot_count==MAX_files && slot_warning);
    }
    CHECK(f_close(&output)==FR_OK);
    slot_favourite_list_valid=0;slot_platform=SLOT_FAVOURITES;Slot_Scan();
    CHECK(slot_count==3*MAX_files && !slot_warning);
    CHECK(Slot_GamePlatform(0)==1 && Slot_GamePlatform(1)==0 && Slot_GamePlatform(2)==2);
    CHECK(!strcmp(Slot_GameFilename(3),"Game 001.gb"));
    CHECK(Slot_GamePlatform(slot_count-1)==2);
    CHECK(!strcmp(Slot_GameFilename(slot_count-1),"Game 511.gbc"));
}
static void warm_cache_tests(void)
{
    uint16_t bitmap[SLOT_CACHE_PIXELS];unsigned bytes,i,reads,transfers,valid=0;char path[160],name[32];
    slot_platform=0;slot_count=64;slot_index[0]=0;slot_skeuo=1;slot_wrap=1;
    bytes=read_file("/SYSTEM/SLOT/CARTS/GBA/ORBIT RUNNER.bmp",(char*)bitmap,sizeof(bitmap));CHECK(bytes>54);
    for(i=0;i<64;i++){
        snprintf(name,sizeof(name),"Warm %02u.gba",i);Launcher_StoreFileRecord(i,name,1);
        snprintf(path,sizeof(path),"/SYSTEM/SLOT/CARTS/GBA/Warm %02u.bmp",i);put_file(path,bitmap,bytes);
    }
    Slot_ResetCache();Slot_WarmCache();
    for(i=0;i<SLOT_CACHE_SLOTS;i++)valid+=slot_cache[i].valid!=0;CHECK(valid==32);
    reads=io_read_calls;transfers=cache_transfers;
    for(i=0;i<=8;i++){
        Slot_RequestArtAround(i);Slot_PumpArt();CHECK(!slot_art_active);
        Slot_RequestArtAround(-(int)i);Slot_PumpArt();CHECK(!slot_art_active);
    }
    CHECK(io_read_calls==reads && cache_transfers==transfers);
    Slot_ResetCache();slot_wrap=0;Slot_WarmCache();CHECK(Slot_GetCache(0) && Slot_GetCache(31) && !Slot_GetCache(32));
    Slot_ResetCache();slot_count=0;slot_wrap=1;
    /* Initial scan must not overwrite the visible splash while preparing. */
    memset(VideoBuffer,0x55,sizeof(mock_video));slot_initial_scan=1;Slot_ScanShelf(1,0);slot_initial_scan=0;
    for(i=0;i<240*160;i++)if(VideoBuffer[i]!=0x5555)break;CHECK(i==240*160);
    Slot_ResetCache();slot_count=0;
}
static void pro_ui_tests(void)
{
    unsigned i,x,y,changed;uint16_t before[240*160];
    slot_platform=0;slot_count=0;slot_chunky_font=0;slot_show_titles=0;
    memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
    for(i=1;i<=9;i++)mock_keys[i]=KEY_DOWN;
    mock_keys[i]=KEY_A;mock_keys[i+1]=KEY_B;Slot_SettingsMenu();
    CHECK(slot_chunky_font==1 && !slot_config_dirty);
    slot_chunky_font=0;CHECK(Slot_ReadConfigFile(SLOT_CONFIG));CHECK(slot_chunky_font==1);
    memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
    for(i=1;i<=10;i++)mock_keys[i]=KEY_DOWN;
    mock_keys[i]=KEY_A;mock_keys[i+1]=KEY_B;Slot_SettingsMenu();
    CHECK(slot_show_titles==1 && !slot_config_dirty);
    slot_show_titles=0;CHECK(Slot_ReadConfigFile(SLOT_CONFIG));CHECK(slot_show_titles==1);
    slot_chunky_font=0;slot_config_dirty=1;CHECK(Slot_SaveConfig());
    slot_chunky_font=1;CHECK(Slot_ReadConfigFile(SLOT_CONFIG) && !slot_chunky_font);slot_chunky_font=1;
#ifndef SLOT_X5 /* no in-game hooks on the X5, so no hotkey rows */
    /* The hotkey submenu applies/saves each change, with normal A and B roles. */
    gl_reset_on=1;slot_return_key=4;slot_menu_keys=12;
    memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
    mock_keys[1]=KEY_A;mock_keys[2]=KEY_DOWN;mock_keys[3]=KEY_A;
    mock_keys[4]=KEY_DOWN;mock_keys[5]=KEY_A;mock_keys[6]=KEY_B; /* Down steps over the heading */
    SlotEd_HotkeysMenu();
    CHECK(!gl_reset_on && slot_return_key==8 && slot_menu_keys==24 && !slot_config_dirty);
    gl_reset_on=1;slot_return_key=4;slot_menu_keys=12;
    CHECK(Slot_ReadConfigFile(SLOT_CONFIG));CHECK(!gl_reset_on && slot_return_key==8 && slot_menu_keys==24);
    gl_reset_on=1;slot_return_key=4;slot_menu_keys=12;slot_config_dirty=1;CHECK(Slot_SaveConfig());
#endif
    memset(mock_keys,0,sizeof(mock_keys));mock_event=0;native_menu_calls=0;
    #ifdef SLOT_X5
    for(i=1;i<=13;i++)mock_keys[i]=KEY_DOWN; /* the X5 has Set date too */
#else
    for(i=1;i<=12;i++)mock_keys[i]=KEY_DOWN;
#endif
    mock_keys[i]=KEY_A;mock_keys[i+1]=KEY_B;Slot_SettingsMenu();
    CHECK(native_menu_calls==1); /* Still reachable through its Settings link. */
    /* The optional font is exactly the native Unscii bitmap. */
    memset(slot_frame,0,240*160*2);Slot_Text("A",5,5,0x1234);
    for(y=0;y<8;y++)for(x=0;x<8;x++)
        CHECK(slot_frame[(7+y)*240+5+x]==((slot_unscii['A'-32][y]&(128>>x))?0x1234:0));
    CHECK(Slot_TextWidth("Testing")==56);slot_chunky_font=0;CHECK(Slot_TextWidth("Testing")==42);
    slot_count=1;slot_index[0]=0;
    Launcher_StoreFileRecord(0,"A very long title that needs to be cut off at the screen edge.gba",1);Slot_ReadTitle();
    for(i=0;i<2;i++){
        slot_chunky_font=i;slot_show_titles=0;slot_partial_motion=0;Slot_ResetCache();Slot_FillCache();
        Slot_DrawShelf(0,0,0,0);memcpy(before,slot_frame,sizeof(before));slot_show_titles=1;
        Slot_DrawShelf(0,0,0,0);changed=0;
        for(y=0;y<160;y++)for(x=0;x<240;x++)if(before[y*240+x]!=slot_frame[y*240+x]){
            CHECK(y>=128 && y<141);changed++;
        }
        CHECK(changed>10 && slot_redraw_bottom>=141);
        strcpy(slot_title,"Different title");slot_partial_motion=1;Slot_DrawShelf(0,0,0,0);
        memcpy(before,slot_frame,sizeof(before));slot_partial_motion=0;Slot_DrawShelf(0,0,0,0);
        CHECK(!memcmp(before,slot_frame,sizeof(before)));
    }
    slot_chunky_font=slot_show_titles=0;slot_count=0;Slot_ResetCache();
}
#include "theme_loader_cases.h"
#include "game_options_cases.h"
__declspec(dllexport) unsigned Slot_HostCheckCount(void){return checks;}
__declspec(dllexport) int main(int argc,char **argv)
{
    void *memory;if(argc!=2)return 2;snprintf(card_root,sizeof(card_root),"%s",argv[1]);
    memory=VirtualAlloc((void*)SLOT_FAVOURITE_BASE,0x09000000-SLOT_FAVOURITE_BASE,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if(memory!=(void*)SLOT_FAVOURITE_BASE){printf("Cannot map mock PSRAM\n");return 2;}
    slot_frame=(uint16_t*)pReadCache;f_mkdir("/SLOTADV");f_mkdir("/GBASYS");f_mkdir("/GBASYS/SLOT");f_mkdir("/SYSTEM");f_mkdir(SLOT_DIR);
    {
        unsigned char header[192]={0};header[0xb2]=0x96;
        CHECK(SlotEd_EmulatorReady(0) && !SlotEd_EmulatorReady(1));
        f_mkdir("/edgba");f_mkdir("/edgba/edapp");f_mkdir("/edgba/edapp/gb");f_mkdir("/edgba/edapp/gbc");
        put_file("/edgba/edapp/gb/app.gba",header,sizeof(header));
        put_file("/edgba/edapp/gbc/app.gba",header,sizeof(header));
        CHECK(SlotEd_EmulatorReady(1) && SlotEd_EmulatorReady(2));
        put_file("/edgba/edapp/gbc/another.gba",header,sizeof(header));CHECK(SlotEd_EmulatorReady(2));
        put_file("/edgba/edapp/gbc/app.gba","invalid",7);CHECK(!SlotEd_EmulatorReady(2));
        put_file("/edgba/edapp/gbc/app.gba",header,sizeof(header));
    }
    config_tests();image_tests();pro_ui_tests();scan_tests();favourite_tests();username_tests();refinement_tests();draw_cache_tests();mixed_draw_band_test();streaming_tests();mixed_streaming_test();eject_tests();carousel_loop_tests();warm_cache_tests();favourite_capacity_test();
    custom_theme_tests();game_options_tests();
    printf("Frontend host integration: %u checks, %u failed\n",checks,failed);
    VirtualFree(memory,0,MEM_RELEASE);return failed?1:0;
}

