/* The patcher. The front end carries it; return.s copies it into console memory
   and points the stock menu's launch call at it. With the game and its save
   loaded, it hooks the game and then makes that call. Freestanding, no data. */
#include "hook.h"

typedef unsigned int u32;
extern const u32 x5_payload[],x5_payload_back[],x5_payload_note[],x5_payload_end[];
extern const u32 x5_scan[],x5_scan_end[];
extern const u32 x5_payload_cfg[],x5_payload_backup[];
#define OFFSET(label) ((u32)(label)-(u32)x5_payload)

#define ROM        ((volatile u32*)0x08000000)
#define STATE      (*(const unsigned char**)0x0300006c) /* the stock menu's */
#define SCAN_RAM   ((u32*)0x03004000)
#define HIGH       0x01f00000 /* clear of any emulator and its game */
#define TOP        (X5_NOTE_RETURN-0x08000000)
#define EMULATOR_SCAN 0x80000

static void copy(volatile u32 *to,const u32 *from,u32 bytes)
{
    u32 i;
    for(i=0;i<bytes/4;i++)to[i]=from[i];
}
/* Somewhere in cartridge memory the game doesn't use: after it, or else a run
   of padding inside it. 0 when there is nowhere. */
static u32 place(u32 size,u32 length)
{
    u32 at=(size+255)&~255u,i;
    if(size<TOP && at+length<=TOP)return at;
    for(at=(TOP-length)&~255u;at>=0x00400000;at-=256){
        u32 fill=ROM[at/4];
        if(fill!=0 && fill!=0xffffffffu)continue;
        for(i=1;i<length/4 && ROM[at/4+i]==fill;i++);
        if(i==length/4)return at;
    }
    return 0;
}
static void hook(void)
{
    const X5Note *note=(const X5Note*)X5_HOOK_NOTE;
    const unsigned char *state=STATE;
    u32 length=(u32)x5_payload_end-(u32)x5_payload;
    u32 emulator=state[0x15f],size=*(const u32*)(state+0x148),entry=ROM[0],at,scan,backup;

    if(!X5_NoteValid(note) || (entry>>24)!=0xea)return;
    /* With room for the screen too there is a menu; without, only the hold */
    at=emulator?HIGH:place(size,length+X5_BACKUP);
    backup=at?0x08000000+at+length:0;
    if(!at)at=place(size,length);
    if(!at)return;
    scan=emulator?EMULATOR_SCAN:size>0x02000000?0x02000000:size;
    copy(SCAN_RAM,x5_scan,(u32)x5_scan_end-(u32)x5_scan);
    /* from 0xC0: the header holds no code */
    if(!((u32(*)(u32,u32))SCAN_RAM)(0x080000c0,0x08000000+scan))return;
    copy(ROM+at/4,x5_payload,length);
    /* The whole address, sign and all, of the branch the game started with */
    ROM[(at+((u32)x5_payload_back-(u32)x5_payload))/4]=0x08000008+((int)(entry<<8)>>6);
    copy(ROM+(at+((u32)x5_payload_note-(u32)x5_payload))/4,(const u32*)note,X5_NOTE_SIZE);
    ROM[(at+OFFSET(x5_payload_cfg))/4]=*(const unsigned short*)X5_STOCK_CFG&~X5_CFG_OPEN;
    ROM[(at+OFFSET(x5_payload_backup))/4]=backup;
    ROM[0]=0xea000000|((at-8)/4);
}
__attribute__((section(".text.entry"),used))
void x5_hook(u32 quick)
{
    hook();
    ((void(*)(u32))(X5_STOCK_LAUNCH+1))(quick);
}
