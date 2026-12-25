#ifndef SLOT_BOOT_SPINNER_H
#define SLOT_BOOT_SPINNER_H
/* A ring of dots under the logo while the card is read at power on, so the
   start screen never looks frozen. It is a sprite turned by the VBlank
   handler, so card reads do not stop it. */
#ifdef __arm__
#define SLOT_SPIN_OAM ((vu16*)0x07000000)
#define SLOT_SPIN_TILES ((vu16*)0x06017F80) /* the last four sprite tiles, 1020 */
#define SLOT_SPIN_PALETTE ((vu16*)0x050003E0)
static volatile unsigned slot_spinning;
static unsigned slot_spin_frame;
static void Slot_SpinnerTick(void)
{
    unsigned i;
    if(!slot_spinning)return;
    slot_spin_frame++;
    for(i=0;i<8;i++){
        unsigned behind=((slot_spin_frame>>3)+8-i)&7,grey=31-behind*3;
        SLOT_SPIN_PALETTE[i+1]=(u16)(grey|grey<<5|grey<<10);
    }
    REG_DISPCNT|=0x1040; /* sprites on, even after a change of video mode */
}
static void Slot_SpinnerStart(void)
{
    static const unsigned char at[8][2]={{7,1},{11,3},{13,7},{11,11},{7,13},{3,11},{1,7},{3,3}};
    u16 tiles[64];unsigned i,x,y;
    memset(tiles,0,sizeof(tiles));
    for(i=0;i<8;i++)for(y=0;y<2;y++)for(x=0;x<2;x++){
        unsigned px=at[i][0]+x,py=at[i][1]+y;
        tiles[((py>>3)*2+(px>>3))*16+(py&7)*2+((px&7)>>2)]|=(u16)((i+1)<<((px&3)*4));
    }
    for(i=0;i<64;i++)SLOT_SPIN_TILES[i]=tiles[i];
    for(i=0;i<128;i++)SLOT_SPIN_OAM[i*4]=0x0200; /* hidden */
    SLOT_SPIN_OAM[0]=112;
    SLOT_SPIN_OAM[1]=112|0x4000; /* 16 by 16 */
    SLOT_SPIN_OAM[2]=1020|0xF000;
    slot_spinning=1;
}
/* 1 if it was turning: the start screen is still up. */
static unsigned Slot_SpinnerStop(void)
{
    if(!slot_spinning)return 0;
    slot_spinning=0;
    REG_DISPCNT&=~0x1000;
    SLOT_SPIN_OAM[0]=0x0200;
    return 1;
}
#else
static void Slot_SpinnerTick(void){}
static void Slot_SpinnerStart(void){}
static unsigned Slot_SpinnerStop(void){return 0;}
#endif
#endif
