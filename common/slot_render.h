/* slot. advance, GPL-3.0-or-later. Shared by the kernels and the emulator preview. */
#ifndef SLOT_RENDER_H
#define SLOT_RENDER_H
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include "slot_motion.h"
#include "slot_version.h"
#include "slot_username.h"
#include "slot_hotkeys.h"
#include "slot_assets.h"
#include "slot_unscii.h"
#ifndef CART_DEFAULT_CHUNKY /* the PC preview tools have no cartridge */
#define CART_DEFAULT_CHUNKY 0
#endif
static unsigned slot_chunky_font=CART_DEFAULT_CHUNKY;
static unsigned slot_show_titles;
static char slot_label[72]; /* "system - folder" at the top of the shelf */
/* Chunky glyphs are 8 px: strings too long for the screen stay thin. */
static unsigned slot_scrolling_text; /* set while drawing a marquee: it may run off screen */
static int slot_clip_left,slot_clip_right=240; /* narrowed for a marquee in a column */
static unsigned Slot_Chunky(const char *text){return slot_chunky_font && (slot_scrolling_text || strlen(text)<=29);}
#ifdef __arm__
#include <gba_base.h>
#include <gba_dma.h>
#define SLOT_FAST IWRAM_CODE ARM_CODE __attribute__((noinline,optimize("O2")))
#define SLOT_COPY(dst,src,n) dmaCopy((src),(dst),(n))
#define SLOT_RENDER_RAM EWRAM_BSS
#else
#define SLOT_FAST
#define SLOT_COPY(dst,src,n) memcpy((dst),(src),(n))
#define SLOT_RENDER_RAM
#endif
#define SLOT_RGB(r,g,b) ((uint16_t)(((r)>>3)|(((g)>>3)<<5)|(((b)>>3)<<10)))
#define SLOT_KEY 0x8000
#define SLOT_W 240
#define SLOT_H 160
#ifdef __arm__
extern void Slot_BlitOpaqueRow(const unsigned char *row,uint16_t *destination,const int *offsets,int count);
extern void Slot_DecodeBMP555(uint16_t *pixels,unsigned count);
#else
static void Slot_BlitOpaqueRow(const unsigned char *row,uint16_t *destination,const int *offsets,int count)
{while(count--)*destination++=*(const uint16_t*)(row+*offsets++);}
static void Slot_DecodeBMP555(uint16_t *pixels,unsigned count)
{while(count--){unsigned c=*pixels;*pixels++=c==0x7c1f?SLOT_KEY:((c&31)<<10)|(c&0x3e0)|((c>>10)&31);}}
#endif
static uint16_t *slot_frame;
static unsigned slot_theme; /* 0 wood, 1 dark, 2 light, 3 custom */
#include "slot_custom_theme.h"
static unsigned slot_platform;
enum { SLOT_FAVOURITES=3, SLOT_SHELF_COUNT=4 };
static unsigned slot_skeuo=1;
static unsigned slot_clock_visible=1;
static char slot_time[6]="--:--";
static char slot_username[SLOT_USERNAME_MAX+1];
static int slot_redraw_top=0,slot_redraw_bottom=160;
static unsigned slot_partial_motion=0;
typedef struct {const uint16_t *pixels;unsigned h;unsigned char left[112],right[112];} SlotOpaque;
static SlotOpaque slot_opaque[4] SLOT_RENDER_RAM;
static void SLOT_FAST Slot_RegisterOpaque(unsigned bank,const uint16_t *pixels,unsigned w,unsigned h)
{
    unsigned x,y;SlotOpaque *o=&slot_opaque[bank];o->pixels=pixels;o->h=h;
    for(y=0;y<h;y++) {
        const uint16_t *p=pixels+y*w;unsigned l=0,r=w;
        while(l<r && p[l]==SLOT_KEY)l++;
        while(r>l && p[r-1]==SLOT_KEY)r--;
        o->left[y]=l;o->right[y]=r;
        for(x=l;x<r;x++)if(p[x]==SLOT_KEY){o->left[y]=255;break;}
    }
}
static const SlotOpaque *Slot_OpaqueInfo(const uint16_t *pixels)
{
    unsigned i;for(i=0;i<4;i++)if(slot_opaque[i].pixels==pixels)return &slot_opaque[i];return 0;
}
typedef struct {unsigned char count;unsigned char left[4],right[4];} SlotCoverage;
static SlotCoverage slot_coverage_banks[2][160] SLOT_RENDER_RAM;
static SlotCoverage *slot_covered=slot_coverage_banks[0],*slot_next_covered=slot_coverage_banks[1];
static unsigned slot_layout_only,slot_difference,slot_coverage_safe,slot_old_coverage_safe;
static const char *const slot_platform_names[3] = {"GBA", "GB", "GBC"};
static const uint16_t *const slot_fallbacks[3] = {slot_fallback_gba,slot_fallback_gb,slot_fallback_gbc};
static const uint16_t *const slot_flat_fallbacks[3] = {slot_flat_gba,slot_flat_gb,slot_flat_gbc};
static const uint16_t *Slot_Fallback(unsigned platform) {return slot_skeuo?slot_fallbacks[platform]:slot_flat_fallbacks[platform];}
/* What a cartridge picture is of: 0 to 2 are the systems' usual cartridges, and
   these are the shapes some games came in. The converter makes each a different
   height, which is how Slot_PictureKind tells them. */
enum { SLOT_KIND_TALL=3 /* GBA, with a deep top */, SLOT_KIND_RUMBLE=4 /* GB and GBC, over a battery */, SLOT_KINDS=5 };
static const unsigned slot_widths[SLOT_KINDS] = {120,104,104,120,104};
static const unsigned slot_heights[SLOT_KINDS] = {71,112,112,96,110};
/* Where the label is: left, top, width, height. SPECS in tools/convert_labels.py. */
static const unsigned char slot_labels[SLOT_KINDS][4] = {{16,17,88,45},{15,32,74,66},{15,37,74,66},{13,42,94,43},{6,5,92,37}};
static unsigned Slot_KindIsGBA(unsigned kind) {return kind==0 || kind==SLOT_KIND_TALL;}
/* Those are the sizes of the artwork. Real cartridges are all one width, so on
   the shelf GBA art is drawn down to the Game Boy's. */
static const unsigned slot_shown_widths[SLOT_KINDS] = {104,104,104,104,104};
static const unsigned slot_shown_heights[SLOT_KINDS] = {62,112,112,83,110};
static uint16_t Slot_Ink(void) { return Slot_CustomActive()?slot_custom_colours[SLOT_CT_INK]:slot_theme == 2 ? SLOT_RGB(40,40,48) : SLOT_RGB(244,239,226); }
/* Theme Studio chooses body ink against the background. Reuse that
   contrast choice for the loading ring, including Custom appearances. */
static unsigned Slot_LoadingDark(void)
{
    uint16_t ink=Slot_Ink();
    return (ink&31)*299+((ink>>5)&31)*587+((ink>>10)&31)*114>=16000;
}
static uint16_t Slot_FooterInk(void){return Slot_CustomActive()?slot_custom_colours[SLOT_CT_FOOTER]:Slot_Ink();}
static uint16_t Slot_PanelGround(void){return Slot_CustomActive()?slot_custom_colours[SLOT_CT_PANEL]:slot_theme==1?SLOT_RGB(54,54,59):SLOT_RGB(245,245,241);}
static uint16_t Slot_PanelInk(void){return Slot_CustomActive()?slot_custom_colours[SLOT_CT_PANEL_INK]:slot_theme==1?0x7fff:SLOT_RGB(43,41,39);}
static uint16_t Slot_SelectionGround(void){return Slot_CustomActive()?slot_custom_colours[SLOT_CT_SELECTION]:SLOT_RGB(74,64,59);}
static uint16_t Slot_SelectionInk(void){return Slot_CustomActive()?slot_custom_colours[SLOT_CT_SELECTION_INK]:0x7fff;}
static uint16_t Slot_Ground(void) {return slot_theme==1?0:SLOT_RGB(235,235,231);}
static void Slot_Pixel(int x,int y,uint16_t colour)
{
    if((unsigned)x<240 && (unsigned)y<160) slot_frame[y*240+x]=colour;
}
static void SLOT_FAST Slot_Rect(int x,int y,int w,int h,uint16_t colour)
{
    int x1=x<0?0:x,y1=y<0?0:y,x2=x+w>240?240:x+w,y2=y+h>160?160:y+h;
    int xx,yy;
    for(yy=y1;yy<y2;yy++) for(xx=x1;xx<x2;xx++) slot_frame[yy*240+xx]=colour;
}
static void SLOT_FAST Slot_Text(const char *text,int x,int y,uint16_t colour)
{
    int row,col;
    unsigned char c;
    unsigned chunky;
#ifdef SLOT_CHECK_TEXT
    SLOT_CHECK_TEXT(text,x,y,Slot_Chunky(text)?8:6);
#endif
    chunky=Slot_Chunky(text);
    while((c=(unsigned char)*text++)) {
        if(c<32 || c>126) c='?';
        for(row=0;row<12;row++) for(col=0;col<8;col++){
            unsigned bits=chunky?(row>=2 && row<10?slot_unscii[c-32][row-2]:0):slot_font[c][row];
            if((bits&(128>>col)) && x+col>=slot_clip_left && x+col<slot_clip_right && (unsigned)(y+row)<160) slot_frame[(y+row)*240+x+col]=colour;
        }
        x+=chunky?8:6;
        if(x>=slot_clip_right) break;
    }
}
static unsigned Slot_TextWidth(const char *text)
{
    return strlen(text)*(Slot_Chunky(text)?8:6);
}
/* Unscii cells include blank edge columns. Align visible ink rather than
   those columns when centring headings or placing a value at the right. */
static void Slot_TextEdges(const char *text,int *left,int *right)
{
    unsigned length=strlen(text),i,row,col,mask,c;
    *left=0;*right=length*(Slot_Chunky(text)?8:6);
    if(!Slot_Chunky(text) || !length)return;
    for(i=0;i<length;i++){
        c=(unsigned char)text[i];if(c<32 || c>126)c='?';mask=0;
        for(row=0;row<8;row++)mask|=slot_unscii[c-32][row];
        if(mask){for(col=0;!(mask&(128>>col));col++);*left=i*8+col;break;}
    }
    if(i==length){*right=0;return;}
    for(i=length;i;i--){
        c=(unsigned char)text[i-1];if(c<32 || c>126)c='?';mask=0;
        for(row=0;row<8;row++)mask|=slot_unscii[c-32][row];
        if(mask){for(col=7;!(mask&(128>>col));col--);*right=(i-1)*8+col+1;break;}
    }
}
static void Slot_Centred(const char *text,int y,uint16_t colour)
{
    int left,right;Slot_TextEdges(text,&left,&right);
    Slot_Text(text,(240-(right-left))/2-left,y,colour);
}
static void Slot_TextRight(const char *text,int right,int y,uint16_t colour)
{
    int first,last;Slot_TextEdges(text,&first,&last);
    Slot_Text(text,right-last,y,colour);
}
/* Keep a left-aligned list together, centred as one block on the screen. */
static void Slot_TextColumn(const char *const *lines,unsigned count,int y,int step,uint16_t colour)
{
    unsigned i,width=0;
    for(i=0;i<count;i++){unsigned w=Slot_TextWidth(lines[i]);if(w>width)width=w;}
    for(i=0;i<count;i++)Slot_Text(lines[i],(240-(int)width)/2,y+i*step,colour);
}
static inline void Slot_MapScaledEdges(unsigned char *inverse,unsigned sw,unsigned w,unsigned step)
{
    unsigned sx,dx=0,position=0;
    for(sx=0;sx<=sw;sx++) {
        while(dx<w && (position>>16)<sx){dx++;position+=step;}
        inverse[sx]=dx;
    }
}
static void SLOT_FAST Slot_Image(const uint16_t *src,int sw,int sh,int x,int y,int w,int h)
{
    int xx,yy,x1=x<0?-x:0,y1=y<0?-y:0,x2=w,y2=h;
    int map[120]; unsigned step_x,step_y;
    unsigned char inverse[121];
    const SlotOpaque *opaque=Slot_OpaqueInfo(src);
    if(x+w>240) x2=240-x;
    if(y+h>160) y2=160-y;
    if(w<=0 || w>120 || h<=0 || x1>=x2 || y1>=y2) return;
    if(w==sw && h==sh && !opaque) {
        for(yy=y1;yy<y2;yy++) {
            const uint16_t *s=src+yy*sw+x1;uint16_t *d=slot_frame+(y+yy)*240+x+x1;
            for(xx=x1;xx<x2;xx++){uint16_t c=*s++;if(c!=SLOT_KEY)*d=c;d++;}
        }
        return;
    }
    step_x=((unsigned)sw<<16)/(unsigned)w;step_y=((unsigned)sh<<16)/(unsigned)h;
    if(opaque)Slot_MapScaledEdges(inverse,sw,w,step_x);
    /* Byte offsets let ARM7 load a scaled pixel directly from its row base.
       Avoid an addition and shift inside every pixel iteration. */
    for(xx=x1;xx<x2;xx++) map[xx]=((xx*step_x)>>16)*2;
    for(yy=y1;yy<y2;yy++) {
        unsigned sy=((unsigned)yy*step_y)>>16;int first=x1,last=x2;
        const unsigned char *s=(const unsigned char*)(src+sy*sw);
        uint16_t *d;const int *offset;int remaining;
        if(opaque && opaque->left[sy]!=255) {
            int left=inverse[opaque->left[sy]],right=inverse[opaque->right[sy]];
            if(first<left)first=left;
            if(last>right)last=right;
            if(first>=last)continue;
            d=slot_frame+(y+yy)*240+x+first;offset=map+first;remaining=last-first;
            if(w==sw && h==sh)SLOT_COPY(d,s+first*2,remaining*2);
            else Slot_BlitOpaqueRow(s,d,offset,remaining);
        } else {
            d=slot_frame+(y+yy)*240+x+x1;offset=map+x1;remaining=x2-x1;
            while(remaining--) {uint16_t c=*(const uint16_t*)(s+*offset++);if(c!=SLOT_KEY)*d=c;d++;}
        }
    }
}
static void SLOT_FAST Slot_Band(const uint16_t *src,int y)
{
    int xx,yy;
    for(yy=0;yy<19;yy++) for(xx=0;xx<240;xx++) {
        uint16_t c=src[yy*240+xx];
        if(c!=SLOT_KEY && (unsigned)(y+yy)<160) slot_frame[(y+yy)*240+xx]=c;
    }
}
#include "slot_console.h"
static void SLOT_FAST Slot_Strip(const unsigned char *src,const uint16_t *palette,int y)
{
    int xx,yy;
    for(yy=0;yy<19;yy++) for(xx=0;xx<240;xx++) {
        unsigned c=src[yy*240+xx];
        if(c && (unsigned)(y+yy)<160) slot_frame[(y+yy)*240+xx]=palette[c];
    }
}
static void Slot_ConsoleStrip(unsigned behind)
{
    uint16_t palette[SLOT_SHADES];
    Slot_ConsolePalette(palette);
    {
        unsigned console=Slot_Console();
        Slot_Strip(behind && console==SLOT_POCKET?slot_pocket_back:slot_strips[console],palette,141);
    }
}
/* The back of the Pocket stands well above its slot, behind the cartridge.
   Only the shelf draws it; menus and messages keep a clear background. */
#define SLOT_PLATE_TOP 96
static unsigned slot_plate;
static unsigned Slot_PlateShown(void)
{return slot_plate && !Slot_CustomActive() && Slot_Console()==SLOT_POCKET;}
static void Slot_PlateRow(int y,int left,int right)
{
    int x,inset;uint16_t tint,fill,edge,light;
    if(y<SLOT_PLATE_TOP || y>=141 || !Slot_PlateShown())return;
    tint=slot_tints_rgb[SLOT_POCKET][Slot_Tint(SLOT_POCKET)];
    fill=Slot_Mix(tint,-22);light=slot_skeuo?Slot_Mix(tint,20):fill;
    edge=Slot_Mix(tint,slot_theme<2 && Slot_Luma(tint)<90?28:-60);
    inset=y==SLOT_PLATE_TOP?3:y==SLOT_PLATE_TOP+1?1:0; /* rounded corners */
    if(left<36+inset)left=36+inset;
    if(right>204-inset)right=204-inset;
    for(x=left;x<right;x++)
        slot_frame[y*240+x]=y==SLOT_PLATE_TOP || x==36 || x==203?edge:y==SLOT_PLATE_TOP+1?light:fill;
}
static void Slot_BackgroundRange(int top,int bottom)
{
    slot_redraw_top=top;slot_redraw_bottom=bottom;
    if(Slot_CustomActive())SLOT_COPY(slot_frame+top*240,slot_custom_pixels+top*240,(bottom-top)*240*2);
    else if(slot_theme==0) SLOT_COPY(slot_frame+top*240,slot_background+top*240,(bottom-top)*240*2);
    else Slot_Rect(0,top,240,bottom-top,Slot_Ground());
    if(Slot_PlateShown()){int y;for(y=top;y<bottom;y++)Slot_PlateRow(y,0,240);}
    if(bottom>141) {
        if(Slot_CustomActive())Slot_Band(slot_custom_pixels+38400+(slot_skeuo?0:9120),141);
        else Slot_ConsoleStrip(1);
    }
}
static void Slot_Front(void)
{
    if(Slot_CustomActive())Slot_Band(slot_custom_pixels+38400+(slot_skeuo?4560:13680),141);
    else Slot_ConsoleStrip(0);
}
static void Slot_Background(void) { Slot_BackgroundRange(0,160); }
static inline void Slot_RecordSpan(int y,int left,int right)
{
    SlotCoverage *row;
    if((unsigned)y>=160 || right<=0 || left>=240)return;
    if(left<0)left=0;
    if(right>240)right=240;
    if(left>=right)return;
    row=&slot_next_covered[y];
    if(row->count>=4){slot_coverage_safe=0;return;}
    row->left[row->count]=left;row->right[row->count]=right;row->count++;
}
static void SLOT_FAST Slot_RecordCart(const uint16_t *pixels,unsigned sw,unsigned sh,int x,int y,int w,int h)
{
    const SlotOpaque *o=Slot_OpaqueInfo(pixels);unsigned step_x,step_y;int yy;unsigned char inverse[121];
    if(!o){slot_coverage_safe=0;return;}
    step_x=(sw<<16)/w;step_y=(sh<<16)/h;
    Slot_MapScaledEdges(inverse,sw,w,step_x);
    for(yy=0;yy<h && y+yy<160;yy++)if(y+yy>=0) {
        unsigned sy=(yy*step_y)>>16;
        if(o->left[sy]==255){slot_coverage_safe=0;return;}
        Slot_RecordSpan(y+yy,x+inverse[o->left[sy]],x+inverse[o->right[sy]]);
    }
}
static void SLOT_FAST Slot_BeginShelf(unsigned partial,int top,int bottom)
{
    int y;partial=partial && slot_old_coverage_safe;
    slot_redraw_top=top;slot_redraw_bottom=bottom;slot_difference=partial;slot_coverage_safe=1;
    for(y=0;y<160;y++)slot_next_covered[y].count=0;
    slot_layout_only=1;
    if(!partial)Slot_BackgroundRange(top,bottom);
}
static void SLOT_FAST Slot_BeginShelfPaint(void)
{
    int y;slot_layout_only=0;
    if(!slot_difference)return;
    if(!slot_coverage_safe){Slot_BackgroundRange(slot_redraw_top,slot_redraw_bottom);return;}
    for(y=slot_redraw_top;y<slot_redraw_bottom;y++) {
        unsigned i,j;SlotCoverage *old=&slot_covered[y],*next=&slot_next_covered[y];
        j=0;
        for(i=0;i<old->count;i++) {
            int cursor=old->left[i],right=old->right[i];
            while(cursor<right) {
                int gap=right;
                while(j<next->count && next->right[j]<=cursor)j++;
                if(j<next->count && next->left[j]<=cursor)cursor=next->right[j]<right?next->right[j]:right;
                else {
                    if(j<next->count && next->left[j]<gap)gap=next->left[j];
                    if(Slot_CustomActive())SLOT_COPY(slot_frame+y*240+cursor,slot_custom_pixels+y*240+cursor,(gap-cursor)*2);
                    else if(slot_theme==0)SLOT_COPY(slot_frame+y*240+cursor,slot_background+y*240+cursor,(gap-cursor)*2);
                    else Slot_Rect(cursor,y,gap-cursor,1,Slot_Ground());
                    Slot_PlateRow(y,cursor,gap);
                    cursor=gap;
                }
            }
        }
    }
}
static void SLOT_FAST Slot_EndShelf(void){SlotCoverage *previous=slot_covered;slot_covered=slot_next_covered;slot_next_covered=previous;slot_old_coverage_safe=slot_coverage_safe;}
/* Text that stays readable on the console, whatever its colour. */
static void Slot_EdgedText(const char *text,int x,int y)
{
    uint16_t edge=SLOT_RGB(16,16,18);
    /* The edge is meant to overlap, so the text-bounds tests skip it. */
    unsigned scrolling=slot_scrolling_text;slot_scrolling_text=1;
    Slot_Text(text,x-1,y,edge);Slot_Text(text,x+1,y,edge);Slot_Text(text,x,y-1,edge);Slot_Text(text,x,y+1,edge);
    slot_scrolling_text=scrolling;
    Slot_Text(text,x,y,SLOT_RGB(244,239,226));
}
static void Slot_FooterText(const char *text,int x,int y)
{
    /* Plain ink on the bare background; an edge only where it sits on the console. */
    if(!Slot_CustomActive() && slot_theme &&
       slot_frame[150*240+x]==Slot_Ground() && slot_frame[150*240+x+(int)Slot_TextWidth(text)-1]==Slot_Ground()){
        Slot_Text(text,x,y,Slot_Ink());return;
    }
    if(Slot_CustomActive())Slot_Text(text,x,y,Slot_FooterInk());
    else Slot_EdgedText(text,x,y);
}
static void Slot_Clock(void)
{
    /* DS Style glyphs are 6 pixels wide and 12 high, with no resampling. */
    char username[SLOT_USERNAME_MAX+1];snprintf(username,sizeof(username),"%.*s",slot_chunky_font?7:SLOT_USERNAME_MAX,slot_username);
    Slot_FooterText(username,6,145);
    if(slot_clock_visible)Slot_FooterText(slot_time,234-(int)Slot_TextWidth(slot_time),145);
}
static void Slot_BlankShelf(void)
{
    Slot_Background();Slot_Front();Slot_Clock();
}
static void Slot_Chrome(unsigned count,unsigned index,const char *title,unsigned scroll,const char *notice)
{
    (void)count; (void)index; (void)title; (void)scroll;
    if(slot_label[0])Slot_Centred(slot_label,3,Slot_Ink());
    if(notice && *notice) {
        Slot_Rect(0,126,240,14,SLOT_RGB(40,29,28));
        Slot_Centred(notice,127,SLOT_RGB(255,211,143));
    }
    Slot_Front();
    Slot_Clock();
}
static void Slot_Empty(const char *directory,const char *error)
{
    Slot_Background();
    Slot_Centred(error&&*error?error:"Your shelf is empty",55,Slot_Ink());
    Slot_Centred("Put unzipped ROMs in",73,Slot_Ink());
    Slot_Centred(directory,85,Slot_Ink());
    Slot_Chrome(0,0,"Select + L/R: change system",0,0);
}
static int Slot_CarouselScale(int relative)
{int dist=relative<0?-relative:relative;return 25600-(dist>256?256:dist)*22;}
static int Slot_CarouselCentre(unsigned platform,int relative)
{
    int position=relative*(int)slot_shown_widths[platform];
    return 120+((position+128-(position<0))>>8);
}
static int Slot_ScaledExtent(unsigned extent,int scale)
{return (extent*scale+12800)/25600;}
static void SLOT_FAST Slot_CartQ8(const uint16_t *pixels,unsigned kind,int centre,int scale,int drop)
{
    /* Round once, in output pixels. Whole-percent scale and truncation used to
       leave a final one-percent size jump when the spring reached rest. */
    int w=Slot_ScaledExtent(slot_shown_widths[kind],scale),h=Slot_ScaledExtent(slot_shown_heights[kind],scale);
    int y=Slot_KindIsGBA(kind) ? 116-h : 126-h;
    if(drop>0) {
        /* The console slots are cut to the cartridge, so it goes in at its own
           size. A custom theme keeps its narrow slot and the cart draws back. */
        int target_w=Slot_CustomActive()?80:(int)slot_shown_widths[kind];
        int target_h=Slot_CustomActive()?(int)(slot_heights[kind]*80/slot_widths[kind]):(int)slot_shown_heights[kind];
        int foot=y+h,seated=143+target_h,catch=(141-foot)*256/(seated-foot),travel,k;
        if(drop>256)drop=256;
        /* Slot's travel/catch/creep/push path: recede to slot width first. */
        if(drop<108)travel=catch*(int)Slot_Smooth(drop*256/108)/256;
        else if(drop<159)travel=catch+8*(drop-108)/51;
        else travel=catch+8+(256-catch-8)*(int)Slot_Smooth((drop-159)*256/97)/256;
        k=travel<catch?travel*256/catch:256;
        w=w+(target_w-w)*k/256;h=h+(target_h-h)*k/256;
        y=foot+(seated-foot)*travel/256-h;
    }
    /* A small shadow anchors the selected cartridge to the desk. */
    if(slot_layout_only) {
        Slot_RecordCart(pixels,slot_widths[kind],slot_heights[kind],centre-w/2,y,w,h);
        if(slot_skeuo && scale>=95*256 && !drop){Slot_RecordSpan(y+h+2,centre-w/2+5,centre-w/2+w-5);Slot_RecordSpan(y+h+3,centre-w/2+5,centre-w/2+w-5);}
        return;
    }
    if(slot_skeuo && scale>=95*256 && drop==0) Slot_Rect(centre-w/2+5,y+h+2,w-10,2,Slot_CustomActive()?slot_custom_colours[SLOT_CT_SHADOW]:slot_theme==2?SLOT_RGB(200,200,196):slot_theme==0?SLOT_RGB(24,21,21):0);
    Slot_Image(pixels,slot_widths[kind],slot_heights[kind],centre-w/2,y,w,h);
}
static void Slot_Cart(const uint16_t *pixels,unsigned platform,int centre,int scale,int drop)
{Slot_CartQ8(pixels,platform,centre,scale*256,drop);}
static void Slot_SettingsPage(const char *title,const char *const *labels,const char *const *values,unsigned total,unsigned selected)
{
    unsigned top=selected>4?selected-4:0,i; char row[48];
    unsigned font=slot_chunky_font;
    for(i=0;i<total;i++)if(strlen(labels[i])+strlen(values[i])>21)slot_chunky_font=0;
    Slot_Background();
    Slot_Rect(18,17,204,124,Slot_PanelGround());
    Slot_Centred(title,24,Slot_PanelInk());
    for(i=0;i<6 && top+i<total;i++) {
        unsigned n=top+i; int y=47+i*14;
        uint16_t ink=Slot_PanelInk();
        if(n==selected) { Slot_Rect(25,y-2,190,12,Slot_SelectionGround()); ink=Slot_SelectionInk(); }
        int text_y=y-(slot_chunky_font?2:1);
        Slot_Text(labels[n],31,text_y,ink);
        snprintf(row,sizeof(row),"%s",values[n]);
        Slot_TextRight(row,slot_chunky_font?208:207,text_y,ink);
    }
    slot_chunky_font=font;
    Slot_Clock();
}
/* The Version row, when there is one, is first and takes a second line for the name. */
static const char *slot_panel_title="Game options";
static void Slot_GameOptionsPanel(unsigned selected,const char *const *labels,const char *const *values,
                                  unsigned count,const char *version)
{
    /* closer together when every row there can be is there */
    /* past what fits, the list scrolls with the selection */
    unsigned shown=count>(version?6u:7u)?(version?6u:7u):count,first=selected<shown?0:selected-shown+1;
    unsigned i;int step=30+(int)shown*17+(version?15:0)>140?15:17; /* keeps an edge above and below */
    int height=30+(int)shown*step+(version?15:0),top=(150-height)/2,y=top+24;
    Slot_Rect(10,top,220,height,Slot_PanelGround());
    Slot_Centred(slot_panel_title,top+7,Slot_PanelInk());
    for(i=first;i<first+shown;i++){
        unsigned two=!i && version;uint16_t ink=Slot_PanelInk();
        if(i==selected){Slot_Rect(17,y-2,206,two?29:14,Slot_SelectionGround());ink=Slot_SelectionInk();}
        Slot_Text(labels[i],slot_chunky_font?25:22,y-1,ink);
        Slot_TextRight(values[i],slot_chunky_font?214:218,y-1,ink);
        if(two){
            char line[40];
            snprintf(line,sizeof(line),"< %.30s >",version);
            Slot_Centred(line,y+13,ink);
            y+=15;
        }
        y+=step;
    }
}
static void Slot_Settings(const char *const *labels,const char *const *values,unsigned total,unsigned selected)
{Slot_SettingsPage("Settings",labels,values,total,selected);}
static void Slot_About(void)
{
    uint16_t ink=Slot_Ink();Slot_BlankShelf();
    Slot_Centred(SLOT_DISPLAY_NAME,27,ink);
    Slot_Centred(SLOT_DISPLAY_VERSION,41,ink);
    Slot_Centred("Based on slot. advance",59,ink);
    Slot_Centred("by frankiet19",72,ink);
    Slot_Centred("slot. art and design",92,ink);
    Slot_Centred("Brandon Kowalski / Markus",105,ink);
    Slot_Centred("Built on DS Style",125,ink);
    Slot_Clock();
}
static const char *Slot_KeyName(unsigned key)
{
    static const char *const names[]={"A","B","Select","Start","Right","Left","Up","Down","R","L"};
    unsigned i=0;
    while(key>1){key>>=1;i++;}
    return names[i];
}
static void Slot_Board(const uint16_t *board,int board_h,const char *title,unsigned addon,unsigned platform)
{
    Slot_Background();
    Slot_Image(board,120,board_h,60,25,120,board_h);
    Slot_Rect(28,101,184,36,SLOT_RGB(36,36,41));
    Slot_Centred(platform==0?(addon?"BOOT WITH ADDONS":"CLEAN BOOT"):"DS STYLE GB/GBC EMULATOR",105,0x7fff);
    Slot_Centred(platform==0?"LEFT/RIGHT: choose boot mode":"Emulator selected by kernel",118,SLOT_RGB(181,183,177));
    Slot_Clock();
    (void)title;
}
#endif

