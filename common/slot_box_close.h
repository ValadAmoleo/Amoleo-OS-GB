/* One face of the box, flat and large, so the small print can be read. Made by
   tools/make_box_art.py: SYSTEM/SLOT/BOXES/<system>/<game>.big
     bytes 0..511  "SBD1", faces mask (bits as in the .box), 3 zero, then six
                   entries of width (16 bits), height (16), offset (32)
     each face, on a 512 byte boundary: 256 colours (BGR555), then width x
     height texels row by row. Width is a multiple of 4; colour 0 surrounds.
   A face is bigger than memory, so only the rows near the screen are held, in
   a ring: scrolling reads just the rows that come into view. */
#define BIG_HEADER 512
#define BIG_MAX 480
#define BIG_RING BOX_FILE_LIMIT
typedef struct {
    int width,height,rows;      /* rows: how many the ring holds */
    int low,high;               /* image rows held: low..high-1 */
    unsigned pixels;            /* file offset of row 0 */
    FIL *file;
} BoxBig;

static unsigned Big_Faces(const unsigned char *header,unsigned got)
{
    if(got<8 || memcmp(header,"SBD1",4)) return 0;
    return header[4]&63;
}
/* entry: width (16 bits), height (16), offset (32), as in a file's table. */
static unsigned Big_Load(BoxBig *big,FIL *file,const unsigned char *entry)
{
    unsigned offset,size;UINT got=0;
    big->width=entry[0]|entry[1]<<8;
    big->height=entry[2]|entry[3]<<8;
    offset=entry[4]|entry[5]<<8|entry[6]<<16|(unsigned)entry[7]<<24;
    size=f_size(file);
    if(big->width<4 || big->width>BIG_MAX || (big->width&3) || big->height<2 ||
       big->height>BIG_MAX || (offset&511) || offset<BIG_HEADER || offset>size ||
       size-offset<512u+(unsigned)big->width*big->height) return 0;
    big->file=file; big->pixels=offset+512; big->low=big->high=0;
    big->rows=BIG_RING/big->width;
    if(big->rows>big->height) big->rows=big->height;
    return f_lseek(file,offset)==FR_OK && f_read(file,box_palette,512,&got)==FR_OK && got==512;
}
static unsigned Big_Open(BoxBig *big,FIL *file,int face)
{
    unsigned char head[56];UINT got=0;
    if(f_lseek(file,0)!=FR_OK || f_read(file,head,sizeof(head),&got)!=FR_OK || got!=sizeof(head)) return 0;
    if(!(Big_Faces(head,got)&(1<<face))) return 0;
    return Big_Load(big,file,head+8+face*8);
}
static unsigned Big_Read(BoxBig *big,int row,int count)
{
    while(count>0) {
        int slot=row%big->rows,run=big->rows-slot;
        unsigned bytes;UINT got=0;
        if(run>count) run=count;
        bytes=(unsigned)run*big->width;
        if(f_lseek(big->file,big->pixels+(unsigned)row*big->width)!=FR_OK ||
           f_read(big->file,pReadCache+slot*big->width,bytes,&got)!=FR_OK || got!=bytes) return 0;
        row+=run; count-=run;
    }
    return 1;
}
/* Makes rows top..top+count-1 present, reading as little as it can. */
static unsigned Big_Hold(BoxBig *big,int top,int count)
{
    int end=top+count;
    if(top>big->high || end<big->low) big->low=big->high=top;
    if(end>big->high) {
        if(!Big_Read(big,big->high,end-big->high)) return 0;
        big->high=end;
        if(big->high-big->low>big->rows) big->low=big->high-big->rows;
    }
    if(top<big->low) {
        if(!Big_Read(big,top,big->low-top)) return 0;
        big->low=top;
        if(big->high-big->low>big->rows) big->high=big->low+big->rows;
    }
    return 1;
}
static unsigned Big_Draw(BoxBig *big,uint16_t *page,int ox,int oy)
{
    uint32_t line[60];
    unsigned char *pixels=(unsigned char*)line;
    int wide=big->width<240?big->width:240,tall=big->height<160?big->height:160;
    int left=(240-wide)/2,top=(160-tall)/2,y,i;
    if(!Big_Hold(big,oy,tall)) return 0;
    for(y=0;y<160;y++,page+=120) {
        for(i=0;i<60;i++) line[i]=0;
        if(y>=top && y<top+tall)
            memcpy(pixels+left,pReadCache+((oy+y-top)%big->rows)*big->width+ox,wide);
        for(i=0;i<60;i++) ((uint32_t*)page)[i]=line[i];
    }
    return 1;
}
/* A side nobody has scanned: a grey square saying so. */
static void Big_Missing(uint16_t *page)
{
    static const char text[]="No image available";
    unsigned char line[240];
    int y,x,i,col;
    box_palette[0]=3|3<<5|4<<10; box_palette[1]=17|17<<5|17<<10; box_palette[2]=4|4<<5|5<<10;
    for(y=0;y<160;y++) {
        for(x=0;x<240;x++) line[x]=x>=56 && x<184 && y>=16 && y<144;
        if(y>=74 && y<86)
            for(i=0,x=(240-(int)(sizeof(text)-1)*6)/2;text[i];i++,x+=6)
                for(col=0;col<8;col++)
                    if(slot_font[(unsigned char)text[i]][y-74]&(128>>col)) line[x+col]=2;
        for(x=0;x<240;x+=2) *page++=line[x]|line[x+1]<<8;
    }
}
/* Where each side leads: Left, Right, Up, Down, folding round the box from the
   side as read. Faces: front, right, back, left, top, bottom. */
static const unsigned char box_next[6][4]={
    {3,1,4,5},{0,2,4,5},{1,3,4,5},{2,0,4,5},{3,1,2,0},{3,1,0,2}};
/* D-pad scrolls; Select with the D-pad turns to the next side; B or L goes back
   to the box. closeups is the sides that have a picture; *side is the one to
   open, and comes back as the one last shown. Returns 0 if a picture could not
   be read. */
static unsigned Box_CloseUp(FIL *file,int *side,unsigned closeups)
{
    int face=*side;
    BoxBig big;
    int ox=0,oy=0,most_x=0,most_y=0,load=1,has=0,drawn=0,armed=0;
    unsigned page=box_shown_page;
    Box_Blank();
    while(1) {
        if(load) {
            has=(closeups>>face)&1;
            most_x=most_y=0;
            if(has) {
                if(!Big_Open(&big,file,face)) return 0;
                most_x=big.width>240?big.width-240:0;
                most_y=big.height>160?big.height-160:0;
            }
            ox=(most_x/2)&~3; oy=(most_y/2)&~1;
            load=drawn=0;
        }
        if(!drawn) {
            page^=1;
            if(!has) Big_Missing(BOX_PAGE(page));
            else if(!Big_Draw(&big,BOX_PAGE(page),ox,oy)) return 0;
            VBlankIntrWait();
            Box_Show(page);box_shown_page=page;
            drawn=1;
        } else VBlankIntrWait();
        UIAudio_Update(); scanKeys();
        {
            unsigned down=keysDown(),held=keysHeld();
            int x=ox,y=oy;
            if(!armed){armed=!held;continue;}
            if(down&(KEY_B|KEY_L)){UIAudio_PlayBack();break;}
            if(held&KEY_SELECT) {
                int way=down&KEY_LEFT?0:down&KEY_RIGHT?1:down&KEY_UP?2:down&KEY_DOWN?3:-1;
                if(way>=0){face=box_next[face][way];*side=face;load=1;UIAudio_PlaySfx(UI_SFX_MOVE);}
                continue;
            }
            if(held&KEY_LEFT) x-=4;
            if(held&KEY_RIGHT) x+=4;
            if(held&KEY_UP) y-=4;
            if(held&KEY_DOWN) y+=4;
            if(x<0) x=0;
            if(x>most_x) x=most_x&~3;
            if(y<0) y=0;
            if(y>most_y) y=most_y;
            if(x!=ox || y!=oy){ox=x;oy=y;drawn=0;}
        }
    }
    Box_Blank();
    return 1;
}
