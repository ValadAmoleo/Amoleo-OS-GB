/* Four EWRAM drawing slots avoid PSRAM reads for every scaled pixel.
   Two occupy idle framebuffer scratch; two have dedicated banks. */
#ifndef SLOT_FAST_CACHE_H
#define SLOT_FAST_CACHE_H
#ifdef __arm__
#define SLOT_CACHE_RAM EWRAM_BSS
#else
#define SLOT_CACHE_RAM
#endif
#define SLOT_FAST_PIXELS (104*112)
_Static_assert(120*96<=SLOT_FAST_PIXELS && 104*110<=SLOT_FAST_PIXELS,"Cartridge too big");
static uint16_t slot_fast_extra[2][SLOT_FAST_PIXELS] SLOT_CACHE_RAM;
static const uint16_t *slot_fast_source[4];
static unsigned slot_fast_used[4];
static unsigned slot_previous_tall_cart;
static void Slot_InvalidateFast(void) { memset(slot_fast_source,0,sizeof(slot_fast_source)); }
static void Slot_InvalidateFastSource(const uint16_t *source) {unsigned i;for(i=0;i<4;i++)if(slot_fast_source[i]==source)slot_fast_source[i]=0;}
static void Slot_ReserveFastPixels(const uint16_t *source)
{
    unsigned i;
    for(i=0;i<4;i++)if(slot_fast_source[i]==source)slot_fast_used[i]=1;
}
static const uint16_t *Slot_FastPixels(const uint16_t *source,unsigned kind)
{
    unsigned i,n=4,pixels=slot_widths[kind]*slot_heights[kind];uint16_t *destination;
    for(i=0;i<4;i++)if(slot_fast_source[i]==source){n=i;break;}
    if(n==4)for(i=0;i<4;i++)if(!slot_fast_used[i]){n=i;break;}
    if(n==4)return source;
    destination=n>=2?slot_fast_extra[n-2]:slot_frame+240*160+n*SLOT_FAST_PIXELS;
    if(slot_fast_source[n]!=source){SLOT_COPY(destination,source,pixels*2);slot_fast_source[n]=source;Slot_RegisterOpaque(n,destination,slot_widths[kind],slot_heights[kind]);}
    slot_fast_used[n]=1;return destination;
}

/* kinds may be 0: every cartridge is then the shelf's usual one. */
static void Slot_DrawShelfCarts(const uint16_t *const sources[5],const unsigned kinds[5],int progress,int drop)
{
    const uint16_t *pixels[5]={0};
    int centres[5],scales[5],i,pass;
    unsigned tall_cart=0,tall_band;
    memset(slot_fast_used,0,sizeof(slot_fast_used));
    for(i=0;i<5;i++)if(sources[i] && (!drop || i==2)) {
        int relative=(i-2)*256-progress;
        unsigned kind=kinds?kinds[i]:slot_platform;
        int centre=Slot_CarouselCentre(slot_platform==SLOT_FAVOURITES?0:slot_platform,relative);
        int scale=Slot_CarouselScale(relative);
        int width=Slot_ScaledExtent(slot_shown_widths[kind],scale);
        int left=centre-width/2;
        if(left+width>0 && left<240) {
            centres[i]=centre;scales[i]=scale;pixels[i]=sources[i];
            if(kind!=0)tall_cart=1;
            /* Keep every visible hit before an entering cart can take a bank. */
            Slot_ReserveFastPixels(sources[i]);
        }
    }
    for(i=0;i<5;i++)if(pixels[i])pixels[i]=Slot_FastPixels(pixels[i],kinds?kinds[i]:slot_platform);
    /* GBA carts are short, but for a few; the Game Boys' are all tall. */
    tall_band=slot_platform==SLOT_FAVOURITES || slot_platform==0?(tall_cart || slot_previous_tall_cart):1;
    Slot_BeginShelf(slot_partial_motion && !drop,slot_partial_motion?(tall_band?13:44):0,
                    slot_partial_motion?(drop?160:(tall_band?131:122)):160);
    for(pass=0;pass<2;pass++) {
        if(pass)Slot_BeginShelfPaint();
        for(i=0;i<5;i++)if(pixels[i])Slot_CartQ8(pixels[i],kinds?kinds[i]:slot_platform,centres[i],scales[i],i==2?drop:0);
    }
    Slot_EndShelf();
    slot_previous_tall_cart=tall_cart;
}
#endif
