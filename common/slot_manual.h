/* A game's instruction booklet, a page at a time. Made by tools/make_manual.py:
   SYSTEM/SLOT/MANUALS/<system>/<game>.man
     bytes 0..7    "SBM2", pages (16 bits), 2 zero
     then, a page each, two pictures of it: the whole page, to fit the screen,
     and a larger one to read; each as width (16 bits), height (16), offset (32)
     each picture, on a 512 byte boundary, is stored as a box close-up face is:
     256 colours, then the texels row by row. So it scrolls the same way. */
#define MANUAL_PAGES 200
static unsigned Manual_Pages(FIL *file)
{
    unsigned char head[8];UINT got=0;unsigned pages;
    if(f_lseek(file,0)!=FR_OK || f_read(file,head,8,&got)!=FR_OK || got!=8 || memcmp(head,"SBM2",4)) return 0;
    pages=head[4]|head[5]<<8;
    return pages<=MANUAL_PAGES?pages:0;
}
static unsigned Manual_Open(BoxBig *big,FIL *file,unsigned page,unsigned zoom)
{
    unsigned char entry[8];UINT got=0;
    if(f_lseek(file,8+page*16+zoom*8)!=FR_OK || f_read(file,entry,8,&got)!=FR_OK || got!=8) return 0;
    return Big_Load(big,file,entry);
}
/* The box viewer's controls: R or A zooms in, L zooms out, B steps back and
   the D-pad moves. A page opens whole, where Left/Right turn the page and B
   closes. Zoomed in, the D-pad scrolls from the top left, A, L or B show the whole
   page again, and Select with Left/Right turns the page, still zoomed.
   Returns 0 if it could not be read. */
static unsigned Manual_Read(FIL *file)
{
    BoxBig big;
    unsigned pages=Manual_Pages(file),at=0,zoom=0,load=1,show=box_shown_page;
    int ox=0,oy=0,most_x=0,most_y=0,drawn=0,armed=0;
    Box_Blank();
    if(!pages) return 0;
    while(1) {
        if(load) {
            if(!Manual_Open(&big,file,at,zoom)) return 0;
            most_x=big.width>240?big.width-240:0;
            most_y=big.height>160?big.height-160:0;
            ox=oy=0;load=drawn=0;
        }
        if(!drawn) {
            show^=1;
            if(!Big_Draw(&big,BOX_PAGE(show),ox,oy)) return 0;
            VBlankIntrWait();
            Box_Show(show);box_shown_page=show;
            drawn=1;
        } else VBlankIntrWait();
        UIAudio_Update(); scanKeys();
        {
            unsigned down=keysDown(),held=keysHeld();
            int x=ox,y=oy;
            if(!armed){armed=!held;continue;}
            unsigned turn=!zoom || (held&KEY_SELECT)?down&(KEY_LEFT|KEY_RIGHT):0;
            if(down&KEY_B){
                UIAudio_PlayBack();
                if(!zoom) break;
                zoom=0;load=1;continue;
            }
            if((down&(KEY_L|KEY_A)) && zoom){zoom=0;load=1;UIAudio_PlayBack();continue;}
            if((down&(KEY_R|KEY_A)) && !zoom){zoom=load=1;UIAudio_PlaySfx(UI_SFX_MOVE);continue;}
            if((turn&KEY_RIGHT) && at+1<pages){at++;load=1;UIAudio_PlaySfx(UI_SFX_MOVE);continue;}
            if((turn&KEY_LEFT) && at){at--;load=1;UIAudio_PlaySfx(UI_SFX_MOVE);continue;}
            if(!(held&KEY_SELECT)) {
                if(held&KEY_LEFT) x-=4;
                if(held&KEY_RIGHT) x+=4;
                if(held&KEY_UP) y-=4;
                if(held&KEY_DOWN) y+=4;
            }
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
