/* Cartridges of another shape: which pictures are accepted, where they stand,
   and that moving them leaves nothing behind. Built on the frontend harness:
   gcc -Itests -Icommon tests/special_carts_host.c
   Run with a mock card directory. */
#define main frontend_main
#include "frontend_host.c"
#undef main

static void le32(unsigned char *p,unsigned v){p[0]=v;p[1]=v>>8;p[2]=v>>16;p[3]=v>>24;}
static uint16_t special_body[SLOT_CACHE_PIXELS];
static void put_cart(const char *system,const char *name,unsigned w,unsigned h)
{
    unsigned char head[54]={0};char path[1400];unsigned x,y;FILE *f;
    static const char *const styles[2]={"CARTS","CARTS_FLAT"};unsigned s;
    head[0]='B';head[1]='M';le32(head+2,54+w*h*2);le32(head+10,54);le32(head+14,40);
    le32(head+18,w);le32(head+22,h);head[26]=1;head[28]=16;
    /* Rows are stored from the bottom; each has its own colour, with cut corners at the top. */
    for(y=0;y<h;y++)for(x=0;x<w;x++)
        special_body[(h-1-y)*w+x]=y<8 && (x<8-y || x>=w-8+y)?0x7c1f:(uint16_t)((y*37+x/8*5+1)&0x7bff);
    for(s=0;s<2;s++) {
        snprintf(path,sizeof(path),"/SYSTEM/SLOT/%s",styles[s]);f_mkdir(path);
        snprintf(path,sizeof(path),"/SYSTEM/SLOT/%s/%s",styles[s],system);f_mkdir(path);
        snprintf(path,sizeof(path),"%s/SYSTEM/SLOT/%s/%s/%s.bmp",card_root,styles[s],system,name);
        f=fopen(path,"wb");CHECK(f!=0);if(!f)return;
        fwrite(head,1,54,f);fwrite(special_body,2,w*h,f);fclose(f);
    }
}
static void shelf(unsigned platform,const char *const *names,unsigned count)
{
    unsigned i;
    Slot_ResetCache();slot_platform=platform;slot_index[platform]=0;slot_count=count;slot_wrap=1;slot_skeuo=1;
    for(i=0;i<count;i++)Launcher_StoreFileRecord(i,names[i],1);
}
static unsigned top_of(unsigned kind)
{return (Slot_KindIsGBA(kind)?116:126)-slot_shown_heights[kind];}

int main(int argc,char **argv)
{
    static uint16_t loaded[SLOT_CACHE_PIXELS],full[240*160],bare[240*160];
    static const char *const gba[]={"Plain.gba","Deep.gba","Other.gba","Deep Too.gba","Last.gba"};
    static const char *const gbc[]={"Rumble.gbc","Usual.gbc","Rumble Too.gbc"};
    void *memory;unsigned i,x,y,theme;int progress;
    if(argc!=2)return 2;snprintf(card_root,sizeof(card_root),"%s",argv[1]);
    memory=VirtualAlloc((void*)SLOT_FAVOURITE_BASE,0x09000000-SLOT_FAVOURITE_BASE,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if(memory!=(void*)SLOT_FAVOURITE_BASE)return 2;
    slot_frame=(uint16_t*)pReadCache;slot_animations=0;slot_show_titles=0;
    f_mkdir("/SYSTEM");f_mkdir(SLOT_DIR);
    put_cart("GBA","Plain",120,71);put_cart("GBA","Deep",120,96);put_cart("GBA","Deep Too",120,96);
    put_cart("GBA","Wrong",104,110);put_cart("GBC","Wrong",120,96);
    put_cart("GBC","Rumble",104,110);put_cart("GBC","Rumble Too",104,110);put_cart("GBC","Usual",104,112);put_cart("GB","Rumble",104,110);

    /* Each system takes its usual picture and its own special one, and no other. */
    CHECK(Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBA/Plain.bmp",loaded,0)==1);
    CHECK(Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBA/Deep.bmp",loaded,0)==SLOT_KIND_TALL+1);
    CHECK(Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GB/Rumble.bmp",loaded,1)==SLOT_KIND_RUMBLE+1);
    CHECK(Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBC/Rumble.bmp",loaded,2)==SLOT_KIND_RUMBLE+1);
    CHECK(Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBC/Usual.bmp",loaded,2)==3);
    CHECK(!Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBA/Wrong.bmp",loaded,0));
    CHECK(!Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBC/Wrong.bmp",loaded,2));

    /* A picture streamed while the shelf moves is the one read in one go. */
    shelf(0,gba,5);
    CHECK(Slot_LoadBMP("/SYSTEM/SLOT/CARTS/GBA/Deep.bmp",loaded,0));
    Slot_RequestArtAround(1);for(i=0;i<20 && slot_art_active;i++)Slot_PumpArt();
    CHECK(i==4 && Slot_GetCache(1) && Slot_GetCache(1)->kind==SLOT_KIND_TALL);
    CHECK(!memcmp(loaded,Slot_CachedPixels(Slot_GetCache(1)),120*96*2));
    /* One that turns out to be unreadable falls back to the system's usual cartridge. */
    Slot_ResetCache();Slot_RequestArtAround(1);io_fail_read=1;Slot_PumpArt();io_fail_read=0;
    CHECK(Slot_GetCache(1) && Slot_GetCache(1)->missing && Slot_GetCache(1)->kind==0);

    /* It stands on the usual line, taller, no wider, and goes in at the slot's width. */
    for(i=0;i<2;i++) {
        unsigned kind=i?SLOT_KIND_RUMBLE:SLOT_KIND_TALL,usual=i?2:0;
        uint16_t *pixels=(uint16_t*)(SLOT_CACHE_BASE);
        const uint16_t *sources[5]={0,0,pixels,0,0};unsigned kinds[5]={0,0,kind,0,0};
        CHECK(slot_shown_widths[kind]==slot_shown_widths[usual]);
        for(x=0;x<slot_widths[kind]*slot_heights[kind];x++)pixels[x]=0x1234;
        slot_platform=usual;Slot_InvalidateFast();slot_partial_motion=0;slot_plate=0;
        Slot_DrawShelfCarts(sources,kinds,0,0);
        y=top_of(kind);
        CHECK(slot_frame[y*240+120]==0x1234 && slot_frame[(y-1)*240+120]!=0x1234);
        y=usual?125:115;CHECK(slot_frame[y*240+120]==0x1234 && slot_frame[(y+1)*240+120]!=0x1234);
        CHECK(slot_frame[y*240+68]==0x1234 && slot_frame[y*240+171]==0x1234);
        CHECK(slot_frame[y*240+67]!=0x1234 && slot_frame[y*240+172]!=0x1234);
        Slot_DrawShelfCarts(sources,kinds,0,256); /* all the way in */
        for(x=0;x<240*141;x++)if(slot_frame[x]==0x1234)break;
        CHECK(x==240*141);
    }

    /* A moving shelf redraws only what changed: the result must be the full picture. */
    for(theme=0;theme<3;theme++)for(i=0;i<2;i++) {
        slot_theme=theme;shelf(i?2:0,i?gbc:gba,i?3:5);Slot_FillCacheWindow(0,5);
        slot_partial_motion=0;slot_old_coverage_safe=0;slot_previous_tall_cart=0;Slot_DrawShelf(0,0,0,0);
        for(progress=0;progress<256*(i?3:5);progress+=37) {
            int centre=progress>>8,at=progress&255;unsigned saved_tall,saved_safe;
            Slot_FillCacheWindow(centre,5);
            slot_partial_motion=1;Slot_DrawShelf(centre,at,0,0);
            memcpy(bare,slot_frame,sizeof(bare));saved_tall=slot_previous_tall_cart;saved_safe=slot_old_coverage_safe;
            slot_partial_motion=0;slot_index[slot_platform]=0;Slot_DrawShelf(centre,at,0,0);
            memcpy(full,slot_frame,sizeof(full));
            for(y=13;y<131;y++)if(memcmp(bare+y*240,full+y*240,480))break;
            CHECK(y==131);
            memcpy(slot_frame,bare,sizeof(bare));slot_previous_tall_cart=saved_tall;slot_old_coverage_safe=saved_safe;
        }
    }
    slot_partial_motion=0;slot_theme=1;

    /* A star and the tags sit on its own label. */
    for(i=SLOT_KIND_TALL;i<SLOT_KINDS;i++) {
        unsigned outside=0,w=slot_widths[i],lx=slot_labels[i][0],ly=slot_labels[i][1],lw=slot_labels[i][2],lh=slot_labels[i][3];
        CHECK(lx+lw<w && ly+lh<slot_heights[i]);
        shelf(i==SLOT_KIND_TALL?0:2,i==SLOT_KIND_TALL?gba:gbc,3);
        for(x=0;x<w*slot_heights[i];x++)loaded[x]=0x1234;
        slot_flag_override=SLOT_JAPAN|SLOT_USA<<8;Slot_Badges(loaded,1,i);slot_flag_override=SLOT_NO_FLAG;
        CHECK(loaded[(ly+1)*w+lx+1]==SLOT_RGB(48,32,8));
        for(y=0;y<slot_heights[i];y++)for(x=0;x<w;x++)
            if(loaded[y*w+x]!=0x1234 && (x<lx || x>=lx+lw || y<ly || y>=ly+lh))outside++;
        CHECK(outside==0);
    }

    /* Split into versions, a deep one stays under the title and on the others' line. */
    {
        const uint16_t *art[SLOT_SPLIT_BANKS];
        for(i=0;i<SLOT_SPLIT_BANKS;i++) {
            uint16_t *pixels=(uint16_t*)(SLOT_CACHE_BASE+i*SLOT_CACHE_STRIDE);
            for(x=0;x<120*96;x++)pixels[x]=0x1234;
            art[i]=pixels;slot_cache[i].kind=SLOT_KIND_TALL;
        }
        slot_platform=0;Slot_InvalidateFast();snprintf(slot_title,sizeof(slot_title),"Deep");
        for(slot_version_count=2;slot_version_count<4;slot_version_count++) {
            SlotSplitLayout at=Slot_SplitLayout(0);unsigned first=160,last=0;
            Slot_SplitDraw(art,0,0,256);
            for(y=0;y<160;y++)for(x=0;x<240;x++)if(slot_frame[y*240+x]==0x1234){if(y<first)first=y;last=y;}
            CHECK(first>=16 && last<(unsigned)(at.centre+at.h/2+2));
            Slot_SplitDraw(art,0,0,0);
            CHECK(slot_frame[top_of(SLOT_KIND_TALL)*240+120]==0x1234);
        }
    }
    printf("Special cart tests: %u checks, %u failed\n",checks,failed);
    return failed!=0;
}
