#define SLOT_ED_IRQ_TEST 1
#include "../platform/everdrive-pro/native_hotkey_runtime.c"
static U values[3],keys,clock_value,timer_index,mode,packets,packet_pos,checks,failed,fade_calls;
static U pending_state,pending;
static U mcu_busy,status_reads;
static B packet[26];
#define CHECK(x) do{checks++;if(!(x))failed++;}while(0)
H SlotEd_TestRead(U reg)
{
    CHECK(mode==0xaf);
    if(reg==3){CHECK(timer_index<2);return (clock_value>>(timer_index++*8))&255;}
    if(reg==2){CHECK(!packet_pos && !pending);status_reads++;return mcu_busy;}
    CHECK(0);return 0;
}
void SlotEd_TestWrite(U reg,H value)
{
    if(reg==7){
        /* IRQ polling must never expose menu PSRAM to a game's ROM DMA. */
        CHECK(value==0xaf || value==0xae);mode=value;return;
    }
    if(reg==3){CHECK(value==0);timer_index=0;return;}
    CHECK(reg==0 && mode==0xaf && value<=255);
    packet[packet_pos++]=(B)value;
    if(packet_pos==26){
        static const B expected[]={0x2b,0xd4,0x33,0xcc,0x10,0,0,0,0,0xf4,0x05,0x85,0x08,4,0,0,0,0x10,0x13,0,0,0};
        U i,v=0;for(i=0;i<22;i++)CHECK(packet[i]==expected[i]);
        for(i=0;i<4;i++)v|=(U)packet[22+i]<<(i*8);
        pending_state=v;pending=1;packets++;packet_pos=0;
    }
}
U SlotEd_TestConfig(U index){CHECK(mode==0xaf && index<3);return values[index];}
U SlotEd_TestKeys(void){return keys;}
void SlotEd_TestExitFade(U io)
{
    CHECK(io==0 && mode==0xaf && pending && pending_state==2);
    fade_calls++;
}
static U poll(U held,U time)
{
    U action,before=status_reads;keys=held;clock_value=time;mode=0xae;action=SlotEd_IrqControl(0);
    CHECK(mode==0xae && !packet_pos && status_reads==before+1);
    /* The hardware completes the queued packet after the poll has returned.
       No MCU status spin or immediate state readback may be required. */
    if(pending){values[0]=pending_state;pending=0;}
    mode=0xae;return action;
}
__attribute__((dllexport)) int run_tests(void)
{
    U key,cycle,i,start,old_packets;checks=failed=fade_calls=0;
    for(key=1;key<=512;key<<=1){
        values[0]=0;values[1]=key;values[2]=key==1?12:3;
        for(cycle=0;cycle<4;cycle++){
            CHECK(poll(values[2],100)==1 && values[0]==0xa2);
            CHECK(!poll(values[2],3200));CHECK(!poll(0,3201) && !values[0]);
        }
        start=0xfffffff0u;
        CHECK(!poll(key,start));old_packets=packets;
        for(i=0;i<200;i++)CHECK(!poll(key,start+2999));
        CHECK(packets==old_packets); /* no writes/polls accelerate elapsed time */
        CHECK(poll(key,start+3000)==2 && values[0]==2);
        CHECK(!poll(0,start+3001) && !values[0]);
        CHECK(!poll(key,10000));CHECK(!poll(0,12000));
        CHECK(!poll(key,13000));CHECK(!poll(key,15999));CHECK(poll(key,16000)==2);
        poll(0,16001);
        CHECK(!poll(key,17000));CHECK(poll(values[2],20000)==1); /* chord wins */
        poll(0,20001);
    }
    values[0]=0;values[1]=0;values[2]=12;
    CHECK(!poll(4,0));CHECK(!poll(4,60000));CHECK(poll(12,60001)==1);
    /* Rapid taps still reach the game, clear their hold state, and never
       capture it or accumulate enough time to eject. Repeat for every key. */
    for(key=1;key<=512;key<<=1){
        values[0]=0;values[1]=key;values[2]=key==1?12:3;
        for(i=0;i<120;i++){
            CHECK(!poll(key,200000+i*200));
            CHECK(!poll(0,200016+i*200) && !values[0]);
        }
    }
    CHECK(fade_calls==20);
    values[0]=0;values[1]=4;values[2]=12;mcu_busy=1;old_packets=packets;
    CHECK(!poll(4,1000) && !values[0]);CHECK(!poll(12,1001) && !values[0]);
    CHECK(packets==old_packets);
    mcu_busy=0;CHECK(poll(12,1002)==1 && values[0]==0xa2);poll(0,1003);
    return failed;
}
__attribute__((dllexport)) U check_count(void){return checks;}
