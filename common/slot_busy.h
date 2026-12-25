/* A spinner while a shelf is read. It is drawn straight to the screen, because
   the frame buffer's memory is also the card's read buffer. */
static unsigned slot_busy,slot_busy_step,slot_busy_time;
static void Slot_Spinner(void)
{
    static const signed char at[8][2]={{0,-9},{6,-6},{9,0},{6,6},{0,9},{-6,6},{-9,0},{-6,-6}};
    unsigned i,x,y;
    for(i=0;i<8;i++){
        unsigned age=(slot_busy_step+8-i)%8;
        uint16_t colour=age==0?SLOT_RGB(255,255,255):age==1?SLOT_RGB(190,190,196):
                        age==2?SLOT_RGB(130,130,138):SLOT_RGB(76,76,84);
        for(y=0;y<3;y++)for(x=0;x<3;x++)((volatile uint16_t*)VideoBuffer)[(79+at[i][1]+y)*240+119+at[i][0]+x]=colour;
    }
}
/* Call between card reads; does nothing unless a shelf change is showing. */
static void Slot_BusyTick(void)
{
    if(!slot_busy || slot_vblanks-slot_busy_time<5)return;
    slot_busy_time=slot_vblanks;slot_busy_step=(slot_busy_step+1)%8;Slot_Spinner();
}
