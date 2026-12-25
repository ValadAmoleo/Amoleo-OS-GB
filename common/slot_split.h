#ifndef SLOT_SPLIT_H
#define SLOT_SPLIT_H

/* A on a game with other versions: the cartridge lifts and splits into one per
   version, each named. Left/Right chooses, A or Down drops that one in, Up or B
   closes it, and Select opens that copy's own menu where it has one. */
#define SLOT_SPLIT_FRAMES 12
#define SLOT_SPLIT_BANKS 5
static unsigned Slot_VersionMenu(unsigned version); /* slot_game_menu.h */
_Static_assert(SLOT_SPLIT_BANKS<=SLOT_CACHE_SLOTS,"Version art needs cache banks");

/* The first of the three versions on screen. */
static unsigned Slot_SplitFirst(unsigned chosen)
{
    unsigned first;
    if(slot_version_count<=3)return 0;
    first=chosen?chosen-1:0;
    return first+3>slot_version_count?slot_version_count-3:first;
}

static unsigned slot_split_start; /* when the names on screen began to scroll */

/* How far a name has scrolled, as the shelf's title does: pause, scroll to the
   end at 1 px every 2 frames, pause, start over. */
static int Slot_SplitOffset(const char *text,int w)
{
    unsigned over,at,scrolling=slot_scrolling_text;
    int width;
    slot_scrolling_text=1;width=(int)Slot_TextWidth(text);slot_scrolling_text=scrolling;
    if(width<=w)return 0;
    over=(unsigned)(width-w);
    at=(slot_vblanks-slot_split_start)%(over*2+SLOT_TITLE_PAUSE*2);
    if(at<SLOT_TITLE_PAUSE)return 0;
    at=(at-SLOT_TITLE_PAUSE)/2;
    return (int)(at>over?over:at);
}
/* A line in the chosen font, centred in a column; one too wide scrolls in it. */
static void Slot_SplitText(const char *text,int x,int w,int y,uint16_t colour)
{
    int width;
    slot_scrolling_text=1;width=(int)Slot_TextWidth(text);
    slot_clip_left=x;slot_clip_right=x+w;
    Slot_Text(text,width<=w?x+(w-width)/2:x-Slot_SplitOffset(text,w),y,colour);
    slot_clip_left=0;slot_clip_right=240;slot_scrolling_text=0;
}

/* Where the three (or two) cartridges stand when fully split. */
typedef struct {unsigned shown;int w,h,centre,gap,left;} SlotSplitLayout;
static SlotSplitLayout Slot_SplitLayout(unsigned platform)
{
    SlotSplitLayout at;
    at.shown=slot_version_count<3?slot_version_count:3;
    at.w=at.shown==2?(platform==0?106:76):(platform==0?74:60);
    at.h=(int)slot_heights[platform]*at.w/(int)slot_widths[platform];
    at.centre=platform==0?66:62;
    at.gap=at.shown==2?10:5;
    at.left=120-((int)at.shown*at.w+((int)at.shown-1)*at.gap)/2;
    return at;
}
/* The game's title above and each version's name below. Returns whether any of
   them is too long for its space. Drawn over a clean background each time. */
static unsigned Slot_SplitNames(unsigned platform,unsigned chosen)
{
    SlotSplitLayout at=Slot_SplitLayout(platform);
    unsigned first=Slot_SplitFirst(chosen),i,moving;
    const int y=at.centre+at.h/2+4,w=at.w+at.gap-2;
    Slot_BackgroundRange(4,15);
    Slot_BackgroundRange(y-2,y+13);
    Slot_SplitText(slot_title,6,228,3,Slot_Ink());
    slot_scrolling_text=1;moving=Slot_TextWidth(slot_title)>228;slot_scrolling_text=0;
    for(i=first;i<first+at.shown;i++) {
        int x=at.left+(int)(i-first)*(at.w+at.gap)-(at.gap-2)/2;
        char label[SLOT_SHELF_NAME];
        Slot_VersionLabel(slot_version_names[i],label,sizeof(label));
        if(i==chosen)Slot_Rect(x,y-2,w,15,SLOT_RGB(36,36,41));
        Slot_SplitText(label,x+3,w-6,y,i==chosen?0x7fff:Slot_Ink());
        slot_scrolling_text=1;if((int)Slot_TextWidth(label)>w-6)moving=1;slot_scrolling_text=0;
    }
    return moving;
}

/* A version's cartridge, drawn into a cache bank: its own label art where the
   card has it (named after its ROM), otherwise the original's. A folder named
   for a region, such as [Japan], flies that flag. */
static const uint16_t *Slot_VersionArt(unsigned index,unsigned version,unsigned bank)
{
    uint16_t *pixels=(uint16_t*)(SLOT_CACHE_BASE+bank*SLOT_CACHE_STRIDE);
    unsigned platform=Slot_GamePlatform(index),kind=0;
    slot_cache[bank].valid=0;
    if(version && version<slot_version_count) {
        char *dot;
        snprintf(slot_line,sizeof(slot_line),"%s",slot_version_files[version]);
        dot=strrchr(slot_line,'.');if(dot)*dot=0;
        snprintf(slot_path,sizeof(slot_path),SLOT_DIR "/%s/%s/%s.bmp",slot_skeuo?"CARTS":"CARTS_FLAT",slot_platform_names[platform],slot_line);
        kind=Slot_LoadBMP(slot_path,pixels,platform);
    }
    Slot_Stem(index,slot_line,sizeof(slot_line));
    if(!kind) {
        snprintf(slot_path,sizeof(slot_path),SLOT_DIR "/%s/%s/%s.bmp",slot_skeuo?"CARTS":"CARTS_FLAT",slot_platform_names[platform],slot_line);
        kind=Slot_LoadBMP(slot_path,pixels,platform);
        if(!kind)Slot_LoadFallback(pixels,slot_line,platform);
    }
    kind=kind?kind-1:platform;slot_cache[bank].kind=kind;
    slot_flag_override=SLOT_NO_FLAG;slot_source_override=0;
    if(version && version<slot_version_count) {
        unsigned region,source;
        source=Slot_PlainName(slot_version_names[version],slot_line,sizeof(slot_line),1,&region);
        slot_flag_override=region;slot_source_override=source;
    }
    Slot_Badges(pixels,index,kind);
    slot_flag_override=SLOT_NO_FLAG;slot_source_override=0;
    Slot_InvalidateFastSource(pixels);
    return pixels;
}
static void Slot_DropArt(void)
{
    unsigned i;
    for(i=0;i<SLOT_CACHE_SLOTS;i++)slot_cache[i].valid=0;
}
/* The shelf's centre cartridge becomes this version's, ready to insert. */
static void Slot_ShowVersion(unsigned index,unsigned version)
{
    Slot_CancelArt();Slot_DropArt();
    Slot_VersionArt(index,version,0);
    slot_cache[0].index=(int)index;slot_cache[0].missing=0;slot_cache[0].valid=1;
}

/* open runs from 0 (one cartridge, at rest) to 256 (fully split). art holds
   each version's picture, by version number modulo SLOT_SPLIT_BANKS, and the
   cache bank of that number knows which kind it is. */
static void Slot_SplitDraw(const uint16_t *const *art,unsigned platform,unsigned chosen,unsigned open)
{
    const int full_w=(int)slot_shown_widths[platform];
    const SlotSplitLayout at=Slot_SplitLayout(platform);
    unsigned first=Slot_SplitFirst(chosen),pass,i;
    char count[24];
    Slot_BlankShelf();
    if(open!=256) {
        Slot_SplitText(slot_title,6,228,3,Slot_Ink());
    }
    /* The chosen one last, so it is on top while they overlap. */
    for(pass=0;pass<2;pass++)for(i=first;i<first+at.shown;i++) {
        int x,y,cw,ch,full_h,rest_y,w,h;unsigned kind;
        if((i==chosen)!=pass)continue;
        kind=slot_cache[i%SLOT_SPLIT_BANKS].kind;
        if(Slot_KindIsGBA(kind)!=Slot_KindIsGBA(platform) || kind<3)kind=platform;
        full_h=(int)slot_shown_heights[kind];rest_y=platform==0?116-full_h:126-full_h;
        w=at.w;h=(int)slot_heights[kind]*w/(int)slot_widths[kind];
        /* A deep one stands on the same line; it is smaller if it would reach the title. */
        if(h>at.h && at.centre-at.h/2+at.h-h<24){h=at.centre-at.h/2+at.h-24;w=h*(int)slot_widths[kind]/(int)slot_heights[kind];}
        x=at.left+(int)(i-first)*(at.w+at.gap)+(at.w-w)/2;
        y=at.centre-at.h/2+at.h-h-(i==chosen?7:0);
        cw=full_w+(w-full_w)*(int)open/256;
        ch=full_h+(h-full_h)*(int)open/256;
        x=(120-full_w/2)+(x-(120-full_w/2))*(int)open/256;
        y=rest_y+(y-rest_y)*(int)open/256;
        /* the art's own size, which for GBA is not the size it is shown at */
        Slot_Image(art[i%SLOT_SPLIT_BANKS],(int)slot_widths[kind],(int)slot_heights[kind],x,y,cw,ch);
    }
    if(open==256) {
        Slot_SplitNames(platform,chosen);
        if(slot_version_count>at.shown) {
            snprintf(count,sizeof(count),"%u of %u",chosen+1,slot_version_count);
            Slot_Centred(count,128,Slot_Ink());
            if(first)Slot_Text("<",6,128,Slot_Ink());
            if(first+at.shown<slot_version_count)Slot_Text(">",228,128,Slot_Ink());
        }
    }
    slot_redraw_top=0;slot_redraw_bottom=160;
}

static void Slot_SplitMove(const uint16_t *const *art,unsigned platform,unsigned chosen,unsigned opening)
{
    unsigned start=slot_vblanks,frame;
    if(!slot_animations)return;
    do {
        unsigned elapsed=slot_vblanks-start+1;
        frame=elapsed>=SLOT_SPLIT_FRAMES?256:elapsed*256/SLOT_SPLIT_FRAMES;
        Slot_SplitDraw(art,platform,chosen,opening?frame:256-frame);
        Slot_Present();UIAudio_Update();
    } while(frame<256);
}

/* 1 to launch, with slot_launch_version set; 0 if the player backed out. */
static unsigned Slot_PickVersion(void)
{
    unsigned index,platform,chosen=0,armed=0,dirty=2,down,held[SLOT_SPLIT_BANKS],i;
    const uint16_t *art[SLOT_SPLIT_BANKS]={0};
    if(!slot_count)return 0;
    index=slot_index[slot_platform];platform=Slot_GamePlatform(index);
    slot_launch_version=0;
    Slot_CancelArt();
    Slot_ListVersions(index);
    if(slot_version_count<2)return 1;
    Slot_ClearNav();Slot_DropArt();
    slot_split_start=slot_vblanks;
    for(i=0;i<SLOT_SPLIT_BANKS;i++)held[i]=SLOT_VERSIONS;
    UIAudio_PlaySfx(UI_SFX_MOVE);
    while(1) {
        if(dirty){
            /* Read the card before drawing: the frame shares its buffer. */
            unsigned first=Slot_SplitFirst(chosen);
            for(i=first;i<first+3 && i<slot_version_count;i++)if(held[i%SLOT_SPLIT_BANKS]!=i) {
                art[i%SLOT_SPLIT_BANKS]=Slot_VersionArt(index,i,i%SLOT_SPLIT_BANKS);held[i%SLOT_SPLIT_BANKS]=i;
            }
            if(dirty==2)Slot_SplitMove(art,platform,chosen,1);
            slot_split_start=slot_vblanks;
            Slot_SplitDraw(art,platform,chosen,256);Slot_Present();dirty=0;
        } else if(!(slot_vblanks&1) && Slot_SplitNames(platform,chosen)) {
            slot_redraw_top=0;slot_redraw_bottom=160;Slot_Present();
        }
        VBlankIntrWait();UIAudio_Update();scanKeys();down=keysDown();
        if(!armed){if(!keysHeld())armed=1;continue;}
        if(down&KEY_SELECT) {
            /* This copy's own menu, over the shelf showing its cartridge. */
            Slot_ShowVersion(index,chosen);
            unsigned shown=Slot_VersionMenu(chosen);
            if(shown==2) { /* taken off the Favourites shelf */
                Slot_DropArt();Slot_FillCache();slot_old_coverage_safe=0;
                return 0;
            }
            if(shown) {
                Slot_DropArt();
                for(i=0;i<SLOT_SPLIT_BANKS;i++)held[i]=SLOT_VERSIONS;
                armed=0;dirty=1;
            } else {
                for(i=0;i<SLOT_SPLIT_BANKS;i++)held[i]=SLOT_VERSIONS;
                dirty=1;
            }
            continue;
        }
        if(down&(KEY_B|KEY_UP)) {
            UIAudio_PlayBack();
            Slot_SplitMove(art,platform,chosen,0);
            Slot_DropArt();Slot_FillCache();
            slot_old_coverage_safe=0;
            return 0;
        }
        if(down&(KEY_A|KEY_DOWN))break;
        if(down&(KEY_LEFT|KEY_RIGHT)) {
            chosen=(chosen+(down&KEY_LEFT?slot_version_count-1:1))%slot_version_count;
            dirty=1;UIAudio_PlaySfx(UI_SFX_MOVE);
        }
    }
    /* Close onto the chosen cartridge; the usual insert carries on from there. */
    Slot_SplitMove(art,platform,chosen,0);
    Slot_ShowVersion(index,chosen);
    slot_old_coverage_safe=0;
    slot_launch_version=chosen;
    return 1;
}
#endif
