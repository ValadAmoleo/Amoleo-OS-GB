#ifndef SLOT_ED_FILESYSTEM_H
#define SLOT_ED_FILESYSTEM_H
#include <stddef.h>
#include <string.h>
#include <stdio.h>
#include "vendor/everdrive.h"
#include "file_move.h"

typedef unsigned UINT;
typedef unsigned FRESULT;
enum { FR_OK=0, FR_DISK_ERR=1, FR_NO_FILE=4, FR_NO_PATH=5, FR_EXIST=8, FR_INVALID_NAME=6 };
#define AM_DIR AT_DIR
#define AM_HID AT_HID
#define AM_SYS AT_SYS
typedef struct {
    char path[300];
    unsigned size,position,error,mode;
    unsigned line_start,line_size;
    char line_buffer[256];
} FIL;
typedef struct { unsigned count,index; char name[256]; } DIR;
typedef struct { char fname[256]; unsigned fsize,fattrib; } FILINFO;
static FIL *slot_ed_open_file;
static char slot_ed_directory[256]="/";
/* The MCU holds one directory listing; this is whose it is. */
static const DIR *slot_ed_loaded_dir;

static unsigned SlotEd_Path(const char *name,char *path,unsigned capacity)
{
    int length=name[0]=='/'?snprintf(path,capacity,"%s",name+1):
               !strcmp(slot_ed_directory,"/")?snprintf(path,capacity,"%s",name):
               snprintf(path,capacity,"%s/%s",slot_ed_directory+1,name);
    return length>=0 && (unsigned)length<capacity;
}

static FRESULT SlotEd_Activate(FIL *file)
{
    unsigned result;
    if(!file->path[0])return FR_INVALID_NAME;
    if(slot_ed_open_file==file)return FR_OK;
    if(slot_ed_open_file){
        result=ed_fs_file_close();slot_ed_open_file=0;
        if(result)return result;
    }
    result=ed_fs_file_open((u8*)file->path,file->mode);
    if(!result){
        slot_ed_open_file=file;
        if(file->position)result=ed_fs_file_set_ptr(file->position);
    }
    if(result)file->error=result;
    return result;
}
static FRESULT f_close(FIL *file)
{
    unsigned result=0;
    if(slot_ed_open_file==file){result=ed_fs_file_close();slot_ed_open_file=0;}
    file->path[0]=0;
    return result;
}
static FRESULT f_open(FIL *file,const char *path,unsigned mode)
{
    unsigned result;
    if(slot_ed_open_file){
        result=ed_fs_file_close();slot_ed_open_file=0;
        if(result)return result;
    }
    memset(file,0,sizeof(*file));
    if(!SlotEd_Path(path,file->path,sizeof(file->path)))return FR_INVALID_NAME;
    result=ed_fs_file_open((u8*)file->path,mode);
    if(result){file->path[0]=0;return result;}
    file->size=ed_fs_file_available();
    /* A logical stream reopened after another operation must keep its data. */
    file->mode=mode&(FA_READ|FA_WRITE);
    slot_ed_open_file=file;
    return FR_OK;
}
static unsigned f_size(FIL *file){return file->size;}
static unsigned f_error(FIL *file){return file->error;}
static FRESULT f_read(FIL *file,void *data,unsigned length,UINT *got)
{
    unsigned result=SlotEd_Activate(file);
    *got=0;
    if(result)return result;
    if(file->position>=file->size)length=0;
    else if(length>file->size-file->position)length=file->size-file->position;
    result=ed_fs_file_read(data,length);
    if(result){file->error=result;return result;}
    *got=length;file->position+=length;
    return FR_OK;
}
static FRESULT f_lseek(FIL *file,unsigned position)
{
    file->position=position>file->size?file->size:position;
    /* A stream that has to be reopened is positioned as it is activated. */
    if(slot_ed_open_file!=file)return SlotEd_Activate(file);
    unsigned result=ed_fs_file_set_ptr(file->position);
    if(result)file->error=result;
    return result;
}
static FRESULT f_write(FIL *file,const void *data,unsigned length,UINT *written)
{
    unsigned result=SlotEd_Activate(file);
    *written=0;
    if(result)return result;
    result=ed_fs_file_write((void*)data,length);
    if(result){file->error=result;return result;}
    *written=length;file->position+=length;
    if(file->position>file->size)file->size=file->position;
    return FR_OK;
}
static char *f_gets(char *text,int size,FIL *file)
{
    int count=0;
    while(count<size-1 && file->position<file->size){
        if(file->position<file->line_start || file->position>=file->line_start+file->line_size){
            unsigned got;
            file->line_start=file->position;
            if(f_read(file,file->line_buffer,sizeof(file->line_buffer),&got)!=FR_OK)return 0;
            file->line_size=got;file->position=file->line_start;
            /* The MCU is ahead of the logical cursor until a cached line ends.
               Seek when switching from line-buffered reads to another stream. */
            slot_ed_open_file=0;
            unsigned result=ed_fs_file_close();
            if(result){file->error=result;return 0;}
        }
        char c=file->line_buffer[file->position++-file->line_start];
        text[count++]=c;
        if(c=='\n')break;
    }
    text[count]=0;
    return count?text:0;
}
static FRESULT f_stat(const char *path,FILINFO *out)
{
    char name[300],filename[512];
    FileInfo info={.file_name=(u8*)filename};
    if(!SlotEd_Path(path,name,sizeof(name)))return FR_INVALID_NAME;
    unsigned result=ed_fs_file_info((u8*)name,&info);
    if(!result && out){
        snprintf(out->fname,sizeof(out->fname),"%s",filename);
        out->fsize=info.size;out->fattrib=info.is_dir?AM_DIR:0;
    }
    return result;
}
static FRESULT f_mkdir(const char *path)
{
    char name[300];
    return SlotEd_Path(path,name,sizeof(name))?ed_fs_dir_make((u8*)name):FR_INVALID_NAME;
}
static FRESULT f_unlink(const char *path)
{
    char name[300];
    return SlotEd_Path(path,name,sizeof(name))?ed_fs_file_del((u8*)name):FR_INVALID_NAME;
}
static FRESULT f_rename(const char *from,const char *to)
{
    char src[300],dst[300];
    if(!SlotEd_Path(from,src,sizeof(src)) || !SlotEd_Path(to,dst,sizeof(dst)))return FR_INVALID_NAME;
    if(slot_ed_open_file){
        unsigned result=ed_fs_file_close();slot_ed_open_file=0;
        if(result)return result;
    }
    return SlotEd_MoveFile((u8*)src,(u8*)dst);
}
static FRESULT f_chdir(const char *path)
{
    if(path[0]!='/' || strlen(path)>=sizeof(slot_ed_directory))return FR_INVALID_NAME;
    strcpy(slot_ed_directory,path);
    return FR_OK;
}
static FRESULT SlotEd_LoadDir(DIR *dir)
{
    unsigned result=ed_fs_dir_load((u8*)(dir->name[0]?dir->name:"/"),0);
    slot_ed_loaded_dir=result?0:dir;
    return result;
}
static FRESULT f_opendir(DIR *dir,const char *path)
{
    char name[300];
    if(!SlotEd_Path(path,name,sizeof(name)))return FR_INVALID_NAME;
    if(strlen(name)>=sizeof(dir->name))return FR_INVALID_NAME;
    strcpy(dir->name,name);
    unsigned result=SlotEd_LoadDir(dir);
    if(result)return result;
    u16 count;
    ed_fs_dir_get_size(&count);
    dir->count=count;dir->index=0;
    return FR_OK;
}
static FRESULT f_readdir(DIR *dir,FILINFO *out)
{
    if(dir->index>=dir->count){out->fname[0]=0;return FR_OK;}
    if(slot_ed_loaded_dir!=dir){
        unsigned reload=SlotEd_LoadDir(dir);
        if(reload)return reload;
    }
    FileInfo info={.file_name=(u8*)out->fname};
    ed_fs_dir_get_recs(dir->index++,1,sizeof(out->fname)-1);
    unsigned result=ed_fs_rx_next_rec(&info);
    if(!result){out->fsize=info.size;out->fattrib=info.is_dir?AM_DIR:0;}
    return result;
}
static FRESULT f_closedir(DIR *dir){if(slot_ed_loaded_dir==dir)slot_ed_loaded_dir=0;return FR_OK;}
#endif
