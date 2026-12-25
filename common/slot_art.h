/* The cartridge pictures: a cache in cartridge memory, filled around the
   selection and streamed a few rows a frame while the shelf moves. */
#ifndef SLOT_ART_H
#define SLOT_ART_H
/* Which cartridge of this system a picture is, plus 1; 0 if it is none of them. */
static unsigned Slot_PictureKind(const unsigned char *header,unsigned bytes,unsigned platform)
{
    unsigned other=platform==0?SLOT_KIND_TALL:SLOT_KIND_RUMBLE;
    if(Slot_BMPValid(header,bytes,slot_widths[platform],slot_heights[platform]))return platform+1;
    return Slot_BMPValid(header,bytes,slot_widths[other],slot_heights[other])?other+1:0;
}
/* Returns the picture's kind plus 1, or 0 if there is no picture. */
static unsigned Slot_LoadBMP(const char *path,uint16_t *destination,unsigned platform)
{
    unsigned char header[54]; UINT got; unsigned w,h,y,kind; FRESULT result;
    result=f_open(&gfile,path,FA_READ);
    if(result!=FR_OK) return 0;
    result=f_read(&gfile,header,sizeof(header),&got);
    if(result!=FR_OK || got!=sizeof(header) ||
       !(kind=Slot_PictureKind(header,f_size(&gfile),platform))) {
        f_close(&gfile); return 0;
    }
    w=Slot_Le32(header+18); h=Slot_Le32(header+22);
    /* The read stage aliases only drawing bank zero. Preserve the other
       neighbours instead of reloading every sprite whenever the shelf moves. */
    slot_fast_source[0]=0;Slot_InvalidateFastSource(destination);
    result=f_read(&gfile,SLOT_STAGE,w*h*2,&got);
    if(result!=FR_OK || got!=w*h*2){f_close(&gfile);return 0;}
    f_close(&gfile);
    Slot_DecodeBMP555((uint16_t*)SLOT_STAGE,w*h);
    /* Reverse locally, then one MCU transaction for the complete cartridge. */
    for(y=0;y<h/2;y++) {
        uint16_t *top=(uint16_t*)SLOT_STAGE+y*w,*bottom=(uint16_t*)SLOT_STAGE+(h-1-y)*w;
        memcpy(slot_art_pixels,top,w*2);memcpy(top,bottom,w*2);memcpy(bottom,slot_art_pixels,w*2);
    }
    dmaCopy(SLOT_STAGE,destination,w*h*2);
    return kind;
}
static SlotCache *Slot_GetCache(int index)
{
    unsigned i; index=Slot_Normalize(index);
    if(index<0) return 0;
    for(i=0;i<SLOT_CACHE_SLOTS;i++) if(slot_cache[i].valid && slot_cache[i].index==index) return &slot_cache[i];
    return 0;
}
static const uint16_t *Slot_CachedPixels(SlotCache *cache)
{
    unsigned i=(unsigned)(cache-slot_cache);
    return (const uint16_t*)(SLOT_CACHE_BASE+i*SLOT_CACHE_STRIDE);
}
static void Slot_LoadFallback(uint16_t *pixels,const char *name,unsigned platform)
{
    uint16_t *output=pixels;
    Slot_InvalidateFastSource(output);slot_fast_source[0]=0;pixels=(uint16_t*)SLOT_STAGE;
    unsigned w=slot_widths[platform],h=slot_heights[platform],row,col,n;
    unsigned panel_x=slot_labels[platform][0],panel_y=slot_labels[platform][1];
    unsigned panel_w=slot_labels[platform][2],panel_h=slot_labels[platform][3];
    char plain[100];
    Slot_PlainName(name,plain,sizeof(plain),0,0);
    if(plain[0])name=plain; /* tags show as icons */
    unsigned cells=(panel_w-8)/6,len=(unsigned)strlen(name),lines=(len+cells-1)/cells;
    if(lines>(panel_h-4)/12)lines=(panel_h-4)/12;
    Slot_InvalidateFastSource(pixels);dmaCopy(Slot_Fallback(platform),pixels,w*h*2);
    for(n=0;n<lines;n++) {
        unsigned count=len-n*cells;if(count>cells)count=cells;
        unsigned x=panel_x+(panel_w-count*6)/2,y=panel_y+(panel_h-lines*12)/2+n*12,i;
        for(i=0;i<count;i++) {
            unsigned c=(unsigned char)name[n*cells+i];if(c<32 || c>126)c='?';
            for(row=0;row<12;row++)for(col=0;col<6;col++)
                if(slot_font[c][row]&(128>>col))pixels[(y+row)*w+x+i*6+col]=SLOT_RGB(40,40,47);
        }
    }
    dmaCopy(pixels,output,w*h*2);
}
/* Retain distant ready images as well as the prefetch window. Never evict
   a visible/prefetched neighbour just because another slot was used recently. */
static unsigned Slot_CacheBank(int centre,const int *wanted,unsigned count)
{
    unsigned i,j,bank=SLOT_CACHE_SLOTS,best=0;
    for(i=0;i<SLOT_CACHE_SLOTS;i++)if(!slot_cache[i].valid)return i;
    for(i=0;i<SLOT_CACHE_SLOTS;i++){
        unsigned keep=0,distance=(unsigned)abs(slot_cache[i].index-centre);
        for(j=0;j<count;j++)if(slot_cache[i].index==wanted[j])keep=1;
        if(keep)continue;
        if(slot_wrap && distance>slot_count/2)distance=slot_count-distance;
        if(bank==SLOT_CACHE_SLOTS || distance>best){best=distance;bank=i;}
    }
    return bank;
}
static void Slot_FillCacheWindow(int centre,unsigned count)
{
    int wanted[SLOT_CACHE_SLOTS];unsigned i,j;
    if(count>SLOT_CACHE_SLOTS)count=SLOT_CACHE_SLOTS;
    if(count>slot_count)count=slot_count;
    for(j=0;j<count;j++){
        int relative=j?(j&1?(int)(j+1)/2:-(int)j/2):0;
        int first=centre-(int)(count-1)/2;
        if(first<0)first=0;
        if((unsigned)first>slot_count-count)first=slot_count-count;
        wanted[j]=slot_wrap?Slot_Normalize(centre+relative):first+(int)j;
    }
    for(j=0;j<count;j++){
        int index=wanted[j];unsigned platform,kind;
        if(index<0 || Slot_GetCache(index))continue;
        i=Slot_CacheBank(centre,wanted,count);if(i==SLOT_CACHE_SLOTS)break;
        platform=Slot_GamePlatform(index);Slot_Stem(index,slot_line,sizeof(slot_line));
        snprintf(slot_path,sizeof(slot_path),SLOT_DIR "/%s/%s/%s.bmp",slot_skeuo?"CARTS":"CARTS_FLAT",slot_platform_names[platform],slot_line);
        kind=Slot_LoadBMP(slot_path,(uint16_t*)(SLOT_CACHE_BASE+i*SLOT_CACHE_STRIDE),platform);
        slot_cache[i].missing=!kind;slot_cache[i].kind=kind?kind-1:platform;
        if(slot_cache[i].missing)Slot_LoadFallback((uint16_t*)(SLOT_CACHE_BASE+i*SLOT_CACHE_STRIDE),slot_line,platform);
        Slot_Badges((uint16_t*)(SLOT_CACHE_BASE+i*SLOT_CACHE_STRIDE),index,slot_cache[i].kind);Slot_BusyTick();
        slot_cache[i].index=index;slot_cache[i].valid=1;
    }
}
static void Slot_FillCacheAround(int centre,int radius){Slot_FillCacheWindow(centre,2*radius+1);}
static void Slot_FillCache(void){Slot_FillCacheAround((int)slot_index[slot_platform],2);}
static void Slot_WarmCache(void)
{
    Slot_CancelArt();
    Slot_FillCacheWindow((int)slot_index[slot_platform],slot_count<SLOT_CACHE_SLOTS?slot_count:SLOT_CACHE_SLOTS);
}
static void Slot_FinishArt(unsigned missing)
{
    SlotCache *cache=&slot_cache[slot_art_bank];
    Slot_CancelArt();
    if(missing){cache->kind=Slot_GamePlatform(cache->index);Slot_Stem(cache->index,slot_line,sizeof(slot_line));Slot_LoadFallback((uint16_t*)Slot_CachedPixels(cache),slot_line,cache->kind);}
    Slot_Badges((uint16_t*)Slot_CachedPixels(cache),cache->index,cache->kind);
    Slot_InvalidateFastSource(Slot_CachedPixels(cache));
    cache->valid=1;cache->missing=missing;slot_art_changed=1;
}
static void Slot_RequestArtAround(int centre)
{
    static const int order[9]={0,1,-1,2,-2,3,-3,4,-4};
    unsigned count=CART_ART_AHEAD;
    int wanted[CART_ART_AHEAD];unsigned j,bank;
    for(j=0;j<count;j++)wanted[j]=Slot_Normalize(centre+order[j]);
    if(slot_art_active) {
        for(j=0;j<count;j++)if(slot_cache[slot_art_bank].index==wanted[j])return;
        Slot_CancelArt(); /* Fast manual taps can leave a pending cart behind. */
    }
    for(j=0;j<count;j++)if(wanted[j]>=0 && !Slot_GetCache(wanted[j])) {
        unsigned char header[54];UINT got;unsigned kind,platform=Slot_GamePlatform(wanted[j]);
        bank=Slot_CacheBank(centre,wanted,count);
        if(bank==SLOT_CACHE_SLOTS)return;
        slot_art_bank=bank;slot_art_row=0;slot_cache[bank].valid=0;slot_cache[bank].index=wanted[j];
        Slot_InvalidateFastSource(Slot_CachedPixels(&slot_cache[bank]));
        Slot_Stem(wanted[j],slot_line,sizeof(slot_line));
        snprintf(slot_path,sizeof(slot_path),SLOT_DIR "/%s/%s/%s.bmp",slot_skeuo?"CARTS":"CARTS_FLAT",slot_platform_names[platform],slot_line);
        if(f_open(&slot_art_file,slot_path,FA_READ)!=FR_OK){Slot_FinishArt(1);return;}
        slot_art_active=1;
        if(f_read(&slot_art_file,header,sizeof(header),&got)!=FR_OK || got!=sizeof(header) ||
           !(kind=Slot_PictureKind(header,f_size(&slot_art_file),platform)))Slot_FinishArt(1);
        else slot_cache[bank].kind=kind-1;
        return;
    }
}
static void Slot_PumpArt(void)
{
    unsigned w,h,rows,y,kind;UINT got;
    if(!slot_art_active)return;
    kind=slot_cache[slot_art_bank].kind;
    w=slot_widths[kind];h=slot_heights[kind];rows=h-slot_art_row;
    if(rows>SLOT_ART_ROWS)rows=SLOT_ART_ROWS;
    if(f_read(&slot_art_file,slot_art_pixels,w*rows*2,&got)!=FR_OK || got!=w*rows*2){Slot_FinishArt(1);return;}
    Slot_DecodeBMP555(slot_art_pixels,w*rows);
#if CART_ART_STAGED
    for(y=0;y<rows;y++)memcpy(slot_art_stage+(h-1-slot_art_row-y)*w,slot_art_pixels+y*w,w*2);
#else
    /* The bank is not shown until it is complete: rows go straight to it. */
    for(y=0;y<rows;y++)dmaCopy(slot_art_pixels+y*w,(uint16_t*)Slot_CachedPixels(&slot_cache[slot_art_bank])+(h-1-slot_art_row-y)*w,w*2);
#endif
    slot_art_row+=rows;
    if(slot_art_row==h){
#if CART_ART_STAGED
        dmaCopy(slot_art_stage,(uint16_t*)Slot_CachedPixels(&slot_cache[slot_art_bank]),w*h*2);
#endif
        Slot_FinishArt(0);
    }
}
#endif
