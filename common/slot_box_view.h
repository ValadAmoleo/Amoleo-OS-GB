
/* The full-screen viewer. Mode 4 gives two pages, so a frame is never seen
   half drawn; the palette changes in the same blank as the page. */
/* Working memory sits at the top of the frame buffer's block, which the box
   file (at its start) never reaches and the menu redraws afterwards. */
#define BOX_FILE_LIMIT 0x1A000
#define box_columns ((BoxColumn*)(pReadCache+BOX_FILE_LIMIT))
#define box_shapes ((BoxShape*)(pReadCache+BOX_FILE_LIMIT+0x2800))
#define box_palette ((uint16_t*)(pReadCache+BOX_FILE_LIMIT+240*sizeof(BoxColumn)))
#define BOX_NAME_LINE (pReadCache+BOX_FILE_LIMIT+240*sizeof(BoxColumn)+512)
static unsigned box_shown_page;
#ifdef __arm__
#define BOX_PAGE(n) ((uint16_t*)(0x06000000+(n)*0xA000))
static void Box_Show(unsigned page)
{
    dmaCopy(box_palette,(void*)0x05000000,512);
    REG_DISPCNT=MODE_4|BG2_ENABLE|(page?0x10:0);
}
static void Box_Blank(void){unsigned i;for(i=0;i<256;i++)((vu16*)0x05000000)[i]=0;}
#else
static uint16_t box_pages[2][120*160];
static unsigned box_shown,box_frames;
#define BOX_PAGE(n) (box_pages[n])
static void Box_Show(unsigned page){box_shown=page;box_frames++;}
static void Box_Blank(void){}
#endif
/* The name under the box, in the thin font, into both pages. */
static void Box_Name(const char *text)
{
    unsigned char *line=BOX_NAME_LINE;
    unsigned page,length=strlen(text),i;
    int x,row,col;
    memset(line,BOX_BACKGROUND,240*16);
    if(length>39) length=39;
    x=(240-(int)length*6)/2;
    for(i=0;i<length;i++,x+=6) {
        unsigned char c=(unsigned char)text[i];
        if(c<32 || c>126) c='?';
        for(row=0;row<12;row++) for(col=0;col<8;col++)
            if((slot_font[c][row]&(128>>col)) && x+col<240) line[(row+1)*240+x+col]=BOX_INK;
    }
    for(page=0;page<2;page++) {
        uint16_t *out=BOX_PAGE(page)+BOX_ROWS*120;
        for(i=0;i<240*16;i+=2) *out++=line[i]|line[i+1]<<8;
    }
}
#define BOX_OPENING 24      /* a little turned, so it reads as a box */
/* Where the box was left, so coming back from a close-up changes nothing. */
typedef struct { int started,angle,pitch,zoom,pan_x,pan_y; } BoxViewState;
/* The face turned most toward the viewer. */
static int Box_Facing(int angle,int pitch)
{
    int s=Box_Sin(angle),c=Box_Cos(angle),sp=Box_Sin(pitch),cp=Box_Cos(pitch),f,best=0;
    int toward[6];
    toward[0]=(int)((long long)c*cp>>14); toward[2]=-toward[0];
    toward[3]=(int)((long long)s*cp>>14); toward[1]=-toward[3];
    toward[5]=sp; toward[4]=-sp;
    for(f=1;f<6;f++) if(toward[f]>toward[best]) best=f;
    return best;
}
/* Turns the box square on to a side, for coming back from its close-up. */
static void Box_TurnTo(BoxViewState *state,int face)
{
    static const short angles[6]={0,3*BOX_TURN/4,BOX_TURN/2,BOX_TURN/4,0,0};
    state->angle=angles[face];
    state->pitch=face==4?3*BOX_TURN/4:face==5?BOX_TURN/4:0;
    state->pan_x=state->pan_y=0;
}
static int Box_Ease(int speed,int target,int frames)
{
    if(speed<target){speed+=frames;if(speed>target)speed=target;}
    else {speed-=frames;if(speed<target)speed=target;}
    return speed;
}
/* The controls every viewer shares: R or A zooms in, L zooms out, B steps back
   (out of the zoom, then out of the viewer) and the D-pad moves. Unzoomed the
   D-pad turns and tilts the box; zoomed in it moves around the picture, and
   holding Select lets it turn the box again. L and R together go back to the
   opening view. Zooming on past the limit asks for the close-up of the nearest
   face, if closeups (the sides with pictures) has any: the face is returned. Otherwise returns -1 when B
   leaves. The caller redraws its screen and then calls Box_Leave, so the old
   display never shows the viewer's memory. */
static int Box_View(const SlotBox *box,const char *name,BoxViewState *state,unsigned closeups)
{
    int angle=0,speed=0,frames=1,pitch=0,tilt=0,drawn=-1,drawn_pitch=0,armed=0,visible[6]={0};
    int zoom=BOX_ZOOM_MIN,pan_x=0,pan_y=0,moved=0,rough=0,reset=0;
    unsigned clock;
    unsigned page=box_shown_page,down,held;
    int over=0,leave=-1;
    Box_Blank();
    Box_Name(name);
    angle=BOX_OPENING;
    if(state->started) {
        angle=state->angle;pitch=state->pitch;zoom=state->zoom;
        pan_x=state->pan_x;pan_y=state->pan_y;
    }
    clock=slot_vblanks;
    while(1) {
        int changed=angle!=drawn || pitch!=drawn_pitch || moved;
        /* moving: half resolution. Come to rest: one sharp frame. */
        if(changed || rough) {
            int half=changed && drawn>=0;
            page^=1;
            if(!pitch) { /* upright: the quicker way */
                Box_Project(box,angle,zoom,pan_x,pan_y,half,box_columns,visible);
                visible[4]=visible[5]=0;
                if(half) Box_DrawHalf(BOX_PAGE(page),box_columns);
                else Box_Draw(BOX_PAGE(page),box_columns);
            } else
                Box_Solid(BOX_PAGE(page),box_shapes,
                          Box_Shapes(box,angle,pitch,zoom,pan_x,pan_y,half,box_shapes,visible),half);
            Box_Palette(box,angle,pitch,visible,box_palette);
            VBlankIntrWait();
            Box_Show(page);box_shown_page=page;
            drawn=angle;drawn_pitch=pitch;moved=0;rough=half;
        } else VBlankIntrWait();
        UIAudio_Update(); scanKeys(); down=keysDown(); held=keysHeld();
        if(!armed){armed=!held;continue;}
        if(down&KEY_B) {
            UIAudio_PlayBack();
            if(zoom==BOX_ZOOM_MIN) break;
            zoom=BOX_ZOOM_MIN;pan_x=pan_y=0;moved=1;
            clock=slot_vblanks;
            continue;
        }
        if((held&(KEY_R|KEY_A)) && !(held&KEY_L) && zoom>=BOX_ZOOM_MAX) over+=(int)(slot_vblanks-clock);
        else over=0;
        if(over>=18) {
            int face=Box_Facing(angle,pitch);
            over=0;
            if(closeups){UIAudio_PlaySfx(UI_SFX_MOVE);leave=face;break;}
        }
        if((held&(KEY_L|KEY_R))==(KEY_L|KEY_R) && !reset) {
            reset=1;
            angle=BOX_OPENING;pitch=speed=tilt=pan_x=pan_y=0;zoom=BOX_ZOOM_MIN;
            moved=1;
        }
        if(reset) { /* until both are let go, or one would zoom again */
            reset=(held&(KEY_L|KEY_R))!=0;
            clock=slot_vblanks;
            continue;
        }
        {
            int old_zoom=zoom,old_x=pan_x,old_y=pan_y,moving,target,limit_x,limit_y;
            /* by the clock, so a slow frame does not turn the box more slowly */
            frames=(int)(slot_vblanks-clock);
            clock=slot_vblanks;
            if(frames<1) frames=1;
            if(frames>6) frames=6;
            if(held&(KEY_R|KEY_A)) zoom+=4*frames;
            if(held&KEY_L) zoom-=4*frames;
            if(zoom>BOX_ZOOM_MAX) zoom=BOX_ZOOM_MAX;
            if(zoom<BOX_ZOOM_MIN) zoom=BOX_ZOOM_MIN;
            moving=zoom>BOX_ZOOM_MIN && !(held&KEY_SELECT);
            /* the point in the middle stays there while zooming */
            pan_x=pan_x*zoom/old_zoom;pan_y=pan_y*zoom/old_zoom;
            if(moving) { /* the picture slides opposite to the D-pad, like a camera */
                if(held&KEY_LEFT) pan_x+=2*frames;
                if(held&KEY_RIGHT) pan_x-=2*frames;
                if(held&KEY_UP) pan_y+=2*frames;
                if(held&KEY_DOWN) pan_y-=2*frames;
            }
            /* no further than the edges of the front face */
            limit_x=(116*box->width/box->height*(zoom-BOX_ZOOM_MIN))>>9;
            limit_y=(116*(zoom-BOX_ZOOM_MIN))>>9;
            if(pan_x>limit_x) pan_x=limit_x;
            if(pan_x<-limit_x) pan_x=-limit_x;
            if(pan_y>limit_y) pan_y=limit_y;
            if(pan_y<-limit_y) pan_y=-limit_y;
            moved|=zoom!=old_zoom || pan_x!=old_x || pan_y!=old_y;
            /* ease in and out */
            target=moving?0:held&KEY_RIGHT?6:held&KEY_LEFT?-6:0;
            /* upside down, keep Right moving the near face to the right */
            if(Box_Cos(pitch)<0) target=-target;
            speed=Box_Ease(speed,target,frames);
            target=moving?0:held&KEY_UP?6:held&KEY_DOWN?-6:0;
            tilt=Box_Ease(tilt,target,frames);
            /* speeds are in half steps a frame */
            pitch=(pitch+tilt*frames/2)&(BOX_TURN-1);
            /* let go nearly level and it settles level */
            if(!target && !tilt && ((pitch+10)&255)<=20) pitch=((pitch+10)&(BOX_TURN-1))&256;
        }
        angle=(angle+speed*frames/2)&(BOX_TURN-1);
    }
    state->started=1;state->angle=angle;state->pitch=pitch;state->zoom=zoom;
    state->pan_x=pan_x;state->pan_y=pan_y;
    Box_Blank();
    return leave;
}
static void Box_Leave(void){SetMode(MODE_3|BG2_ENABLE);}
