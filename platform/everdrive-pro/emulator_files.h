#ifndef SLOT_ED_EMULATOR_FILES_H
#define SLOT_ED_EMULATOR_FILES_H
static unsigned SlotEd_EmulatorReady(unsigned platform)
{
    DIR directory;FILINFO info;FIL image;UINT got;unsigned count=0,app=0;
    char folder[64],selected[300];unsigned char header[192];FRESULT result;
    if(!platform)return 1;
    snprintf(folder,sizeof(folder),"/edgba/edapp/%s",platform==1?"gb":"gbc");
    if(f_opendir(&directory,folder)!=FR_OK)return 0;
    while((result=f_readdir(&directory,&info))==FR_OK && info.fname[0]){
        const char *extension=strrchr(info.fname,'.');
        if((info.fattrib&AM_DIR) || !extension || strcasecmp(extension,".gba"))continue;
        count++;
        if(count==1 || !strcasecmp(info.fname,"app.gba"))snprintf(selected,sizeof(selected),"%s/%s",folder,info.fname);
        if(!strcasecmp(info.fname,"app.gba"))app=1;
    }
    f_closedir(&directory);
    if(result!=FR_OK || !count || (count>1 && !app) || f_open(&image,selected,FA_READ)!=FR_OK)return 0;
    result=f_read(&image,header,sizeof(header),&got);f_close(&image);
    return result==FR_OK && got==sizeof(header) && header[0xb2]==0x96;
}
#endif
