/* Keep normal handoffs black; display diagnostics only for an actual failure. */
#ifndef SLOT_ED_BOOT_DIAG_H
#define SLOT_ED_BOOT_DIAG_H
#include <gba.h>
#include "slot_assets.h"
#define SLOT_ED_DIAG_ADDRESS 0x0203ffe0u
static void SlotEd_BlackScreen(void)
{
    REG_BLDCNT=0x00ff;REG_BLDY=16;REG_DISPCNT=MODE_3|BG2_ENABLE;
}
static void SlotEd_DiagText(const char *text,unsigned x,unsigned y)
{
    volatile u16 *screen=(volatile u16*)0x06000000;
    while(*text && x+6<240){unsigned c=(unsigned char)*text++,row,col;if(c>127)c='?';
        for(row=0;row<12;row++)for(col=0;col<6;col++)if(slot_font[c][row]&(128>>col))screen[(y+row)*240+x+col]=0x7fff;
        x+=6;}
}
static void SlotEd_DiagStage(unsigned stage,const char *text,unsigned detail)
{
    volatile u16 *screen=(volatile u16*)0x06000000;char number[9];unsigned i;
    *(volatile unsigned*)SLOT_ED_DIAG_ADDRESS=stage;
    REG_DISPCNT=MODE_3|BG2_ENABLE;REG_BLDCNT=0;REG_BLDY=0;
    for(i=0;i<240*160;i++)screen[i]=0;
    SlotEd_DiagText("Amoleo OS - boot test",12,24);SlotEd_DiagText(text,12,55);
    for(i=0;i<8;i++)number[i]="0123456789ABCDEF"[(detail>>(28-i*4))&15];
    number[8]=0;
    SlotEd_DiagText(number,12,77);
}
#endif
