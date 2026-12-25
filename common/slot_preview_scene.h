/* Theme editor scene: the exact shared firmware drawing path, no imitation UI. */
#ifndef SLOT_PREVIEW_SCENE_H
#define SLOT_PREVIEW_SCENE_H
#include "slot_render.h"
#include "slot_fast_cache.h"
static void Slot_PreviewScene(uint16_t *frame,const uint16_t *carts,unsigned style,unsigned chunky,unsigned titles,unsigned settings)
{
    const uint16_t *sources[5]={0,carts,carts+120*71,carts+2*120*71,0};
    slot_frame=frame;slot_platform=0;slot_skeuo=style;slot_partial_motion=0;
    slot_clock_visible=1;strcpy(slot_time,"12:34");strcpy(slot_username,"Player");
    slot_chunky_font=chunky;slot_show_titles=titles;
    Slot_InvalidateFast();slot_old_coverage_safe=0;
    if(settings){
#ifdef SLOT_EVERDRIVE_PRO
        const char *labels[]={"Appearance","Skeuomorphic","Animation","Wrap carousel","UI sounds","Remember shelf"};
        const char *values[]={"Custom",style?"On":"Off","On","On","On","On"};
#else
        const char *labels[]={"Appearance","Skeuomorphic","Animation","Wrap carousel","UI sounds","In-game features"};
        const char *values[]={"Custom",style?"On":"Off","On","On","On","Addons"};
#endif
        Slot_Settings(labels,values,6,0);
    }else{
        Slot_DrawShelfCarts(sources,0,0,0);Slot_Chrome(3,1,"Pokemon Emerald",0,0);
        if(titles){Slot_BackgroundRange(128,141);Slot_Centred("Pokemon Emerald",128,Slot_Ink());}
    }
}
#endif
