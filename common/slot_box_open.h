/* Finding and opening a game's box art, for the builds that show it. */
#ifndef SLOT_BOX_OPEN_H
#define SLOT_BOX_OPEN_H
#include "slot_box.h"
#include "slot_box_view.h"
#include "slot_box_close.h"
#include "slot_manual.h"
/* The box file for the current game, named like its cartridge art. */
static void Slot_BoxPath(char *path,unsigned size)
{
    char stem[100];
    Slot_Stem(slot_index[slot_platform],stem,sizeof(stem));
    snprintf(path,size,SLOT_DIR "/BOXES/%s/%s.box",slot_platform_names[Slot_MenuPlatform()],stem);
}
static unsigned Slot_HasBox(void)
{
    char path[256];
    Slot_BoxPath(path,sizeof(path));
    if(f_open(&gfile,path,FA_READ)!=FR_OK) return 0;
    f_close(&gfile);
    return 1;
}
static void Slot_ManualPath(char *path,unsigned size)
{
    char stem[100];
    Slot_Stem(slot_index[slot_platform],stem,sizeof(stem));
    snprintf(path,size,SLOT_DIR "/MANUALS/%s/%s.man",slot_platform_names[Slot_MenuPlatform()],stem);
}
static unsigned Slot_HasManual(void)
{
    char path[256];
    Slot_ManualPath(path,sizeof(path));
    if(f_open(&gfile,path,FA_READ)!=FR_OK) return 0;
    f_close(&gfile);
    return 1;
}
/* Like the box viewer, this leaves the screen in its own mode. */
static void Slot_ReadManual(void)
{
    char path[256];unsigned good=0;
    Slot_ManualPath(path,sizeof(path));
    if(f_open(&gfile,path,FA_READ)==FR_OK) {
        good=Manual_Read(&gfile);
        f_close(&gfile);
    }
    Slot_InvalidateFast();
    if(!good){Box_Leave();Slot_Message("Manual could not be read","B: return");wait_btn();}
}
/* Loads into the frame buffer's memory (the menu redraws itself afterwards). */
static void Slot_ViewBox(void)
{
    char path[256],stem[100];
    unsigned char *data=(unsigned char*)pReadCache;
    char big[256];
    SlotBox box;BoxViewState state={0};UINT got=0;unsigned size,good,closeups=0;int face;
    Slot_BoxPath(path,sizeof(path));
    Slot_Stem(slot_index[slot_platform],stem,sizeof(stem));
    strcpy(big,path);strcpy(big+strlen(big)-3,"big"); /* the close-ups, if made */
    if(f_open(&gfile,big,FA_READ)==FR_OK) {
        unsigned char head[8];
        if(f_read(&gfile,head,sizeof(head),&got)==FR_OK) closeups=Big_Faces(head,got);
        f_close(&gfile);
    }
    while(1) {
        /* a close-up uses the same memory, so the box is read again after one */
        good=0;
        if(f_open(&gfile,path,FA_READ)==FR_OK) {
            size=f_size(&gfile);
            if(size<=BOX_FILE_LIMIT && f_read(&gfile,data,size,&got)==FR_OK && got==size)
                good=Box_Parse(&box,data,size);
            f_close(&gfile);
        }
        if(!good) break;
        face=Box_View(&box,stem,&state,closeups);
        if(face<0) break;
        good=0;
        if(f_open(&gfile,big,FA_READ)==FR_OK) {
            int side=face;
            good=Box_CloseUp(&gfile,&side,closeups);
            f_close(&gfile);
            if(side!=face) Box_TurnTo(&state,side); /* come back to where you got to */
            face=side;
        }
        if(!good) closeups&=~(1u<<face); /* unreadable: just the box for this one */
    }
    Slot_InvalidateFast();
    if(!good){Box_Leave();Slot_Message("Box art could not be read","B: return");wait_btn();}
}
#endif
