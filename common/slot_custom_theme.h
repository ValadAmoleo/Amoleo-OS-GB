/* Shared on-card theme format. Native GBA RGB555; no decoding while browsing. */
#ifndef SLOT_CUSTOM_THEME_H
#define SLOT_CUSTOM_THEME_H
#include <stdint.h>
#include <string.h>
#define SLOT_CUSTOM_HEADER 40u
#define SLOT_CUSTOM_PIXELS (240u*160u+4u*240u*19u)
#define SLOT_CUSTOM_BYTES (SLOT_CUSTOM_PIXELS*2u)
enum { SLOT_CT_FOOTER, SLOT_CT_INK, SLOT_CT_PANEL, SLOT_CT_PANEL_INK,
       SLOT_CT_SELECTION, SLOT_CT_SELECTION_INK, SLOT_CT_SHADOW, SLOT_CT_TINT };
static const uint16_t *slot_custom_pixels;
static uint16_t slot_custom_colours[8];
static unsigned slot_custom_ready;
static unsigned slot_time_theme;
static unsigned Slot_Custom16(const unsigned char *p){return p[0]|((unsigned)p[1]<<8);}
static uint32_t Slot_Custom32(const unsigned char *p)
{return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static uint32_t Slot_CustomCRC(uint32_t crc,const unsigned char *p,unsigned n)
{
    static const uint32_t table[16]={0,0x1db71064,0x3b6e20c8,0x26d930ac,
        0x76dc4190,0x6b6b51f4,0x4db26158,0x5005713c,0xedb88320,0xf00f9344,
        0xd6d6a3e8,0xcb61b38c,0x9b64c2b0,0x86d3d2d4,0xa00ae278,0xbdbdf21c};
    while(n--){crc^=*p++;crc=(crc>>4)^table[crc&15];crc=(crc>>4)^table[crc&15];}return crc;
}
static unsigned Slot_CustomHeaderValid(const unsigned char *h)
{
    unsigned i;if(memcmp(h,"SLTTHM1\0",8) || Slot_Custom16(h+8)!=240 ||
       Slot_Custom16(h+10)!=160 || Slot_Custom32(h+12)!=SLOT_CUSTOM_BYTES || Slot_Custom32(h+36))return 0;
    for(i=0;i<8;i++)if(Slot_Custom16(h+16+i*2)&0x8000)return 0;
    return 1;
}
static void Slot_CustomInstall(const unsigned char *h,const uint16_t *pixels)
{
    unsigned i;for(i=0;i<8;i++)slot_custom_colours[i]=Slot_Custom16(h+16+i*2);
    slot_custom_pixels=pixels;slot_custom_ready=1;
}
static unsigned Slot_CustomActive(void){return slot_theme==3 && slot_custom_ready;}
/* Time of day is Light by day and Dark by night, read from the cartridge's
   clock; slot_theme always holds the one in use. */
static const char *Slot_ThemeName(void)
{return slot_time_theme?"Time of day":slot_theme==0?"Wood":slot_theme==1?"Dark":slot_theme==2?"Light":"Custom";}
static void Slot_ApplyTimeTheme(const char *time)
{
    unsigned hour;
    if(!slot_time_theme)return;
    hour=(time[0]-'0')*10u+(time[1]-'0');
    slot_theme=time[0]>='0' && time[0]<='2' && hour>=7 && hour<19?2:1;
}
static unsigned Slot_ThemeCount(void){return slot_custom_ready?5:4;}
static void Slot_CycleTheme(int direction)
{
    static const unsigned char order[]={1,2,4,0,3}; /* 4 is Time of day */
    unsigned count=Slot_ThemeCount(),current=slot_time_theme?4:slot_theme,i;
    for(i=0;i<count && order[i]!=current;i++);
    current=order[(i%count+count+direction)%count];
    slot_time_theme=current==4;
    if(!slot_time_theme)slot_theme=current;
}
#endif
