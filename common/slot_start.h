/* The shelf to open at power on: any system, folder or Favourites. A return
   from a game still goes back to that game's shelf. */
static unsigned Slot_FolderHash(const char *name)
{
    unsigned hash=2166136261u;
    for(;*name;name++){
        unsigned c=(unsigned char)*name;
        if(c>='A' && c<='Z')c+=32;
        hash=(hash^c)*16777619u;
    }
    return hash&0x3fffffffu;
}
static const char *Slot_HereFolder(void)
{return slot_platform==SLOT_FAVOURITES || !slot_shelf_total?"":slot_shelf_names[slot_shelf[slot_platform]];}
static unsigned Slot_StartIsHere(void)
{return slot_start==slot_platform+1 && slot_start_folder==Slot_FolderHash(Slot_HereFolder());}
static const char *Slot_StartName(void)
{
    if(!slot_start)return "Last used";
    if(Slot_StartIsHere())return "This shelf";
    return slot_start==SLOT_FAVOURITES+1?"Favourites":slot_platform_names[slot_start-1];
}
/* Pin the shelf behind the menu, or unpin it. */
static void Slot_ToggleStart(void)
{
    if(Slot_StartIsHere()){slot_start=0;slot_start_folder=0;}
    else {slot_start=slot_platform+1;slot_start_folder=Slot_FolderHash(Slot_HereFolder());}
}
static void Slot_ApplyStart(void)
{
    unsigned i;
    if(!slot_start)return;
    slot_platform=slot_start-1;
    if(slot_platform==SLOT_FAVOURITES)return;
    SetPSRampage(0);
    if(Slot_ListShelves()!=FR_OK)return;
    for(i=0;i<slot_shelf_total;i++)if(Slot_FolderHash(slot_shelf_names[i])==slot_start_folder){
        if(slot_shelf[slot_platform]!=i){slot_shelf[slot_platform]=i;slot_index[slot_platform]=0;}
        return;
    }
}
