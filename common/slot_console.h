/* The console the card is in: which strip the shelf's foot shows, its colour,
   and the Time of day theme. */
#ifndef SLOT_CONSOLE_H
#define SLOT_CONSOLE_H
#include "slot_console_art.h"
enum { SLOT_GBA_MODELS=4, SLOT_FIRST_DS=4, SLOT_DS_MODELS=2, SLOT_CONSOLE_PLAYER=6 };
static unsigned slot_gba_model,slot_ds_model,slot_gb_player;
static unsigned slot_tints; /* two bits of colour for each console */
static unsigned slot_ds_known,slot_ds;

#ifndef __arm__
static unsigned slot_bios_sum=0xbaae187f;
#endif
/* The BIOS differs by one byte between a GBA and a DS in GBA mode. Nothing
   tells the GBA, SP, Micro and Pocket apart, so those are chosen by hand. */
static unsigned Slot_IsDS(void)
{
    if(!slot_ds_known){
#ifdef __arm__
        register unsigned sum __asm__("r0");
#ifdef __thumb__
        __asm__ volatile("swi 0x0d":"=r"(sum)::"r1","r2","r3","memory");
#else
        __asm__ volatile("swi 0x0d0000":"=r"(sum)::"r1","r2","r3","memory");
#endif
        slot_ds=sum==0xbaae1880;
#else
        slot_ds=slot_bios_sum==0xbaae1880;
#endif
        slot_ds_known=1;
    }
    return slot_ds;
}
static unsigned Slot_Console(void)
{return Slot_IsDS()?SLOT_FIRST_DS+slot_ds_model:slot_gb_player?SLOT_CONSOLE_PLAYER:slot_gba_model;}
static unsigned Slot_Tint(unsigned console)
{unsigned tint=(slot_tints>>(console*2))&3;return tint<slot_tint_counts[console]?tint:0;}
static void Slot_CycleTint(unsigned console,int direction)
{
    unsigned count=slot_tint_counts[console],tint=(Slot_Tint(console)+count+direction)%count;
    slot_tints=(slot_tints&~(3u<<(console*2)))|(tint<<(console*2));
}
static uint16_t Slot_Mix(uint16_t colour,int percent)
{
    unsigned i,out=0;
    for(i=0;i<15;i+=5){
        int v=(colour>>i)&31;
        v+=percent>0?(31-v)*percent/100:v*percent/100;
        out|=(unsigned)v<<i;
    }
    return out;
}
static unsigned Slot_Luma(uint16_t c)
{return (c&31)*3+((c>>5)&31)*6+((c>>10)&31);} /* 0 to 310 */
static void Slot_ConsolePalette(uint16_t *palette)
{
    unsigned i,console=Slot_Console();
    uint16_t tint=slot_tints_rgb[console][Slot_Tint(console)];
    /* A dark console on a dark ground needs a light edge to be seen. */
    unsigned lift=slot_theme<2 && Slot_Luma(tint)<90;
    for(i=0;i<SLOT_SHADES;i++){
        const SlotShade *s=&slot_shades[i];int mix=s->mix;
        uint16_t base=s->base==1?tint:s->base==2?SLOT_RGB(188,190,196):s->fixed;
        if(!slot_skeuo && mix>0)mix=0; /* flat art has no highlights */
        if(lift && mix<=-60 && s->base==1)mix=28;
        palette[i]=Slot_Mix(base,mix);
    }
}
static const char *const slot_console_keys[]={"TimeTheme","GbaModel","DsModel","GbPlayer","Tints"};
/* Settings file support: the limit of one of these keys, or 0 for any other. */
static unsigned Slot_ConsoleLimit(const char *name)
{
    static const unsigned limits[]={2,SLOT_GBA_MODELS,SLOT_DS_MODELS,2,1u<<(SLOT_CONSOLES*2)};
    unsigned i;
    for(i=0;i<5;i++)if(!strcmp(name,slot_console_keys[i]))return limits[i];
    return 0;
}
static unsigned Slot_ConsoleSet(const char *name,unsigned value)
{
    unsigned limit=Slot_ConsoleLimit(name);
    if(!limit || value>=limit)return 0;
    if(!strcmp(name,"TimeTheme"))slot_time_theme=value;
    else if(!strcmp(name,"GbaModel"))slot_gba_model=value;
    else if(!strcmp(name,"DsModel"))slot_ds_model=value;
    else if(!strcmp(name,"GbPlayer"))slot_gb_player=value;
    else slot_tints=value;
    return 1;
}
static void Slot_ConsoleDefaults(void)
{slot_time_theme=slot_gba_model=slot_ds_model=slot_gb_player=slot_tints=0;}
static const char *Slot_ConsoleConfig(char *out,unsigned size)
{
    snprintf(out,size,"TimeTheme=%u\nGbaModel=%u\nDsModel=%u\nGbPlayer=%u\nTints=%u\n",
             slot_time_theme,slot_gba_model,slot_ds_model,slot_gb_player,slot_tints);
    return out;
}
#endif
