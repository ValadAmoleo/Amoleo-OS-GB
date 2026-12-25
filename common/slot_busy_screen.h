/* The shelf being opened: its name, as much as is known so far, and the spinner.
   listed is set once this system's folder names have been read. */
static void Slot_Busy(unsigned listed)
{
    char title[72];unsigned x,y;
    const char *folder=listed && slot_platform!=SLOT_FAVOURITES && slot_shelf_total?
                       slot_shelf_names[slot_shelf[slot_platform]]:"";
    if(slot_platform==SLOT_FAVOURITES)strcpy(title,"Favourites");
    else if(folder[0])snprintf(title,sizeof(title),"%s - %s",slot_platform_names[slot_platform],folder);
    else snprintf(title,sizeof(title),"%s",slot_platform_names[slot_platform]);
    if(strlen(title)>38)strcpy(title+35,"...");
    slot_busy=1;
    Slot_BlankShelf();Slot_Centred(title,3,Slot_Ink());
    slot_redraw_top=0;slot_redraw_bottom=160;Slot_Present();
    for(y=65;y<96;y++)for(x=105;x<136;x++)((volatile uint16_t*)VideoBuffer)[y*240+x]=SLOT_RGB(36,36,41);
    Slot_Spinner();
}
