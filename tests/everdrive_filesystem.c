/* Exercise the real facade with the SDK's single physical file mocked. */
#include <assert.h>
#include <string.h>
#include <stdint.h>
typedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;typedef int32_t s32;typedef volatile u16 vu16;
#include "../platform/everdrive-pro/filesystem.h"
#include "../common/slot_format.h"
typedef struct {char name[300],data[32768];unsigned size,exists;} MockFile;
static MockFile files[8];static int active=-1;static unsigned cursor,copy_fault,copy_partial,close_fault;
static int find(const char *name){int i;for(i=0;i<8;i++)if(files[i].exists&&!strcmp(files[i].name,name))return i;return -1;}
u8 ed_fs_file_open(u8 *name,u8 mode){
    int i=find((char*)name);assert(active==-1);
    if(i>=0 && (mode&FA_CREATE_NEW))return FR_EXIST;
    if(i<0){if(!(mode&(FA_CREATE_NEW|FA_CREATE_ALWAYS|FA_OPEN_ALWAYS)))return FR_NO_FILE;
        for(i=0;i<8 && files[i].exists;i++);assert(i<8);
        memset(&files[i],0,sizeof(files[i]));strcpy(files[i].name,(char*)name);files[i].exists=1;}
    if(mode&FA_CREATE_ALWAYS)files[i].size=0;
    active=i;cursor=0;return 0;
}
u8 ed_fs_file_close(void){assert(active>=0);active=-1;return close_fault?FR_DISK_ERR:0;}
u32 ed_fs_file_available(void){assert(active>=0);return files[active].size-cursor;}
u8 ed_fs_file_set_ptr(u32 position){assert(active>=0);cursor=position;return 0;}
u8 ed_fs_file_read(void *data,u32 length){assert(active>=0 && cursor+length<=files[active].size);memcpy(data,files[active].data+cursor,length);cursor+=length;return 0;}
u8 ed_fs_file_write(void *data,u32 length){assert(active>=0 && cursor+length<sizeof(files[active].data));memcpy(files[active].data+cursor,data,length);cursor+=length;if(cursor>files[active].size)files[active].size=cursor;return 0;}
u8 ed_fs_file_info(u8 *name,FileInfo *info){int i=find((char*)name);if(i<0 && strcmp((char*)name,"Games"))return FR_NO_FILE;info->size=i<0?0:files[i].size;info->is_dir=i<0?AT_DIR:0;strcpy((char*)info->file_name,(char*)name);return 0;}
u8 ed_fs_file_test(u8 *name){return find((char*)name)<0?FR_NO_FILE:FR_OK;}
u8 ed_fs_file_del(u8 *name){int i=find((char*)name);if(i<0)return FR_NO_FILE;files[i].exists=0;return 0;}
u8 ed_fs_file_copy(u8 *from,u8 *to,u8 mode){int src=find((char*)from),i;assert(active==-1);if(!(mode&FA_WRITE))return 7;if(copy_fault)return FR_DISK_ERR;if(src<0)return FR_NO_FILE;if(find((char*)to)>=0)return FR_EXIST;for(i=0;i<8&&files[i].exists;i++);assert(i<8);files[i]=files[src];strcpy(files[i].name,(char*)to);if(copy_partial){files[i].size=1;return FR_DISK_ERR;}return 0;}
u8 ed_fs_dir_make(u8 *path){(void)path;return 0;}
static const char *const parent_list[]={"Backups","Demos",0},*const child_list[]={"Game.gba",0};
static const char *const *listing;static unsigned record;static unsigned dir_loads;
u8 ed_fs_dir_load(u8 *path,u8 options){(void)options;dir_loads++;listing=strchr((char*)path,'/')?child_list:parent_list;return 0;}
void ed_fs_dir_get_size(u16 *size){u16 n=0;while(listing[n])n++;*size=n;}
void ed_fs_dir_get_recs(u16 start,u16 count,u16 limit){(void)count;(void)limit;record=start;}
u8 ed_fs_rx_next_rec(FileInfo *info){strcpy((char*)info->file_name,listing[record]);info->size=0;info->is_dir=AT_DIR;return 0;}

__declspec(dllexport) int run_tests(void){
    FIL a,b,c;FILINFO info;UINT got;char data[64];
    assert(f_open(&a,"/A",FA_CREATE_ALWAYS|FA_WRITE)==0);
    assert(f_write(&a,"one\ntwo\nthree\n",14,&got)==0 && got==14);assert(f_close(&a)==0);
    assert(f_open(&a,"/A",FA_READ)==0);assert(f_gets(data,sizeof(data),&a)&&!strcmp(data,"one\n"));
    assert(f_open(&b,"/B",FA_CREATE_ALWAYS|FA_WRITE)==0);assert(f_write(&b,"hello",5,&got)==0);
    assert(f_read(&a,data,4,&got)==0 && got==4 && !memcmp(data,"two\n",4));
    assert(f_write(&b," world",6,&got)==0);assert(f_close(&b)==0);
    assert(f_gets(data,sizeof(data),&a)&&!strcmp(data,"three\n"));assert(!f_gets(data,sizeof(data),&a));assert(f_close(&a)==0);
    assert(f_open(&b,"/B",FA_READ)==0);assert(f_read(&b,data,sizeof(data),&got)==0&&got==11&&!memcmp(data,"hello world",11));
    assert(f_read(&b,data,sizeof(data),&got)==0&&got==0);assert(f_close(&b)==0);
    /* Seeking, on the active stream and on one that another file displaced. */
    assert(f_open(&a,"/A",FA_READ)==0);assert(f_lseek(&a,4)==0);
    assert(f_read(&a,data,4,&got)==0 && got==4 && !memcmp(data,"two\n",4));
    assert(f_open(&b,"/B",FA_READ)==0);
    assert(f_lseek(&a,8)==0);assert(f_read(&a,data,5,&got)==0 && got==5 && !memcmp(data,"three",5));
    assert(f_lseek(&a,0)==0);assert(f_read(&a,data,4,&got)==0 && got==4 && !memcmp(data,"one\n",4));
    assert(f_lseek(&a,100)==0);assert(f_read(&a,data,4,&got)==0 && got==0);assert(f_close(&a)==0);
    assert(f_stat("/Games",&info)==0 && info.fattrib==AM_DIR);
    assert(f_stat("/B",&info)==0 && info.fattrib==0 && info.fsize==11);
    assert(f_rename("/B","/BAK")==0 && find("B")==-1 && find("BAK")>=0);
    copy_fault=1;assert(f_rename("/BAK","/B")==FR_DISK_ERR && find("BAK")>=0);copy_fault=0;
    copy_partial=1;assert(f_rename("/BAK","/B")==FR_DISK_ERR && find("BAK")>=0 && find("B")==-1);
    assert(f_rename("/BAK","/B")==FR_DISK_ERR && find("BAK")>=0 && find("B")==-1);copy_partial=0;
    assert(f_rename("/BAK","/A")==FR_EXIST && files[find("A")].size==14);
    assert(f_open(&a,"/A",FA_READ)==0);close_fault=1;
    assert(f_open(&c,"/BAK",FA_READ)==FR_DISK_ERR && !slot_ed_open_file);close_fault=0;
    assert(f_chdir("/Games")==0);assert(f_open(&c,"Test",FA_CREATE_NEW|FA_WRITE)==0&&!strcmp(c.path,"Games/Test"));assert(f_close(&c)==0);
    assert(f_read(&c,data,1,&got)==FR_INVALID_NAME && got==0);
    assert(f_rename("/missing","/none")==FR_NO_FILE);
    {
        DIR parent,child;
        assert(f_opendir(&parent,"/Games")==0);assert(f_readdir(&parent,&info)==0 && !strcmp(info.fname,"Backups"));
        assert(f_opendir(&child,"/Games/Backups")==0);assert(f_readdir(&child,&info)==0 && !strcmp(info.fname,"Game.gba"));
        assert(f_closedir(&child)==0);dir_loads=0;
        assert(f_readdir(&parent,&info)==0 && !strcmp(info.fname,"Demos") && dir_loads==1);
        assert(f_readdir(&parent,&info)==0 && !info.fname[0]);assert(f_closedir(&parent)==0);
    }
    /* Settings commits must survive repeated replacement, with the previous
       file intact when a copy fails. The MCU requires explicit FA_WRITE. */
    memset(files,0,sizeof(files));
    assert(f_open(&a,"/SLOTADV/SETTINGS.TMP",FA_CREATE_ALWAYS|FA_WRITE)==0);
    assert(f_write(&a,"Theme=1\n",8,&got)==0);assert(f_close(&a)==0);
    assert(f_rename("/SLOTADV/SETTINGS.TXT","/SLOTADV/SETTINGS.BAK")==FR_NO_FILE);
    assert(f_rename("/SLOTADV/SETTINGS.TMP","/SLOTADV/SETTINGS.TXT")==0);
    assert(f_open(&a,"/SLOTADV/SETTINGS.TMP",FA_CREATE_ALWAYS|FA_WRITE)==0);
    assert(f_write(&a,"Theme=2\n",8,&got)==0);assert(f_close(&a)==0);
    assert(f_rename("/SLOTADV/SETTINGS.TXT","/SLOTADV/SETTINGS.BAK")==0);
    copy_fault=1;assert(f_rename("/SLOTADV/SETTINGS.TMP","/SLOTADV/SETTINGS.TXT")==FR_DISK_ERR);copy_fault=0;
    assert(find("SLOTADV/SETTINGS.BAK")>=0 && find("SLOTADV/SETTINGS.TMP")>=0);
    assert(f_rename("/SLOTADV/SETTINGS.TMP","/SLOTADV/SETTINGS.TXT")==0);
    assert(f_open(&a,"/SLOTADV/SETTINGS.TXT",FA_READ)==0);
    assert(f_gets(data,sizeof(data),&a) && !strcmp(data,"Theme=2\n"));assert(f_close(&a)==0);
    assert(f_open(&a,"/SLOTADV/SETTINGS.BAK",FA_READ)==0);
    assert(f_gets(data,sizeof(data),&a) && !strcmp(data,"Theme=1\n"));assert(f_close(&a)==0);
    return 0;
}

__declspec(dllexport) int test_bitmap(const char *fixture,const char *card_path,unsigned width,unsigned height){
    FIL image;UINT got;unsigned offset;unsigned char header[54],rows[120*24*2];
    FILE *source=fopen(fixture,"rb");assert(source && active==-1);
    memset(files,0,sizeof(files));strcpy(files[0].name,card_path);files[0].exists=1;
    files[0].size=fread(files[0].data,1,sizeof(files[0].data),source);fclose(source);
    char path[300];snprintf(path,sizeof(path),"/%s",card_path);
    assert(f_open(&image,path,FA_READ)==0);
    assert(f_read(&image,header,sizeof(header),&got)==0 && got==sizeof(header));
    assert(Slot_BMPValid(header,f_size(&image),width,height));
    /* The same 24-row chunks used by the real carousel art streamer. */
    for(offset=54;offset<files[0].size;offset+=got){
        assert(f_read(&image,rows,width*24*2,&got)==0 && got>0);
        assert(!memcmp(rows,files[0].data+offset,got));
    }
    assert(f_close(&image)==0);return 0;
}
