/* Read once before shelf setup. Uses existing staging RAM and reserved PSRAM. */
#ifndef SLOT_THEME_IO_H
#define SLOT_THEME_IO_H
#define SLOT_CUSTOM_BASE CART_CUSTOM_THEME_BASE
_Static_assert(SLOT_CUSTOM_BASE>=SLOT_CACHE_BASE+SLOT_CACHE_STRIDE*SLOT_CACHE_SLOTS ||
               SLOT_CUSTOM_BASE+SLOT_CUSTOM_BYTES<=SLOT_CACHE_BASE,"Theme overlaps artwork");
_Static_assert(SLOT_CUSTOM_BASE+SLOT_CUSTOM_BYTES<=LAUNCHER_FILE_LIST_PSRAM_ADDRESS,"Theme overlaps file table");
static void Slot_ReadCustomTheme(void)
{
    unsigned char header[SLOT_CUSTOM_HEADER];UINT got;unsigned offset=0;uint32_t crc=0xffffffffu;
    slot_custom_ready=0;slot_custom_pixels=0;SetPSRampage(0);
    if(f_open(&gfile,"/SYSTEM/SLOT/THEME.BIN",FA_READ)!=FR_OK)goto fallback;
    if(f_size(&gfile)!=SLOT_CUSTOM_HEADER+SLOT_CUSTOM_BYTES ||
       f_read(&gfile,header,sizeof(header),&got)!=FR_OK || got!=sizeof(header) || !Slot_CustomHeaderValid(header))goto close;
    crc=Slot_CustomCRC(crc,header,32);
    while(offset<SLOT_CUSTOM_BYTES){
        unsigned n=SLOT_CUSTOM_BYTES-offset;if(n>4096)n=4096;
        if(f_read(&gfile,SLOT_STAGE,n,&got)!=FR_OK || got!=n)goto close;
        crc=Slot_CustomCRC(crc,(const unsigned char*)SLOT_STAGE,n);
        dmaCopy(SLOT_STAGE,(void*)(SLOT_CUSTOM_BASE+offset),n);offset+=n;
    }
    if((crc^0xffffffffu)==Slot_Custom32(header+32))Slot_CustomInstall(header,(const uint16_t*)SLOT_CUSTOM_BASE);
close:
    f_close(&gfile);
fallback:
    if(slot_theme==3 && !slot_custom_ready)slot_theme=0;
}
#endif
