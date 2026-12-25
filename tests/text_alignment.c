/* Check the visible glyph pixels, rather than only nominal character cells. */
#include <stdlib.h>
#include "slot_render.h"
static uint16_t pixels[65536];
static unsigned checks,failed;
#define CHECK(c) do{checks++;if(!(c)){failed++;printf("Alignment failure %u: %s\n",__LINE__,#c);}}while(0)
static unsigned ink_bounds(uint16_t ink,int y0,int y1,int *left,int *top,int *right,int *bottom)
{
    int x,y;unsigned found=0;*left=240;*top=160;*right=*bottom=-1;
    for(y=y0;y<y1;y++)for(x=0;x<240;x++)if(pixels[y*240+x]==ink){
        if(x<*left)*left=x;if(x>*right)*right=x;
        if(y<*top)*top=y;if(y>*bottom)*bottom=y;found=1;
    }
    return found;
}
__declspec(dllexport) unsigned run_tests(void)
{
    int left,top,right,bottom;unsigned i;char single[2]={0};
    const char *samples[]={"Settings","Game options","In-game hotkeys","Help 2/2 - In-game",
        "Amoleo OS","Brandon Kowalski / Markus","III","gyp","  Player  ","?:;.,!"};
    const char *labels[]={"In-game hotkeys"},*values[]={"Select"};
    slot_frame=pixels;slot_chunky_font=1;slot_theme=2;slot_clock_visible=0;
    for(i=33;i<127;i++){
        single[0]=i;memset(pixels,0,sizeof(pixels));Slot_Centred(single,20,0x1234);
        CHECK(ink_bounds(0x1234,0,40,&left,&top,&right,&bottom));
        CHECK(abs(left-(239-right))<=1);
    }
    for(i=0;i<sizeof(samples)/sizeof(*samples);i++){
        memset(pixels,0,sizeof(pixels));Slot_Centred(samples[i],20,0x1234);
        CHECK(ink_bounds(0x1234,0,40,&left,&top,&right,&bottom));
        CHECK(abs(left-(239-right))<=1);
        memset(pixels,0,sizeof(pixels));Slot_TextRight(samples[i],214,20,0x1234);
        CHECK(ink_bounds(0x1234,0,40,&left,&top,&right,&bottom) && right==213);
    }
    Slot_SettingsPage("In-game hotkeys",labels,values,1,0);
    CHECK(ink_bounds(Slot_PanelInk(),20,40,&left,&top,&right,&bottom));
    CHECK(abs(left-(239-right))<=1);
    CHECK(ink_bounds(Slot_SelectionInk(),43,60,&left,&top,&right,&bottom));
    CHECK(left-25>=7 && 214-right>=7 && abs((left-25)-(214-right))<=1);
    CHECK(abs((top-45)-(56-bottom))<=1);
    Slot_BlankShelf();{const char *labels[]={"In-game features","Save type"},*values[]={"Default","Flash 128K"};Slot_GameOptionsPanel(0,labels,values,2,0);}
    CHECK(ink_bounds(Slot_PanelInk(),46,63,&left,&top,&right,&bottom));
    CHECK(abs(left-(239-right))<=1);
    CHECK(ink_bounds(Slot_SelectionInk(),63,80,&left,&top,&right,&bottom));
    CHECK(left-17>=9 && 222-right>=9 && abs((left-17)-(222-right))<=1);
    CHECK(abs((top-65)-(78-bottom))<=1);
    printf("Text alignment: %u checks, %u failed\n",checks,failed);return failed;
}
__declspec(dllexport) unsigned check_count(void){return checks;}
