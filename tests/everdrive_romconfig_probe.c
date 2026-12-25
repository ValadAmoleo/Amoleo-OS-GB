/* Runs the actual v26.1026 config reader/writer and CRC routine in mGBA.
   Only their filesystem entry points are replaced with an in-memory file. */
#include <stdint.h>
#include "slot_game_options.h"
typedef struct {unsigned done,checks,failed,open_error,read_error,write_error,mode;unsigned char file[8];} Report;
#define report ((volatile Report*)0x0203f000)
static void check(unsigned value){report->checks++;if(!value)report->failed++;}
static unsigned open_file(const char *path,const char *name,unsigned mode)
{check(!strcmp(path,"/Games/GBA/Probe.gba"));check(!strcmp(name,"romcfg.dat"));report->mode=mode;return report->open_error;}
static unsigned close_file(void){return 0;}
static unsigned read_file(void *data,unsigned size)
{check(size==8);memcpy(data,(const void*)report->file,8);return report->read_error;}
static unsigned write_file(const void *data,unsigned size)
{check(size==8);memcpy((void*)report->file,data,8);return report->write_error;}
static void veneer(unsigned address,unsigned function)
{volatile uint16_t *out=(void*)address;out[0]=0x4b00;out[1]=0x4718;*(volatile unsigned*)(address+4)=function;}
__attribute__((noreturn)) void probe(void)
{
    unsigned i;unsigned char metadata[48]={0},bytes[8];
    unsigned (*save)(void*,const char*)=(void*)0x02009f1d;
    unsigned (*load)(void*,const char*)=(void*)0x02009eb5;
    memset((void*)report,0,sizeof(*report));
    veneer(0x0200626c,(unsigned)open_file);veneer(0x020062cc,(unsigned)close_file);
    veneer(0x020062d8,(unsigned)read_file);veneer(0x020062f0,(unsigned)write_file);
    for(i=0;i<256;i++)if((i&7)<=4){
        metadata[26]=i;check(!save(metadata,"/Games/GBA/Probe.gba"));check(report->mode==0x8a);
        memcpy(bytes,(const void*)report->file,8);check(Slot_ProConfigValid(bytes));
        check(bytes[0]==1 && bytes[1]==i && !bytes[2] && !bytes[3]);
        metadata[26]=0x55;check(!load(metadata,"/Games/GBA/Probe.gba"));
        check(report->mode==1 && metadata[26]==i);
    }
    metadata[26]=0x55;report->file[7]^=1;check(!load(metadata,"/Games/GBA/Probe.gba") && metadata[26]==0x55);
    report->open_error=4;check(!load(metadata,"/Games/GBA/Probe.gba") && metadata[26]==0x55);
    report->open_error=5;check(!load(metadata,"/Games/GBA/Probe.gba") && metadata[26]==0x55);
    report->open_error=1;check(load(metadata,"/Games/GBA/Probe.gba")==1);
    report->open_error=0;report->read_error=1;check(load(metadata,"/Games/GBA/Probe.gba")==1);
    report->read_error=0;report->write_error=1;check(save(metadata,"/Games/GBA/Probe.gba")==1);
    report->done=0x47434647;while(1)__asm__ volatile("nop");
}
