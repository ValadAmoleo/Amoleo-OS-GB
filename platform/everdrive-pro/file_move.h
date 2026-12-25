/* The MCU implements a move as copy/delete, rather than an atomic rename. */
#ifndef SLOT_ED_FILE_MOVE_H
#define SLOT_ED_FILE_MOVE_H
static unsigned SlotEd_MoveFile(u8 *from,u8 *to)
{
    unsigned result=ed_fs_file_test(to);
    /* FatFs status: existing=0, missing file/path=4/5, already exists=8.
       Never clean up a destination that existed before this operation. */
    if(!result)return 8;
    if(result!=4 && result!=5)return result;
    result=ed_fs_file_copy(from,to,FA_WRITE|FA_CREATE_NEW);
    if(result){
        /* A failed MCU copy can leave a partial destination. Keep the source
           and remove only the destination created by this attempt. */
        ed_fs_file_del(to);return result;
    }
    return ed_fs_file_del(from);
}
#endif
