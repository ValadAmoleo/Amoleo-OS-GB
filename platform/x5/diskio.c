/* FatFs over Krikzz's EverDrive GBA mini SD driver. Transfers to or from
   cartridge memory, or unaligned ones, go through an EWRAM bounce buffer: the
   driver's direct-to-ROM path must not run while code executes from there. */
#include <gba.h>
#include <string.h>
#include <stdint.h>
#include "ff.h"
#include "diskio.h"

unsigned char ed_init(void);
unsigned char diskInit(void);
void diskAttach(unsigned char type);
unsigned char diskRead(unsigned int sector,unsigned char *data,unsigned short count);
unsigned char diskWrite(unsigned int sector,void *data,unsigned short count);
unsigned char diskCloseRW(void);

static unsigned char bounce[512] EWRAM_BSS __attribute__((aligned(4)));
static unsigned ready;
unsigned slot_sd_error; /* diskInit's code, for the failure screen */
/* The X5's boot loader starts the card and leaves its type here, in the copy of
   the menu it loaded: FF means nothing was left. */
#define CARD_NOTE (*(volatile u16*)0x080000d0u)

static unsigned direct(const void *data)
{
    uintptr_t at=(uintptr_t)data;
    return !(at&1) && at<0x08000000u;
}
DSTATUS disk_status(BYTE drive){return drive || !ready?STA_NOINIT:0;}
DSTATUS disk_initialize(BYTE drive)
{
    if(drive)return STA_NOINIT;
    ed_init();
    if((CARD_NOTE&0xff)!=0xff){diskAttach(CARD_NOTE&0xff);ready=1;}
    else{slot_sd_error=diskInit();ready=!slot_sd_error;}
    return ready?0:STA_NOINIT;
}
DRESULT disk_read(BYTE drive,BYTE *data,LBA_t sector,UINT count)
{
    if(drive || !ready)return RES_NOTRDY;
    /* The driver leaves the card streaming and carries on if the next read
       follows on. Stop after every read so each one asks for its own sector. */
    if(direct(data)){
        DRESULT result=diskRead(sector,data,count)?RES_ERROR:RES_OK;
        diskCloseRW();
        return result;
    }
    while(count--){
        if(diskRead(sector++,bounce,1) || diskCloseRW())return RES_ERROR;
        if((uintptr_t)data&1)memcpy(data,bounce,512);
        else dmaCopy(bounce,data,512);
        data+=512;
    }
    return RES_OK;
}
DRESULT disk_write(BYTE drive,const BYTE *data,LBA_t sector,UINT count)
{
    if(drive || !ready)return RES_NOTRDY;
    if(direct(data))return diskWrite(sector,(void*)data,count)?RES_ERROR:RES_OK;
    while(count--){
        memcpy(bounce,data,512);
        if(diskWrite(sector++,bounce,1))return RES_ERROR;
        data+=512;
    }
    return RES_OK;
}
DRESULT disk_ioctl(BYTE drive,BYTE command,void *data)
{
    (void)data;
    if(drive || !ready)return RES_NOTRDY;
    if(command==CTRL_SYNC)return diskCloseRW()?RES_ERROR:RES_OK;
    return RES_PARERR;
}
DWORD get_fattime(void){return (DWORD)(2026-1980)<<25 | 1u<<21 | 1u<<16;}
