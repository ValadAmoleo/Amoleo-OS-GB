/* slot. advance: cartridge shelves. One front end for every GBA cartridge;
   what differs is in platform/<cartridge>/cart.h and cart_front.h.
   GPL-3.0-or-later. */
#ifndef SLOT_FRONTEND_H
#define SLOT_FRONTEND_H
#include "slot_cart.h"
#include "slot_render.h"
#include "slot_format.h"
#include "slot_fast_cache.h"
#include "slot_timing.h"
#include "slot_transition.h"
#include CART_RETURN_HEADER
#include "slot_clock.h"
#include "slot_game_options_io.h"
/* What the launch in hand was given, for the adapters that pass it on. */
static unsigned slot_launch_reset,slot_launch_on; /* on: the X5's in-game features */
#define SLOT_DIR "/SYSTEM/SLOT"
#define SLOT_CONFIG CART_CONFIG_DIR "/SETTINGS.TXT"
#define SLOT_CONFIG_TMP CART_CONFIG_DIR "/SETTINGS.TMP"
#define SLOT_CONFIG_BAK CART_CONFIG_DIR "/SETTINGS.BAK"
#define SLOT_CACHE_BASE CART_CACHE_BASE
#define SLOT_CACHE_SLOTS CART_CACHE_SLOTS
#define SLOT_CACHE_STRIDE 0x6000
#define SLOT_STAGE (pReadCache+240*160*2)
#define SLOT_CACHE_PIXELS 12288
_Static_assert(SLOT_CACHE_BASE+SLOT_CACHE_STRIDE*SLOT_CACHE_SLOTS <= LAUNCHER_FILE_LIST_PSRAM_ADDRESS,"PSRAM overlap");
_Static_assert(240*160*2+SLOT_CACHE_STRIDE<=MAX_pReadCache_size,"EWRAM scratch overflow");
_Static_assert(104*112<=SLOT_CACHE_PIXELS && 120*96<=SLOT_CACHE_PIXELS,"Cartridge too big");
typedef struct { int index; unsigned valid, missing, kind; } SlotCache;
static SlotCache slot_cache[SLOT_CACHE_SLOTS];
/* Bound SD reads to 24 rows on every shelf. */
#define SLOT_ART_ROWS 24
static FIL slot_art_file EWRAM_BSS;
static uint16_t slot_art_pixels[120*SLOT_ART_ROWS] EWRAM_BSS __attribute__((aligned(4)));
#if CART_ART_STAGED
/* Dedicated job storage must never alias the live renderer's fast banks. */
static uint16_t slot_art_stage[SLOT_CACHE_PIXELS] EWRAM_BSS __attribute__((aligned(4)));
#endif
static unsigned slot_art_active,slot_art_bank,slot_art_row,slot_art_changed;
static void Slot_CancelArt(void)
{if(slot_art_active){f_close(&slot_art_file);slot_art_active=0;}}
static unsigned slot_index[SLOT_SHELF_COUNT];
static unsigned slot_return_key=SLOT_DEFAULT_RETURN_KEY,slot_menu_keys=SLOT_DEFAULT_MENU_KEYS;
static unsigned slot_animations=1,slot_wrap=1,slot_remember=1,slot_addon=1;
static unsigned slot_last_platform=0,slot_last_shelf,slot_config_dirty=0,slot_warning=0;
static unsigned slot_skipped=0,slot_scan_error=0;
static char slot_library[3][MAX_path_len] EWRAM_BSS;
static char slot_title[100] EWRAM_BSS;
static char slot_path[300] EWRAM_BSS;
static char slot_line[512] EWRAM_BSS;
static unsigned slot_scan_missing=0,slot_initial_scan;
static unsigned slot_count;
static const char *slot_toast;
static unsigned slot_start,slot_start_folder;
static unsigned slot_toast_start;
#include "slot_busy.h"
#include "slot_favourites.h"

#include "slot_theme_io.h"

static void Slot_ReadUsername(void)
{
    unsigned char data[64];UINT got;FRESULT result;
    slot_username[0]=0;
    if(f_open(&gfile,"/USERNAME.TXT",FA_READ)!=FR_OK)return;
    result=f_read(&gfile,data,sizeof(data),&got);f_close(&gfile);
    if(result==FR_OK)Slot_ParseUsername(data,got,slot_username);
}

static void Slot_Present(void)
{
    VBlankIntrWait();
    dmaCopy(slot_frame+slot_redraw_top*240,VideoBuffer+slot_redraw_top*240,(slot_redraw_bottom-slot_redraw_top)*240*2);
}
static void Slot_PresentShelf(void)
{
    const char *text=slot_toast;
    if(text && slot_redraw_top<23){
        int width=(int)Slot_TextWidth(text)+20;
        Slot_Rect((240-width)/2,5,width,18,Slot_CustomActive()?Slot_PanelGround():slot_theme==2?SLOT_RGB(232,228,220):SLOT_RGB(40,33,34));
        Slot_Centred(text,8,Slot_CustomActive()?Slot_PanelInk():Slot_Ink());
    }
    Slot_Present();
}

static void Slot_Toast(const char *message)
{
    slot_toast=message;
    slot_toast_start=slot_vblanks;
}
static void Slot_ResetCache(void)
{
    Slot_CancelArt();slot_art_changed=0;
    Slot_InvalidateFast();
    unsigned i; for(i=0;i<SLOT_CACHE_SLOTS;i++) { slot_cache[i].valid=0; slot_cache[i].index=-1; }
}
static int Slot_Normalize(int index)
{
    return Slot_IndexForCount(index,slot_count,slot_wrap);
}
static void Slot_Stem(unsigned index,char *out,unsigned size)
{
    char *dot;
    snprintf(out,size,"%s",Slot_GameFilename(index));
    dot=strrchr(out,'.'); if(dot) *dot=0;
}
#include "slot_shelves.h"
#include "slot_star.h"
#include "slot_busy_screen.h"
static void Slot_ReadTitle(void)
{
    slot_title[0]=0;
    if(slot_count) {
        char name[sizeof(slot_title)];
        Slot_Stem(slot_index[slot_platform],name,sizeof(name));
        Slot_PlainName(name,slot_title,sizeof(slot_title),0,0);
        if(!slot_title[0])snprintf(slot_title,sizeof(slot_title),"%s",name);
    }
}
#include "slot_art.h"
/* Show titles: a name wider than the screen pauses, scrolls to its end, pauses
   again and starts over. 1 px every 2 frames, 60-frame pauses. */
#define SLOT_TITLE_WIDTH 228
#define SLOT_TITLE_PAUSE 60
static unsigned slot_title_start,slot_title_offset;
static unsigned Slot_TitleShown(void)
{return slot_show_titles && slot_count && !slot_scan_error && !slot_warning && !slot_skipped;}
static unsigned Slot_TitleOverflow(void)
{
    unsigned width=strlen(slot_title)*(slot_chunky_font?8:6);
    return width>SLOT_TITLE_WIDTH?width-SLOT_TITLE_WIDTH:0;
}
static unsigned Slot_TitleScroll(void)
{
    unsigned over=Slot_TitleOverflow(),at;
    if(!over)return 0;
    at=(slot_vblanks-slot_title_start)%(over*2+SLOT_TITLE_PAUSE*2);
    if(at<SLOT_TITLE_PAUSE)return 0;
    at=(at-SLOT_TITLE_PAUSE)/2;
    return at>over?over:at;
}
static void Slot_DrawTitle(void)
{
    int x,plate;
    slot_title_offset=Slot_TitleScroll();
    slot_plate=CART_HAS_TITLE_PLATE;plate=Slot_PlateShown();
    Slot_BackgroundRange(plate?127:128,141);
    slot_scrolling_text=1;
    x=Slot_TitleOverflow()?6-(int)slot_title_offset:(240-(int)Slot_TextWidth(slot_title))/2;
    if(plate)Slot_EdgedText(slot_title,x,128);
    else Slot_Text(slot_title,x,128,Slot_Ink());
    slot_scrolling_text=0;slot_plate=0;
}
static void Slot_DrawShelf(int centre_index,int progress,int drop,unsigned ticks)
{
    const uint16_t *sources[5]={0};
    unsigned kinds[5]={0};
    int d;
    slot_plate=CART_HAS_TITLE_PLATE;
    for(d=-2;d<=2;d++) {
        if((d==0 || (slot_count>1 && !drop)) && Slot_Normalize(centre_index+d)>=0) {
            SlotCache *cache=Slot_GetCache(centre_index+d);
            kinds[d+2]=cache?cache->kind:Slot_GamePlatform(Slot_Normalize(centre_index+d));
            sources[d+2]=cache?Slot_CachedPixels(cache):Slot_Fallback(kinds[d+2]);
        }
    }
    Slot_DrawShelfCarts(sources,kinds,progress,drop);
    if(!slot_partial_motion || drop)Slot_Chrome(slot_count,slot_index[slot_platform],drop?0:slot_title,ticks,
                slot_scan_error?"SD read error: restart to retry":slot_warning?(slot_platform==SLOT_FAVOURITES?"More favourites on the card":"512 game limit: more files exist"):
                slot_skipped?"Skipped long names: see guide":0);

    if(!drop && Slot_TitleShown()){
        int top=slot_redraw_top,bottom=slot_redraw_bottom;
        Slot_DrawTitle();
        slot_redraw_top=top<128?top:128;slot_redraw_bottom=bottom>141?bottom:141;
    }
    slot_plate=0;
}
#include "slot_config.h"
static void Slot_Message(const char *title,const char *line)
{
    Slot_Background(); Slot_Centred(title,62,Slot_Ink()); Slot_Centred(line,82,Slot_Ink()); Slot_Present();
}
static void Slot_ScanBlank(void){if(!slot_busy){Slot_BlankShelf();Slot_Present();}}
/* To another folder of this system, each keeping its place. */
static void Slot_EnterFolder(unsigned next)
{
    slot_shelf_index[slot_platform][slot_shelf[slot_platform]]=slot_index[slot_platform];
    slot_shelf[slot_platform]=next;slot_index[slot_platform]=slot_shelf_index[slot_platform][next];
}
/* While Up/Down step into another system: 1 for its first folder, -1 its last. */
static int slot_enter_from;
/* skip_empty: 1 leaves the shelf alone if there is nothing to show; 2 the same,
   while stepping from system to system. */
static unsigned Slot_ScanShelf(unsigned show_blank,unsigned skip_empty)
{
    FRESULT result;
    SetPSRampage(0);
    slot_count=0; slot_warning=0; slot_skipped=0; slot_scan_error=0;slot_scan_missing=0;
    if(slot_initial_scan)show_blank=0;
    if(show_blank && !skip_empty){Slot_ScanBlank();show_blank=0;}
    if(slot_platform==SLOT_FAVOURITES){
        Slot_SetFolder();
        slot_count=Slot_ScanFavourites();
        if(CART_SPINS_ON_FAVOURITES && skip_empty==2 && slot_busy && slot_count)Slot_Busy(1);
        goto done;
    }
    result=Slot_ListShelves();
    slot_scan_missing=Slot_FileMissing(result);
    if(result!=FR_OK) { slot_scan_error=!slot_scan_missing; slot_shelf_total=0; Slot_SetFolder(); goto done; }
    if(skip_empty && !slot_shelf_total)return 0;
    if(slot_enter_from)Slot_EnterFolder(slot_enter_from>0?0:slot_shelf_total-1);
    #if CART_RETURN_HAS_PATH
    if(slot_return_pending && slot_platform==slot_return_platform)Slot_ReturnShelf();
#endif
    if(slot_busy && (skip_empty || CART_FOLDER_SPINS_TWICE))Slot_Busy(1);
    Slot_SetFolder();
    result=f_opendir(&dir,slot_folder);
    if(result!=FR_OK) { slot_scan_error=!Slot_FileMissing(result); goto done; }
    while(1) {
        result=f_readdir(&dir,&fileinfo);
        if(result!=FR_OK || !fileinfo.fname[0]) break;
        const char *name=fileinfo.fname;
        unsigned size=fileinfo.fsize;
        char folder_name[104];
        Slot_BusyTick();
        if(Slot_Hidden(&fileinfo)) continue;
        if(fileinfo.fattrib&AM_DIR) {
            /* Without a named shelf these folders are the shelves. */
            if(!slot_shelf_total || !slot_shelf_names[slot_shelf[slot_platform]][0])continue;
            if(strlen(name)+4>=sizeof(pFilename_temp.filename)) { slot_skipped++; continue; }
            snprintf(folder_name,sizeof(folder_name),"%.99s%s",name,
                     slot_platform==0?".gba":slot_platform==1?".gb":".gbc");
            name=folder_name;size=SLOT_FOLDER_ENTRY;
        } else {
            if(!Slot_IsRom(name,slot_platform))continue;
            if(strlen(name)>=sizeof(pFilename_temp.filename)) { slot_skipped++; continue; }
        }
        if(slot_count>=MAX_files) { slot_warning=1; continue; }
        if(show_blank){Slot_ScanBlank();show_blank=0;}
        Launcher_StoreFileRecord(slot_count++,name,size);
    }
    if(result!=FR_OK) slot_scan_error=1;
    f_closedir(&dir);
    Sort_file(slot_count);
 done:
    if(skip_empty && !slot_count && !slot_scan_error)return 0;
    if(show_blank){Slot_ScanBlank();}
    Slot_ResetCache();
    if(slot_index[slot_platform]>=slot_count)
        slot_index[slot_platform]=slot_platform==SLOT_FAVOURITES && slot_count?slot_count-1:0;
    folder_total=0; game_total_SD=slot_platform==SLOT_FAVOURITES?0:slot_count; recents_view_active=0;
    if(slot_platform!=SLOT_FAVOURITES){
        snprintf(currentpath,sizeof(currentpath),"%s",slot_folder);
        f_chdir(currentpath);
    }
    Slot_LoadStars();
    /* At rest only the selected cart and its immediate neighbours are visible. */
    Slot_ReadTitle();Slot_WarmCache();
    return 1;
}
static void Slot_Scan(void){Slot_ScanShelf(1,0);}
static unsigned Slot_ChangeShelf(int direction)
{
    unsigned original=slot_platform,n;
    unsigned count=slot_count,warning=slot_warning,skipped=slot_skipped;
    unsigned error=slot_scan_error,missing=slot_scan_missing;
    Slot_ClearNav();
    for(n=1;n<SLOT_SHELF_COUNT;n++) {
        slot_platform=(original+(direction>0?n:SLOT_SHELF_COUNT-n))%SLOT_SHELF_COUNT;
        if(slot_enter_from && slot_platform==SLOT_FAVOURITES)continue;
        Slot_Busy(0);
        if(Slot_ScanShelf(1,2)) {
            if(slot_platform!=SLOT_FAVOURITES)slot_last_platform=slot_platform;
            slot_config_dirty=1;slot_busy=0;return 1;
        }
    }
    slot_busy=0;
    slot_platform=original;slot_count=count;slot_warning=warning;slot_skipped=skipped;
    slot_scan_error=error;slot_scan_missing=missing;
    /* The skipped systems replaced the folder list: read this one again. */
    if(original!=SLOT_FAVOURITES)Slot_ListShelves();
    Slot_SetFolder();
    return 0;
}
/* Up/Down: the next folder, and past a system's last the first of the next system, so
   that they reach every folder. Round to the same system when no other has games. */
static unsigned Slot_ChangeFolder(int direction)
{
    unsigned now,moved;
    if(slot_platform==SLOT_FAVOURITES)return 0;
    now=slot_shelf[slot_platform];
    if(direction>0?now+1>=slot_shelf_total:!now) {
        slot_enter_from=direction;moved=Slot_ChangeShelf(direction);slot_enter_from=0;
        if(moved)return 1;
    }
    if(slot_shelf_total<2)return 0;
    Slot_ClearNav();
    Slot_EnterFolder((now+(direction>0?1:slot_shelf_total-1))%slot_shelf_total);
    slot_config_dirty=1;Slot_Busy(1);Slot_Scan();slot_busy=0;return 1;
}
static unsigned Slot_ShowFavourites(void)
{
    unsigned original=slot_platform,count=slot_count,warning=slot_warning,skipped=slot_skipped;
    unsigned error=slot_scan_error,missing=slot_scan_missing;
    slot_platform=SLOT_FAVOURITES;
    Slot_Busy(0);
    if(Slot_ScanShelf(1,1)){slot_config_dirty=1;slot_busy=0;return 1;}
    slot_busy=0;
    slot_platform=original;slot_count=count;slot_warning=warning;slot_skipped=skipped;
    slot_scan_error=error;slot_scan_missing=missing;
    Slot_SetFolder();
    return 0;
}
static unsigned Slot_FavouriteKey(void)
{
    unsigned removed,index=slot_index[slot_platform];
    unsigned platform=Slot_GamePlatform(index);
    const char *message=Slot_ToggleFavourite(index,&removed);
    if(removed && slot_platform==SLOT_FAVOURITES){
        Slot_ClearNav();
        if(slot_favourite_list_valid){
            unsigned i;
            slot_count=--slot_favourite_count;
            memmove(slot_favourite_order+index,slot_favourite_order+index+1,
                    (slot_count-index)*sizeof(*slot_favourite_order));
            for(i=0;i<SLOT_CACHE_SLOTS;i++)if(slot_cache[i].valid){
                if(slot_cache[i].index==(int)index)slot_cache[i].valid=0;
                else if(slot_cache[i].index>(int)index)slot_cache[i].index--;
            }
            if(index>=slot_count)slot_index[slot_platform]=slot_count?slot_count-1:0;
        }else Slot_ScanShelf(CART_BLANKS_ON_UNFAVOURITE,0);
        if(!slot_count){
            slot_platform=slot_last_platform=platform;
            Slot_ScanShelf(CART_BLANKS_ON_UNFAVOURITE,0);
            if(!slot_count)Slot_ChangeShelf(1);
        }
        slot_config_dirty=1;
        if(slot_remember)Slot_SaveConfig();
        Slot_Toast(message);
        return 1;
    }
    Slot_LoadStars();
    {
        unsigned i;
        for(i=0;i<SLOT_CACHE_SLOTS;i++)if(slot_cache[i].valid && slot_cache[i].index==(int)index){
            slot_cache[i].valid=0;Slot_InvalidateFastSource(Slot_CachedPixels(&slot_cache[i]));
        }
    }
    Slot_FillCache();
    Slot_Toast(message);
    return 0;
}
#include "slot_shoulder.h"
/* The game's title, and the version when it isn't the original, above the
   cartridge. Drawn into the last insert frame: the card is busy after it. */
static void Slot_LoadingNames(void)
{
    char lines[3][37];
    const char *text=slot_title;
    unsigned count=0,version_line=3,i,width=0,columns=slot_chunky_font?28:36;
    int y;
    while(*text && count<2) {
        unsigned length=strlen(text),cut=length;
        if(length>columns) {
            cut=columns;
            while(cut && text[cut]!=' ') cut--;
            if(!cut) cut=columns;
        }
        snprintf(lines[count++],sizeof(lines[0]),"%.*s",(int)cut,text);
        text+=cut;
        while(*text==' ') text++;
    }
    if(slot_launch_version && slot_launch_version<slot_version_count) {
        char label[SLOT_SHELF_NAME];
        Slot_PlainName(slot_version_names[slot_launch_version],label,sizeof(label),1,0);
        if(label[0]) {
            version_line=count;
            snprintf(lines[count++],sizeof(lines[0]),"%.*s",(int)columns,label);
        }
    }
    if(!count) return;
    for(i=0;i<count;i++) if(Slot_TextWidth(lines[i])>width) width=Slot_TextWidth(lines[i]);
    y=55-(int)count*13;
    if(Slot_TitleShown()) Slot_BackgroundRange(128,141); /* not twice */
    Slot_Rect(120-(int)width/2-6,y-3,width+12,count*13+5,SLOT_RGB(36,36,41));
    for(i=0;i<count;i++)
        Slot_Centred(lines[i],y+(int)i*13,i==version_line?SLOT_RGB(181,183,177):0x7fff);
    slot_redraw_top=0; slot_redraw_bottom=160;
}
static void Slot_ShowVersion(unsigned index,unsigned version);
/* The cartridge loads the game: it returns only if it could not. */
static void Cart_Launch(unsigned index,unsigned version);
static void Slot_Play(void)
{
    unsigned frame,start,sounded=0,index;
    if(!slot_count) return;
    index=slot_index[slot_platform];
    if(slot_launch_version)Slot_ShowVersion(slot_index[slot_platform],slot_launch_version);
    Slot_ClearNav();
    /* Start from the displayed cache. Card access belongs after the insert. */
    if(slot_animations) {
        /* The first frame is a full repaint: the versions leave text at the top. */
        slot_partial_motion=0;start=slot_vblanks;
        do {
            unsigned elapsed=slot_vblanks-start+1;
            if(!sounded && elapsed>=SLOT_INSERT_FRAMES-6){UIAudio_PlaySfx(UI_SFX_LAUNCH);sounded=1;}
            frame=elapsed>=SLOT_INSERT_FRAMES?256:elapsed*256/SLOT_INSERT_FRAMES;
            Slot_DrawShelf(slot_index[slot_platform],0,frame,0);
            if(frame==256)Slot_LoadingNames();
            Slot_Present();UIAudio_Update();
            slot_partial_motion=1;
        }while(frame<256);
        slot_partial_motion=0;
    } else {UIAudio_PlaySfx(UI_SFX_LAUNCH);Slot_DrawShelf(slot_index[slot_platform],0,256,0);Slot_LoadingNames();Slot_Present();}
    Cart_Launch(index,slot_launch_version);
}
static unsigned Slot_RefreshClock(void);
#include "slot_start.h"
#include "slot_help.h"
#include "slot_appearance.h"
static unsigned slot_menu_version;
#define Slot_MenuPlatform() Slot_GamePlatform(slot_index[slot_platform])
/* The copy the game options are showing; each keeps its own features and save type. */
static unsigned Slot_OptionsPath(char path[256])
{
    char target[MAX_path_len];int n;
    if(!slot_count)return 0;
    if(!Slot_Target(slot_index[slot_platform],slot_menu_version,target))return 0;
    n=snprintf(path,256,"%s",target);
    return n>0 && n<256;
}
#include CART_FRONT_HEADER
#include "slot_box_open.h"
#include "slot_game_info.h"
#include "slot_game_menu.h"
#include "slot_letters.h"
static void Slot_ShowAbout(void)
{
    unsigned armed=0;
    Slot_About();
    Cart_AboutExtra();
    Slot_Present();
    while(1) {
        VBlankIntrWait();UIAudio_Update();scanKeys();
        if(Slot_DialogCanClose(&armed,keysHeld(),keysDown()))return;
    }
}
#include "slot_settings_menu.h"
static unsigned Slot_RefreshClock(void)
{
    unsigned char time[3];char next[6];unsigned hh,mm;
    rtc_enable();rtc_gettime(time);rtc_disenable();
    hh=UNBCD(time[0]&0x3f);mm=UNBCD(time[1]&0x7f);
    if(hh>23 || mm>59)strcpy(next,"--:--");else snprintf(next,sizeof(next),"%02u:%02u",hh,mm);
    {unsigned theme=slot_theme;Slot_ApplyTimeTheme(next);
     if(!strcmp(next,slot_time) && theme==slot_theme)return 0;}
    memcpy(slot_time,next,6);return 1;
}

#include "slot_split.h"
static void Slot_EjectReplay(void)
{
    unsigned start,elapsed,frame;
    Slot_ClearNav();slot_partial_motion=0;
    Slot_DrawShelf(slot_index[slot_platform],0,256,0);Slot_Present();
#ifdef __arm__
    Slot_FadeIn();
#endif
    if(slot_animations) {
        start=slot_vblanks;
        while(slot_vblanks-start<SLOT_EJECT_HOLD_FRAMES){VBlankIntrWait();UIAudio_Update();}
        UIAudio_PlaySfx(UI_SFX_EJECT);start=slot_vblanks;
        do {
            elapsed=slot_vblanks-start+1;
            frame=elapsed>=SLOT_EJECT_FRAMES?0:(SLOT_EJECT_FRAMES-elapsed)*256/SLOT_EJECT_FRAMES;
            Slot_DrawShelf(slot_index[slot_platform],0,frame,0);Slot_Present();UIAudio_Update();
        }while(frame);
    } else {UIAudio_PlaySfx(UI_SFX_EJECT);Slot_DrawShelf(slot_index[slot_platform],0,0,0);Slot_Present();}
    slot_return_pending=0;
    /* The Select that requested the reboot must not enter another UI action. */
    scanKeys();
}
/* The cart that launched the running file: itself, or one of its versions. */
static unsigned Slot_ReturnMatches(unsigned i)
{
    if(Slot_GamePlatform(i)!=slot_return_platform)return 0;
#if CART_RETURN_HAS_PATH
    char game[MAX_path_len];
    if(Slot_GameFolder(i,game) && Slot_Within(slot_return_path,game))return 1;
#endif
    return !strcasecmp(Slot_GameFilename(i),slot_return_filename);
}
static unsigned Slot_SelectReturnCart(void)
{
    unsigned i=slot_index[slot_platform];
    if(i>=slot_count || !Slot_ReturnMatches(i)){
        for(i=0;i<slot_count;i++)if(Slot_ReturnMatches(i))break;
    }
    if(i==slot_count)return 0;
    slot_index[slot_platform]=i;Slot_ReadTitle();Slot_FillCache();
    return 1;
}
static void Slot_Run(void)
{
    unsigned redraw=1,nav_index,steps,ejected=0;int pose=0,last_pose=0,last_base=0;
    slot_frame=(uint16_t*)pReadCache;slot_platform=0;slot_toast=0;slot_favourite_list_valid=0;
    Cart_BootNotes();
    gl_show_Thumbnail=LAUNCHER_VIEW_LIST;launcher_sounds_enabled=1;gl_reset_on=1;
    Slot_ReadUsername();Slot_ReadConfig();Slot_ReadCustomTheme();Slot_RefreshClock();
    if(!slot_return_pending)Slot_ApplyStart();
    if(slot_return_pending)
        slot_platform=slot_last_shelf==SLOT_FAVOURITES?SLOT_FAVOURITES:slot_return_platform;
#if defined(__arm__) && CART_WARMS_BEHIND_SPLASH
    /* Keep the splash visible while the directory and the decoded cache warm.
       ROM-return starts black and uses the same prepared cache before eject. */
    slot_initial_scan=1;
#endif
    Slot_Scan();setRepeat(10,4);
    if(slot_return_pending) {
        slot_return_pending=Slot_SelectReturnCart();
        if(slot_platform==SLOT_FAVOURITES && !slot_return_pending){
            slot_platform=slot_return_platform;Slot_Scan();
            slot_return_pending=Slot_SelectReturnCart();
        }
    }
    if(!slot_count && !Slot_ChangeShelf(1) && slot_platform==SLOT_FAVOURITES){
        slot_platform=slot_last_platform;Slot_ScanShelf(CART_BLANKS_ON_UNFAVOURITE,0);
    }
#if defined(__arm__) && CART_WARMS_BEHIND_SPLASH
    slot_initial_scan=0;
    if(!slot_return_pending)Slot_FadeBlack();
#endif
    if(!slot_count){Slot_BootDone();Slot_Empty(slot_platform==SLOT_FAVOURITES?"Favourites":slot_library[slot_platform],slot_scan_error?"SD read error":0);}
    else if(slot_return_pending){Slot_EjectReplay();ejected=1;}
    else Slot_DrawShelf(slot_index[slot_platform],0,0,0);
    Slot_BootDone();
    Slot_PresentShelf();
#ifdef __arm__
    if(!ejected)Slot_FadeIn();
#endif
    redraw=0;last_base=(int)slot_index[slot_platform];
    Slot_ResumeNav(slot_count,slot_index[slot_platform],slot_wrap,slot_animations);
    while(1) {
        unsigned down,art_changed=slot_art_changed,save_shelf=0;int base,fraction,modal=0;
        slot_art_changed=0;
        UIAudio_Update();scanKeys();down=keysDown();
        Slot_NavSnapshot(&nav_index,&pose,&steps);
        if(slot_index[slot_platform]!=nav_index){slot_index[slot_platform]=nav_index;slot_config_dirty=1;Slot_ReadTitle();slot_title_start=slot_vblanks;}
        if(slot_vblanks%60==0 && Slot_RefreshClock())redraw=1;
        if(slot_toast && slot_vblanks-slot_toast_start>=60){slot_toast=0;redraw=1;}
        /* Persist shelf switches, while leaving horizontal movement free of writes. */
        unsigned shoulder=Slot_ShoulderKeys(down,keysHeld());
        if(shoulder) {
            save_shelf=(shoulder&2) && slot_remember;
            modal=1;
        } else if(down&(KEY_UP|KEY_DOWN)) {
            slot_toast=0;
            Slot_CancelArt();Slot_ClearNav();
            save_shelf=Slot_ChangeFolder(down&KEY_UP?-1:1) && slot_remember;
            modal=1;
        } else if(down&KEY_START) {
            slot_toast=0;
            Slot_CancelArt();Slot_ClearNav();Slot_SettingsMenu();modal=1;
        } else if(down&KEY_A) {slot_toast=0;if(Slot_PickVersion())Slot_Play();modal=1;}
        else if(CART_B_CLEARS_NOTICE && (down&KEY_B))slot_toast=0;
        if(modal){Slot_ReadTitle();slot_title_start=slot_vblanks;Slot_ResumeNav(slot_count,slot_index[slot_platform],slot_wrap,slot_animations);nav_index=slot_index[slot_platform];pose=0;redraw=1;}
        base=(int)nav_index+(pose>>8);fraction=pose-(pose>>8)*256;
        if(redraw || art_changed || pose!=last_pose || base!=last_base) {
            slot_partial_motion=!redraw;
            if(!slot_count)Slot_Empty(slot_platform==SLOT_FAVOURITES?"Favourites":slot_library[slot_platform],slot_scan_error?"SD read error":0);
            else Slot_DrawShelf(base,fraction,0,0);
            Slot_PresentShelf();slot_partial_motion=0;redraw=0;last_pose=pose;last_base=base;
        } else if(Slot_TitleShown() && Slot_TitleScroll()!=slot_title_offset){
            Slot_DrawTitle();Slot_Present(); /* only rows 128..140 are copied */
        } else VBlankIntrWait();
        if(CART_SAVES_SHELF_AT_ONCE && save_shelf && !Slot_SaveConfig()){
            Slot_Toast("Could not remember shelf");redraw=1;
        }
        /* Keep the prefetch window centred on the animated pose. */
        Slot_RequestArtAround(base+(fraction>=128));Slot_PumpArt();
    }
}
#endif
