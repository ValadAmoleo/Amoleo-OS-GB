#include <gba.h>
#include <stdint.h>
#include <string.h>
extern const unsigned char control_start[],control_end[];
#ifndef SLOT_TEST_IRQ_ENTRY_MODE
#define SLOT_TEST_IRQ_ENTRY_MODE 0xd2
#endif
static unsigned char code[156] __attribute__((aligned(4)));
static unsigned char io_storage[0x210] EWRAM_BSS __attribute__((aligned(4)));
#define io (io_storage+12)
static volatile unsigned *const result=(unsigned*)0x0203ff00;
static volatile unsigned next_action;
static unsigned checks;
static volatile unsigned forwards,controls,expected_forwards;
#define CHECK(x) do{checks++;if(!(x)){result[0]=0xbad;result[1]=__LINE__;for(;;){}}}while(0)
static __attribute__((target("thumb"),section(".iwram"),noinline)) unsigned sample(unsigned unused)
{
    CHECK(unused==0x04000000 && forwards+1==expected_forwards);
    CHECK(*(volatile unsigned short*)0x0200008e==0xae);
    *(volatile unsigned short*)0x0200008e=0xaf;
    if(*(volatile unsigned short*)0x02000084&1){
        *(volatile unsigned short*)0x0200008e=0xae;return 0;
    }
    controls++;*(volatile unsigned short*)0x0200008e=0xae;return next_action;
}
static void game_irq(void)
{
    unsigned psr;__asm__ volatile("mrs %0,cpsr":"=r"(psr));
    forwards++;CHECK((psr&31)==(SLOT_TEST_IRQ_ENTRY_MODE&31));
    CHECK(*(volatile unsigned short*)0x0200008e==0xaa);
}
static void poll(unsigned action,unsigned cheats,unsigned busy)
{
    unsigned i;
    memcpy(code,control_start,156);
    for(i=0;i<156;i+=4){
        if(*(unsigned*)(code+i)==SLOT_ED_IRQ_CONTROL_ENTRY)*(unsigned*)(code+i)=(unsigned)sample;
        if(*(unsigned*)(code+i)==0xe3a01302)*(unsigned*)(code+i)=0xe3a01402;
    }
    if(cheats)*(unsigned*)(code+SLOT_ED_IRQ_CHEAT_BRANCH)=0xe1a00000;
    next_action=action;expected_forwards=forwards+1;
    *(volatile unsigned short*)0x0200008e=0xaa;
    *(volatile unsigned short*)0x02000084=busy;
    *(unsigned*)(io+0x200)=0x10000;
    *(unsigned*)(io-12)=(unsigned)game_irq;
    *(unsigned*)0x03007ff4=(unsigned)game_irq;
    register void *r0 __asm__("r0")=io;
    __asm__ volatile("msr cpsr_c,%2\n\tmov lr,pc\n\tbx %1\n\tmsr cpsr_c,#0xdf":"+r"(r0):"r"(code),"r"(SLOT_TEST_IRQ_ENTRY_MODE):"r1","r2","r3","r12","lr","cc","memory");
}
int main(void)
{
    unsigned cycle,cheats;
    REG_IME=0;
    for(cheats=0;cheats<2;cheats++)for(cycle=0;cycle<4;cycle++){
        volatile unsigned *capture=(unsigned*)0x0203ff20,*cheat=(unsigned*)0x0203ff24;
        unsigned before=*capture,cbefore=*cheat,old=forwards;
        poll(0,cheats,0);result[2]=*capture;result[3]=*cheat;result[4]=forwards;result[5]=old;result[6]=cheats;CHECK(*capture==before && *cheat==cbefore+cheats && forwards==old+1);
        cbefore=*cheat;poll(1,cheats,0);result[2]=*capture;result[3]=*cheat;result[4]=forwards;result[5]=old;result[6]=cheats;CHECK(*capture==before+1 && *cheat==cbefore && forwards==old+2);
        poll(2,cheats,0);result[2]=*capture;result[3]=*cheat;result[4]=forwards;result[5]=old;result[6]=cheats;CHECK(*capture==before+2 && *cheat==cbefore && forwards==old+3);
    }
    for(cheats=0;cheats<2;cheats++){
        unsigned calls=controls,old=forwards,before=*(volatile unsigned*)0x0203ff20;
        unsigned cbefore=*(volatile unsigned*)0x0203ff24;
        poll(2,cheats,1);
        result[2]=controls;result[3]=calls;result[4]=forwards;result[5]=old;
        CHECK(controls==calls && forwards==old+1);
        CHECK(*(volatile unsigned*)0x0203ff20==before);
        CHECK(*(volatile unsigned*)0x0203ff24==cbefore+cheats);
    }
    result[0]=0x600d;result[1]=checks;for(;;){}
}
