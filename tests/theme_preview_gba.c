/* Execute the editor scene on ARM7TDMI and expose its actual VRAM for comparison. */
#include <gba_video.h>
#include <gba_interrupt.h>
#include <gba_systemcalls.h>
#include "slot_preview_scene.h"
extern const unsigned char theme_blob[],carts_flat[],carts_real[];
static uint16_t frame[65536] EWRAM_BSS;
#define CONTROL ((volatile unsigned*)0x0203f000)
int main(void)
{
    unsigned previous=~0u;irqInit();irqEnable(IRQ_VBLANK);SetMode(MODE_3|BG2_ENABLE);
    Slot_CustomInstall(theme_blob,(const uint16_t*)(theme_blob+SLOT_CUSTOM_HEADER));slot_theme=3;
    while(1){
        unsigned command=CONTROL[0];
        if(previous!=command){
            if((command>>4)>0 && (command>>4)<=3){slot_custom_ready=0;slot_theme=(command>>4)-1;}
            else {Slot_CustomInstall(theme_blob,(const uint16_t*)(theme_blob+SLOT_CUSTOM_HEADER));slot_theme=3;}
            Slot_PreviewScene(frame,(const uint16_t*)(command&1?carts_real:carts_flat),command&1,(command>>1)&1,(command>>2)&1,(command>>3)&1);
            VBlankIntrWait();dmaCopy(frame,(void*)0x06000000,240*160*2);previous=command;CONTROL[1]=command+1;
        }
        VBlankIntrWait();
    }
}
