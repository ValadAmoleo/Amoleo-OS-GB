/* Native preview library built from the same C renderer as all three kernels. */
#include "slot_preview_scene.h"
static uint16_t preview_frame[65536];
__declspec(dllexport) unsigned slot_theme_preview(const unsigned char *theme,unsigned size,
    const uint16_t *carts,unsigned style,unsigned chunky,unsigned titles,unsigned settings,uint16_t *out)
{
    if(size!=SLOT_CUSTOM_HEADER+SLOT_CUSTOM_BYTES || !Slot_CustomHeaderValid(theme) ||
       (Slot_CustomCRC(Slot_CustomCRC(0xffffffffu,theme,32),theme+SLOT_CUSTOM_HEADER,SLOT_CUSTOM_BYTES)^0xffffffffu)!=Slot_Custom32(theme+32))return 0;
    Slot_CustomInstall(theme,(const uint16_t*)(theme+SLOT_CUSTOM_HEADER));slot_theme=3;
    Slot_PreviewScene(preview_frame,carts,style,chunky,titles,settings);
    memcpy(out,preview_frame,240*160*2);return 1;
}

/* Regression entry point for the firmware's compiled Wood/Dark/Light assets. */
__declspec(dllexport) unsigned slot_stock_preview(unsigned appearance,const uint16_t *carts,
    unsigned style,unsigned chunky,unsigned titles,unsigned settings,uint16_t *out)
{
    if(appearance>2)return 0;
    slot_custom_ready=0;slot_theme=appearance;
    Slot_PreviewScene(preview_frame,carts,style,chunky,titles,settings);
    memcpy(out,preview_frame,240*160*2);return 1;
}
