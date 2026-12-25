/* Executed from the cartridge's on-chip MICC window, never from game RAM.
   CPU stores to mapped cartridge ROM are not a persistent state interface.
   State lives in the spare MICC tail, written through the MCU FCI protocol.
   Keep game PSRAM mapped throughout polling, including short taps: display
   DMA may still be reading it while the CPU executes this IRQ handler. */
#include "native_hotkey_layout.h"
typedef unsigned U;
typedef unsigned short H;
typedef unsigned char B;
static volatile H *const ed=(volatile H*)0x08000080;
#ifdef SLOT_ED_IRQ_TEST
extern H SlotEd_TestRead(U reg);
extern void SlotEd_TestWrite(U reg,H value);
extern U SlotEd_TestConfig(U index);
extern U SlotEd_TestKeys(void);
#define READ(reg) SlotEd_TestRead(reg)
#define WRITE(reg,value) SlotEd_TestWrite(reg,value)
#define CONFIG(index) SlotEd_TestConfig(index)
#define KEYS(io) SlotEd_TestKeys()
#define CONTROL_READ(reg) READ(reg)
#define CONTROL_WRITE(reg,value) WRITE(reg,value)
extern void SlotEd_TestExitFade(U io);
#define EXIT_FADE(io) SlotEd_TestExitFade(io)
#else
#define READ(reg) ed[reg]
#define WRITE(reg,value) (ed[reg]=(value))
#define CONFIG(index) (((const volatile U*)SLOT_ED_IRQ_STATE_ADDRESS)[index])
#define KEYS(io) (~*(volatile H*)((io)+0x130)&1023)
#define CONTROL_READ(reg) regs[reg]
#define CONTROL_WRITE(reg,value) (regs[reg]=(value))
/* All fade instructions stay in MICC. No menu-bank code is needed while
   the game frame is still visible; register unlocking stays in MICC too. */
static __attribute__((noinline,noclone)) void exit_fade(U io)
{
    volatile H *gpu=(volatile H*)io;
    U level;
    while(gpu[3]<160){}
    gpu[0x104]=0;
    gpu[0x5d]=gpu[0x63]=gpu[0x69]=gpu[0x6f]=0;
    gpu[0x42]=0;
    *(volatile U*)(io+0x48)|=0x20202020;
    gpu[0x28]=255;
    for(level=0;level<=16;level+=2){
        gpu[0x2a]=level;
        while(gpu[3]>=160){}
        while(gpu[3]<160){}
    }
    gpu[0]=0;
}
#define EXIT_FADE(io) exit_fade(io)
#endif
static const B write_command[]={0x2b,0xd4,0x33,0xcc,0x10,
    0,0,0,0,SLOT_ED_IRQ_STATE_FCI&255,(SLOT_ED_IRQ_STATE_FCI>>8)&255,
    (SLOT_ED_IRQ_STATE_FCI>>16)&255,(SLOT_ED_IRQ_STATE_FCI>>24)&255,
    4,0,0,0,0x10,0x13,0,0,0};
static __attribute__((noinline)) void commit(U state)
{
    U i;
    for(i=0;i<sizeof(write_command);i++)WRITE(0,write_command[i]);
    for(i=0;i<4;i++)WRITE(0,(state>>(i*8))&255);
    /* FIFO packets are complete before returning. The controller checks MCU
       idle before polling again; no key transition blocks the game's IRQ. */
}
U SlotEd_IrqControl(U io)
{
#ifndef SLOT_ED_IRQ_TEST
    /* Keep a single register base rather than separate absolute literals;
       the full guarded controller/fade must fit the native MICC slack. */
    volatile H *regs=ed;__asm__ volatile("" : "+r"(regs));
#endif
    U held=KEYS(io),hold,menu,state,next,action=0;
    CONTROL_WRITE(7,SLOT_ED_IRQ_OPEN_GAME);
    if(CONTROL_READ(2)&1)goto done;
    state=CONFIG(0);next=state;hold=CONFIG(1);menu=CONFIG(2);
    if((state&3)>=2){if(!(held&(hold|menu)))next=0;}
    else if((held&menu)==menu){next=0xa2;action=1;}
    else if(!(held&hold))next=0;
    else{
        U clock;CONTROL_WRITE(3,0);
        /* 16-bit milliseconds cover the three-second hold, including wrap.
           Each new read resets the SDK timer latch's byte index. */
        clock=CONTROL_READ(3);clock|=(U)CONTROL_READ(3)<<8;
        if(!state)next=(clock<<2)|1;
        else if((H)(clock-(state>>2))>=3000){next=2;action=2;}
    }
    if(next!=state)commit(next);
    if(action==2)EXIT_FADE(io);
done:
    CONTROL_WRITE(7,SLOT_ED_IRQ_LOCK_GAME);
    return action;
}
