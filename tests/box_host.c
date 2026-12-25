/* "View box art": file checks, projection and the menu row. Built on the
   frontend harness:  gcc -Itests -Icommon tests/box_host.c
   Run with a mock card directory and, optionally, a real .box file to render. */
#define main frontend_main
#include "frontend_host.c"
#undef main

static uint16_t view_palette[256];
static int n_back;
static int view_zoom=256,view_x,view_y;
static void save_view(const char *name)
{
    char path[1400];unsigned i;FILE *f;const uint16_t *page=box_pages[box_shown];
    snprintf(path,sizeof(path),"%s/../%s.ppm",card_root,name);f=fopen(path,"wb");
    fprintf(f,"P6 240 160 255\n");
    for(i=0;i<240*160;i++){
        unsigned p=view_palette[(page[i/2]>>(i&1?8:0))&255];
        fputc((p&31)*255/31,f);fputc(((p>>5)&31)*255/31,f);fputc(((p>>10)&31)*255/31,f);
    }
    fclose(f);
}
static void render(const SlotBox *box,int angle,unsigned *visible_mask,unsigned *columns_used)
{
    int visible[6]={0},x;unsigned i;
    Box_Project(box,angle,view_zoom,view_x,view_y,0,box_columns,visible);
    Box_Draw(box_pages[box_shown],box_columns);
    Box_Palette(box,angle,0,visible,view_palette);
    *visible_mask=0;*columns_used=0;
    for(i=0;i<4;i++)if(visible[i])*visible_mask|=1<<i;
    for(x=0;x<240;x++)if(box_columns[x].bottom>box_columns[x].top){
        const BoxColumn *c=&box_columns[x];
        (*columns_used)++;
        CHECK(c->top>=0 && c->bottom<=BOX_ROWS);
        /* the last texel read stays inside the column */
        if(c->texels)CHECK(c->v>=0 && (c->v+c->step*(c->bottom-c->top-1))>>16 < box->height);
    }
}
static unsigned tilted(const SlotBox *box,int angle,int pitch,int zoom)
{
    int visible[6];unsigned n,count,mask=0;
    count=Box_Shapes(box,angle,pitch,zoom,0,0,0,box_shapes,visible);
    Box_Solid(box_pages[box_shown],box_shapes,count,0);
    Box_Palette(box,angle,pitch,visible,view_palette);
    for(n=0;n<6;n++)if(visible[n])mask|=1<<n;
    return mask;
}
/* A box file with each face one flat index, so faces can be told apart. */
static unsigned fake(unsigned char *out,int width,int height,int depth,unsigned mask)
{
    unsigned i,at=16,n;
    memset(out,0,16);memcpy(out,"SBX1",4);out[4]=width;out[5]=height;out[6]=depth;out[7]=mask;
    for(i=0;i<4;i++){
        if(!(mask&(1<<i)))continue;
        n=(i&1?depth:width)*height;n+=n&1;
        memset(out+at,0,BOX_COLOURS*2);((uint16_t*)(out+at))[0]=0x1f<<(i%3*5);at+=BOX_COLOURS*2;
        memset(out+at,i&1?128:16,n);at+=n;
    }
    return at;
}
static void save_frame(const char *name)
{
    char path[1400];unsigned i;FILE *f;
    snprintf(path,sizeof(path),"%s/../%s.ppm",card_root,name);f=fopen(path,"wb");
    fprintf(f,"P6 240 160 255\n");
    for(i=0;i<240*160;i++){unsigned p=slot_frame[i];fputc((p&31)*255/31,f);fputc(((p>>5)&31)*255/31,f);fputc(((p>>10)&31)*255/31,f);}
    fclose(f);
}
int main(int argc,char **argv)
{
    static unsigned char data[BOX_FILE_LIMIT];
    SlotBox box;unsigned size,mask,used,i;int angle;void *memory;
    if(argc<2)return 2;snprintf(card_root,sizeof(card_root),"%s",argv[1]);
    memory=VirtualAlloc((void*)SLOT_CACHE_BASE,0x30000,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if(memory!=(void*)SLOT_CACHE_BASE)return 2;

    size=fake(data,128,128,23,15);
    CHECK(Box_Parse(&box,data,size) && box.width==128 && box.depth==23);
    CHECK(!Box_Parse(&box,data,size-2));       /* truncated */
    CHECK(!Box_Parse(&box,data,10));
    data[0]='X';CHECK(!Box_Parse(&box,data,size));data[0]='S';
    data[5]=193;CHECK(!Box_Parse(&box,data,size));data[5]=128;
    CHECK(Box_Parse(&box,data,size));

    render(&box,0,&mask,&used);CHECK(mask==1);            /* front only */
    CHECK(used>=110 && used<=130);
    CHECK(box_columns[120].bottom-box_columns[120].top==116);
    render(&box,64,&mask,&used);CHECK(mask==(1|8));       /* Right shows the spine */
    render(&box,128,&mask,&used);CHECK(mask==8);
    render(&box,256,&mask,&used);CHECK(mask==4);          /* back */
    render(&box,384,&mask,&used);CHECK(mask==2);
    for(angle=0;angle<BOX_TURN;angle++){
        render(&box,angle,&mask,&used);
        CHECK(mask && used>10);
        CHECK(!((mask&1)&&(mask&4)) && !((mask&2)&&(mask&8)));
    }
    /* A landscape box, the largest allowed, stays on screen at every angle. */
    size=fake(data,160,100,64,15);CHECK(Box_Parse(&box,data,size));
    for(angle=0;angle<BOX_TURN;angle+=3){render(&box,angle,&mask,&used);CHECK(used<240);}
    /* Zoomed right in and pushed to a corner, the largest box stays in bounds. */
    size=fake(data,192,192,64,15);CHECK(Box_Parse(&box,data,size));
    view_zoom=BOX_ZOOM_MAX;view_x=116*(BOX_ZOOM_MAX-256)/512;view_y=-view_x;
    for(angle=0;angle<BOX_TURN;angle+=5){
        render(&box,angle,&mask,&used);CHECK(mask && used>10);
        for(i=0;i<240;i++)CHECK(box_columns[i].bottom-box_columns[i].top<=BOX_ROWS);
    }
    view_x=view_y=0;render(&box,0,&mask,&used);
    CHECK(used==240 && box_columns[120].top==0 && box_columns[120].bottom==BOX_ROWS);
    view_zoom=256;
    /* A side with no scan stays without one. */
    size=fake(data,128,128,23,13);CHECK(Box_Parse(&box,data,size) && !box.face[1]);
    /* A top scan: three runs of 80 colours, shown when tilted to look down. */
    {
        unsigned at=16,face,n,c;
        memset(data,0,16);memcpy(data,"SBX1",4);data[4]=data[5]=192;data[6]=35;data[7]=31;data[8]=80;
        for(face=0;face<5;face++){
            n=(face==1||face==3?35:192)*(face==4?35:192);n+=n&1;
            for(c=0;c<80;c++)((uint16_t*)(data+at))[c]=face==4?0x3e0:0x1f;at+=160;
            memset(data+at,16+80*(face==4?2:face&1),n);at+=n;
        }
        CHECK(Box_Parse(&box,data,at) && box.face[4] && at<BOX_FILE_LIMIT);
        CHECK(!Box_Parse(&box,data,at-2));
        data[8]=112;CHECK(!Box_Parse(&box,data,at));data[8]=80;CHECK(Box_Parse(&box,data,at));
        CHECK(tilted(&box,0,384,256)==16);
        CHECK(box_shapes[0].texels==box.face[4]);
        CHECK(((box_pages[box_shown][(72*240+120)/2])&255)==176);
        CHECK((view_palette[176]>>5&31)>0 && !(view_palette[176]&31));
    }
    /* Both ends: the bottom is drawn from its scan, in the ends' palette run. */
    {
        unsigned at=16,face,n,c;
        memset(data,0,16);memcpy(data,"SBX1",4);data[4]=data[5]=192;data[6]=35;data[7]=63;data[8]=80;
        for(face=0;face<6;face++){
            n=(face==1||face==3?35:192)*(face>=4?35:192);n+=n&1;
            for(c=0;c<80;c++)((uint16_t*)(data+at))[c]=face==5?0x7c00:0x1f;at+=160;
            memset(data+at,16+80*(face>=4?2:face&1),n);at+=n;
        }
        CHECK(at<=BOX_FILE_LIMIT && Box_Parse(&box,data,at) && box.face[5]);
        CHECK(tilted(&box,0,128,256)==32);
        CHECK(((box_pages[box_shown][(72*240+120)/2])&255)==176);
        CHECK((view_palette[176]>>10&31)>0 && !(view_palette[176]&31));
    }
    /* Half resolution draws the same box, doubled. */
    {
        static uint16_t sharp[120*160];unsigned different,pass,n;int visible[6];
        size=fake(data,192,192,35,15);CHECK(Box_Parse(&box,data,size));
        for(pass=0;pass<2;pass++){
            if(!pass){render(&box,48,&mask,&used);} else tilted(&box,48,40,256);
            memcpy(sharp,box_pages[box_shown],sizeof(sharp));
            memset(box_pages[box_shown],0xff,sizeof(sharp));
            if(!pass){Box_Project(&box,48,256,0,0,1,box_columns,visible);Box_DrawHalf(box_pages[box_shown],box_columns);}
            else {n=Box_Shapes(&box,48,40,256,0,0,1,box_shapes,visible);Box_Solid(box_pages[box_shown],box_shapes,n,1);}
            for(different=0,i=0;i<240*BOX_ROWS;i++){
                unsigned a=(sharp[i/2]>>(i&1?8:0))&255,b=(box_pages[box_shown][i/2]>>(i&1?8:0))&255;
                different+=a!=b;
            }
            CHECK(different<1200);
        }
    }
    /* Tilting: Up shows the bottom, Down the top, never both or two opposites. */
    size=fake(data,192,192,35,15);CHECK(Box_Parse(&box,data,size));
    CHECK(tilted(&box,0,128,256)==32);CHECK(tilted(&box,0,384,256)==16);
    CHECK(tilted(&box,0,40,256)==(1|32));CHECK(tilted(&box,0,256,256)==4);
    for(angle=0;angle<BOX_TURN;angle+=7){
        int p;
        for(p=1;p<BOX_TURN;p+=11){
            unsigned seen=tilted(&box,angle,p,p&1?BOX_ZOOM_MAX:256);
            CHECK(seen && !((seen&5)==5) && !((seen&10)==10) && !((seen&48)==48));
        }
    }
    /* Barely tilted, it looks as it does upright. */
    {
        static uint16_t upright[120*160];unsigned different=0;
        render(&box,48,&mask,&used);memcpy(upright,box_pages[box_shown],sizeof(upright));
        tilted(&box,48,0,256);
        for(i=0;i<240*BOX_ROWS;i++){
            unsigned a=(upright[i/2]>>(i&1?8:0))&255,b=(box_pages[box_shown][i/2]>>(i&1?8:0))&255;
            different+=a!=b;
        }
        CHECK(different<600);
    }
    /* Front only: the other faces draw as plain panels. */
    size=fake(data,128,128,23,1);CHECK(Box_Parse(&box,data,size) && !box.face[2]);
    render(&box,256,&mask,&used);CHECK(mask==4 && !box_columns[120].texels);
    CHECK((box_pages[box_shown][(72*240+120)/2]&255)==BOX_FIRST);

    /* The menu row appears only with a box file, opens the viewer and comes back. */
    slot_frame=(uint16_t*)pReadCache;f_mkdir("/SYSTEM");f_mkdir(SLOT_DIR);f_mkdir("/Games");
    f_mkdir("/Games/GBC");put_file("/Games/GBC/Boxed.gbc","ROM",3);
    slot_animations=0;slot_platform=2;Slot_Scan();
    CHECK(!Slot_HasBox());box_frames=0;events(0,KEY_B,0,0,0);Slot_CartBack();
    CHECK(!box_frames && mock_event==2); /* GBC with no versions or box: only the favourite row */
    f_mkdir(SLOT_DIR "/BOXES");f_mkdir(SLOT_DIR "/BOXES/GBC");
    size=fake(data,128,128,23,13);put_file(SLOT_DIR "/BOXES/GBC/Boxed.box",data,size);
    CHECK(Slot_HasBox());
    memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
    mock_keys[1]=KEY_DOWN;mock_keys[2]=KEY_A;    /* menu: past In-game reset, A on the box row */
    for(i=4;i<60;i++)mock_keys[i]=KEY_RIGHT;  /* viewer: turn */
    mock_keys[62]=KEY_B;mock_keys[66]=KEY_B;  /* leave the viewer, then the menu */
    Slot_CartBack();
    CHECK(box_frames>50);CHECK(mock_event==67);
    /* L and R together go back to the opening view. */
    {
        int visible[6];static uint16_t opening[120*160];
        size=fake(data,128,128,23,15);CHECK(Box_Parse(&box,data,size));
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        for(i=2;i<20;i++)mock_keys[i]=KEY_RIGHT|KEY_UP;
        for(i=22;i<30;i++)mock_keys[i]=KEY_R;
        for(i=30;i<34;i++)mock_keys[i]=KEY_R|KEY_L;
        for(i=34;i<37;i++)mock_keys[i]=KEY_L;
        mock_keys[60]=KEY_B;
        {BoxViewState state={0};CHECK(Box_View(&box,"reset",&state,0)==-1);}
        memcpy(opening,box_pages[box_shown],BOX_ROWS*240);
        Box_Project(&box,BOX_OPENING,256,0,0,0,box_columns,visible);
        Box_Draw(box_pages[box_shown],box_columns);
        CHECK(!memcmp(opening,box_pages[box_shown],BOX_ROWS*240));
    }

    /* The menu itself, for a GBA game with a box. */
    f_mkdir("/Games/GBA");put_file("/Games/GBA/Super Mario Advance.gba","ROM",3);
    f_mkdir(SLOT_DIR "/BOXES/GBA");size=fake(data,128,128,23,13);
    put_file(SLOT_DIR "/BOXES/GBA/Super Mario Advance.box",data,size);
    f_mkdir(SLOT_DIR "/MANUALS");f_mkdir(SLOT_DIR "/MANUALS/GBA");put_file(SLOT_DIR "/MANUALS/GBA/Super Mario Advance.man","SBM2",4);
    slot_platform=0;Slot_Scan();events(0,KEY_B,0,0,0);Slot_CartBack();
    {
        char path[1400];FILE *f;snprintf(path,sizeof(path),"%s/../box-menu.ppm",card_root);f=fopen(path,"wb");
        fprintf(f,"P6 240 160 255\n");
        for(i=0;i<240*160;i++){unsigned p=slot_frame[i];fputc((p&31)*255/31,f);fputc(((p>>5)&31)*255/31,f);fputc(((p>>10)&31)*255/31,f);}
        fclose(f);
    }

    /* Close-ups: A or zooming past the limit opens the nearest face; B or L
       returns to the box as it was. */
    CHECK(Box_Facing(0,0)==0 && Box_Facing(128,0)==3 && Box_Facing(384,0)==1);
    CHECK(Box_Facing(256,0)==2 && Box_Facing(0,384)==4 && Box_Facing(0,128)==5);
    {
        static unsigned char bigger[512+512+480*480+512];
        BoxViewState state={0};BoxBig big;FIL file;int x,y,bad;
        memset(bigger,0,sizeof(bigger));memcpy(bigger,"SBD1",4);bigger[4]=1;
        bigger[8]=480&255;bigger[9]=480>>8;bigger[10]=480&255;bigger[11]=480>>8;bigger[13]=2;
        for(y=0;y<480;y++)for(x=0;x<480;x++)bigger[1024+y*480+x]=(unsigned char)(1+(x/4+y/2*7)%251);
        put_file("/SYSTEM/big.big",bigger,sizeof(bigger));
        CHECK(f_open(&file,"/SYSTEM/big.big",FA_READ)==FR_OK);
        CHECK(Big_Open(&big,&file,0) && big.rows<480 && big.rows>=160);
        CHECK(!Big_Open(&big,&file,2));
        CHECK(Big_Open(&big,&file,0));
        /* scroll down, up and jump about: every row drawn must be the right one */
        {
            static const int tops[]={160,164,168,240,300,320,316,200,100,0,4,320,0,170};
            int n;
            for(n=0;n<14;n++){
                CHECK(Big_Draw(&big,box_pages[0],(n%3)*40,tops[n]));
                for(bad=0,y=0;y<160;y++)for(x=0;x<240;x+=7)
                    bad+=((box_pages[0][(y*240+x)/2]>>(x&1?8:0))&255)!=bigger[1024+(tops[n]+y)*480+(n%3)*40+x];
                CHECK(!bad);
            }
        }
        f_close(&file);
        size=fake(data,128,128,23,15);CHECK(Box_Parse(&box,data,size));
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        for(i=2;i<120;i++)mock_keys[i]=KEY_A;     /* A zooms on past the limit, as R does */
        CHECK(Box_View(&box,"a",&state,1)==0);
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        for(i=2;i<120;i++)mock_keys[i]=KEY_R;     /* on past the limit */
        CHECK(Box_View(&box,"r",&state,1)==0 && state.zoom==BOX_ZOOM_MAX);
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_R;mock_keys[3]=KEY_SELECT|KEY_LEFT;mock_keys[6]=KEY_B;mock_keys[10]=KEY_B;
        CHECK(Box_View(&box,"turn",&state,1)==-1);/* B unzooms, then leaves */
        CHECK(state.zoom==BOX_ZOOM_MIN);
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_A;mock_keys[6]=KEY_B;mock_keys[10]=KEY_B;
        CHECK(Box_View(&box,"none",&state,0)==-1);/* no close-ups: A does nothing */
        CHECK(f_open(&file,"/SYSTEM/big.big",FA_READ)==FR_OK);
        for(n_back=0;n_back<2;n_back++){
            memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
            mock_keys[2]=KEY_DOWN;mock_keys[3]=KEY_RIGHT;mock_keys[6]=n_back?KEY_L:KEY_B;
            {int side=0;CHECK(Box_CloseUp(&file,&side,1));CHECK(mock_event==7 && side==0);}
        }
        /* Select folds round the box: up to the top, up again to the back. */
        CHECK(box_next[0][2]==4 && box_next[5][2]==0 && box_next[4][2]==2);
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_SELECT|KEY_UP;mock_keys[8]=KEY_B;
        {int side=0;CHECK(Box_CloseUp(&file,&side,1) && mock_event==9 && side==4);}
        CHECK((box_pages[box_shown][(20*240+60)/2]&255)==1);   /* the grey square */
        CHECK((box_pages[box_shown][(20*240+10)/2]&255)==0);
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_SELECT|KEY_UP;mock_keys[4]=KEY_SELECT|KEY_UP;mock_keys[6]=KEY_SELECT|KEY_DOWN;
        mock_keys[8]=KEY_SELECT|KEY_UP;mock_keys[10]=KEY_B;
        {int side=0;CHECK(Box_CloseUp(&file,&side,1) && mock_event==11 && side==0);}
        /* and the box comes back turned to whichever side that was */
        for(i=0;i<6;i++){BoxViewState back={0};Box_TurnTo(&back,i);CHECK(Box_Facing(back.angle,back.pitch)==(int)i);}
        f_close(&file);
    }

    /* Manuals: a page opens whole, turns with Left and Right and zooms with R or A. */
    {
        static unsigned char book[1024+2*(512+216*160)+2*(512+360*272)];
        unsigned at=1024,n,z;FIL file;BoxBig big;
        memset(book,0,sizeof(book));memcpy(book,"SBM2",4);book[4]=2;
        for(n=0;n<2;n++) for(z=0;z<2;z++){
            unsigned char *e=book+8+n*16+z*8;
            unsigned w=z?360:216,h=z?270:160;
            e[0]=w&255;e[1]=w>>8;e[2]=h&255;e[3]=h>>8;e[4]=at&255;e[5]=at>>8;e[6]=at>>16;
            /* page one is colour 1 whole and 2 zoomed; page two 3 and 4 */
            memset(book+at+512,n*2+z+1,w*h);at+=(512+w*h+511)/512*512;
        }
        f_mkdir(SLOT_DIR "/MANUALS");f_mkdir(SLOT_DIR "/MANUALS/GBC");
        slot_platform=2;Slot_Scan();CHECK(!Slot_HasManual());
        put_file(SLOT_DIR "/MANUALS/GBC/Boxed.man",book,at);
        CHECK(Slot_HasManual());
        CHECK(f_open(&file,SLOT_DIR "/MANUALS/GBC/Boxed.man",FA_READ)==FR_OK);
        CHECK(Manual_Pages(&file)==2 && Manual_Open(&big,&file,1,0) && big.width==216 && Manual_Open(&big,&file,1,1) && big.width==360);
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_RIGHT;mock_keys[4]=KEY_DOWN;mock_keys[5]=KEY_RIGHT;mock_keys[10]=KEY_B;
        CHECK(Manual_Read(&file) && mock_event==11);
        CHECK((box_pages[box_shown][(80*240+120)/2]&255)==3); /* page two whole, and no further */
        CHECK((box_pages[box_shown][(80*240)/2]&255)==0);     /* with a margin beside it */
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_A;mock_keys[4]=KEY_RIGHT;mock_keys[6]=KEY_B;mock_keys[8]=KEY_A;mock_keys[10]=KEY_B;
        mock_keys[12]=KEY_B;
        CHECK(Manual_Read(&file) && mock_event==13); /* B zoomed in does not close */
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_A;mock_keys[4]=KEY_B;mock_keys[6]=KEY_B;
        CHECK(Manual_Read(&file) && mock_event==7 && (box_pages[box_shown][(80*240+120)/2]&255)==1);
        /* and so does A, at the second press: the D-pad then turns the page */
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_A;mock_keys[4]=KEY_A;mock_keys[6]=KEY_RIGHT;mock_keys[8]=KEY_B;
        CHECK(Manual_Read(&file) && mock_event==9 && (box_pages[box_shown][(80*240+120)/2]&255)==3);
        /* Select turns the page zoomed; L shows it whole again */
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_R;mock_keys[4]=KEY_SELECT|KEY_RIGHT;mock_keys[6]=KEY_L;mock_keys[8]=KEY_B;
        CHECK(Manual_Read(&file) && mock_event==9 && (box_pages[box_shown][(80*240+120)/2]&255)==3);
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_RIGHT;mock_keys[4]=KEY_A;mock_keys[6]=KEY_SELECT|KEY_LEFT;
        mock_keys[8]=KEY_B;mock_keys[10]=KEY_B;
        CHECK(Manual_Read(&file) && mock_event==11 && (box_pages[box_shown][(80*240+120)/2]&255)==1);
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_RIGHT;mock_keys[4]=KEY_LEFT;mock_keys[6]=KEY_L;mock_keys[10]=KEY_B;
        CHECK(Manual_Read(&file) && (box_pages[box_shown][(80*240+120)/2]&255)==1);
        f_close(&file);
        /* the menu offers it beside the box */
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_B;Slot_CartBack();CHECK(mock_event==3);
    }

    /* About this game: facts, then the wrapped description, a page at a time. */
    {
        static const char words[]="\xef\xbb\xbfTitle: Boxed\r\nYear: 1989\r\nPublisher: Nintendo\r\nDeveloper: Bullet-Proof Software and some more people\r\n"
            "Genre: Puzzle\r\nPlayers: 1-2\r\nMultiplayer: Link cable\r\n\r\n"
            "Caf\xc3\xa9 games: a description that has to be wrapped, as it is much longer than one line of the page.\r\n"
            "Another paragraph, which goes on for a while as well so that there is a second page to turn to, and then a little more.\r\n";
        static uint16_t first[240*160];char stop[64];unsigned n;
        f_mkdir(SLOT_DIR "/ABOUT");f_mkdir(SLOT_DIR "/ABOUT/GBC");
        slot_platform=2;Slot_Scan();CHECK(!Slot_HasInfo());
        put_file(SLOT_DIR "/ABOUT/GBC/Boxed.txt",words,sizeof(words)-1);
        CHECK(Slot_HasInfo() && Slot_InfoLoad() && strstr(slot_info,"Caf? games") && !strchr(slot_info,'\r'));
        CHECK(!strncmp(slot_info,"Title: Boxed\n",13));
        CHECK(Slot_InfoPage(0,0,0)==2);
        slot_frame=(uint16_t*)pReadCache;
        Slot_InfoPage(0,1,2);memcpy(first,slot_frame,sizeof(first));save_frame("info-0");
        Slot_InfoPage(1,1,2);CHECK(memcmp(first,slot_frame,sizeof(first)));save_frame("info-1");
        /* Right, round again, Left and close */
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_RIGHT;mock_keys[4]=KEY_RIGHT;mock_keys[6]=KEY_LEFT;mock_keys[8]=KEY_B;
        Slot_ReadInfo();CHECK(mock_event==9);
        /* from the menu, and back to it */
        memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
        mock_keys[2]=KEY_DOWN;mock_keys[4]=KEY_A;mock_keys[8]=KEY_B;mock_keys[12]=KEY_B;
        Slot_CartBack();CHECK(mock_event==13);
        /* its screenshots, after the text: a small one sits in black, and they go round with the pages */
        {
            static unsigned char pic[512+3*160*144*2];unsigned width,height,x,y,k,wrong=0;
            static uint16_t shown[240*160];
            CHECK(!Slot_InfoPictures(&width,&height));
            memcpy(pic,"SPIC",4);pic[4]=3;pic[5]=160;pic[6]=144;
            for(k=0;k<3*160*144;k++){unsigned v=k%160+(k/160%144)*200+k/(160*144)*7+1;pic[512+k*2]=v&255;pic[513+k*2]=v>>8;}
            put_file(SLOT_DIR "/ABOUT/GBC/Boxed.pic",pic,sizeof(pic));
            CHECK(Slot_InfoPictures(&width,&height)==3 && width==160 && height==144);f_close(&gfile);
            for(k=0;k<3;k++){
                memset(slot_frame,0x55,240*160*2);Slot_InfoPicture(k);
                for(y=0;y<160;y++)for(x=0;x<240;x++){
                    unsigned in=x>=40 && x<200 && y>=8 && y<152;
                    wrong+=slot_frame[y*240+x]!=(in?x-40+(y-8)*200+k*7+1:0);
                }
                CHECK(!wrong);
            }
            memcpy(shown,slot_frame,sizeof(shown));Slot_InfoPicture(3);CHECK(memcmp(shown,slot_frame,sizeof(shown)));
            CHECK(Slot_InfoLoad());Slot_InfoPicture(1);Slot_InfoPage(0,1,2);CHECK(!memcmp(first,slot_frame,sizeof(first)));
            /* two pages and three pictures: Left goes to the last picture, and four more to the first page */
            memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
            mock_keys[2]=KEY_LEFT;for(k=0;k<4;k++)mock_keys[4+k*2]=KEY_LEFT;mock_keys[12]=KEY_A;
            Slot_ReadInfo();CHECK(mock_event==13);Slot_InfoPage(0,0,0);
            Slot_InfoPage(0,1,5);memcpy(shown,slot_frame,sizeof(shown));
            memset(mock_keys,0,sizeof(mock_keys));mock_event=0;
            mock_keys[2]=KEY_LEFT;mock_keys[4]=KEY_RIGHT;mock_keys[6]=KEY_B;
            Slot_ReadInfo();CHECK(!memcmp(shown,slot_frame,sizeof(shown)));
            /* cut short, or not one of ours */
            put_file(SLOT_DIR "/ABOUT/GBC/Boxed.pic",pic,sizeof(pic)-1);CHECK(!Slot_InfoPictures(&width,&height));
            pic[5]=241;put_file(SLOT_DIR "/ABOUT/GBC/Boxed.pic",pic,sizeof(pic));CHECK(!Slot_InfoPictures(&width,&height));
            pic[5]=160;pic[0]='X';put_file(SLOT_DIR "/ABOUT/GBC/Boxed.pic",pic,sizeof(pic));CHECK(!Slot_InfoPictures(&width,&height));
            put_file(SLOT_DIR "/ABOUT/GBC/Boxed.pic","",0);CHECK(!Slot_InfoPictures(&width,&height));
        }
        /* text with nothing where it is expected */
        for(n=0;n<6;n++){
            static const char *const odd[]={"","\n\n\n","no facts here","Year:","Title: only","A very long name indeed: not a fact\n\n\nx"};
            strcpy(slot_info,odd[n]);CHECK(Slot_InfoPage(0,1,1)==1);
        }
        memset(slot_info,'W',SLOT_INFO_BYTES);slot_info[SLOT_INFO_BYTES]=0; /* one endless word */
        CHECK(Slot_InfoPage(0,0,0)==(SLOT_INFO_BYTES/SLOT_INFO_WIDTH+1+SLOT_INFO_LINES-1)/SLOT_INFO_LINES);
        snprintf(stop,sizeof(stop),"%s","ab cd ef");CHECK(Slot_InfoFit(stop,stop+8,6)==5);
        snprintf(stop,sizeof(stop),"%s","abcdefgh");CHECK(Slot_InfoFit(stop,stop+8,5)==5);
        put_file(SLOT_DIR "/ABOUT/GBC/Boxed.txt","",0);CHECK(!Slot_InfoLoad());
        /* every row a menu can have still fits on the screen */
        {
            const char *labels[7],*values[7];
            for(n=0;n<7;n++){labels[n]="About this game";values[n]="A";}
            Slot_BlankShelf();Slot_GameOptionsPanel(6,labels,values,7,0);save_frame("options-7");
            Slot_GameOptionsPanel(6,labels,values,7,"Rev A");save_frame("options-7v");
        }
    }

    /* The version split reads each cart's art at its stored size. */
    {
        static uint16_t cart[120*71];const uint16_t *art[SLOT_SPLIT_BANKS];
        SlotSplitLayout at;int x,y,y0,bad=0;
        for(y=0;y<71;y++)for(x=0;x<120;x++)cart[y*120+x]=(uint16_t)(y+1);
        for(i=0;i<SLOT_SPLIT_BANKS;i++)art[i]=cart;
        slot_platform=0;slot_version_count=2;slot_frame=(uint16_t*)pReadCache;
        strcpy(slot_version_names[0],"Original");strcpy(slot_version_names[1],"Other");
        Slot_SplitDraw(art,0,0,256);at=Slot_SplitLayout(0);y0=at.centre-at.h/2-7;
        for(y=0;y<at.h;y++)
            bad+=slot_frame[(y0+y)*240+at.left+50]!=(uint16_t)((((unsigned)y*((71u<<16)/at.h))>>16)+1);
        CHECK(!bad);
    }

    if(argc>2){
        FILE *f=fopen(argv[2],"rb");CHECK(f!=0);if(!f)return 1;
        size=(unsigned)fread(data,1,sizeof(data),f);fclose(f);
        CHECK(Box_Parse(&box,data,size));
        {
            static const int angles[]={0,40,96,128,192,256,320,384};
            static char name[16];
            for(i=0;i<8;i++){
                render(&box,angles[i],&mask,&used);
                snprintf(name,sizeof(name),"box%u",i);save_view(name);
            }
            tilted(&box,48,40,256);save_view("tilt0");
            tilted(&box,48,448,256);save_view("tilt1");
            tilted(&box,208,56,256);save_view("tilt2");
            tilted(&box,0,128-30,256);save_view("tilt3");
            view_zoom=BOX_ZOOM_MAX;render(&box,0,&mask,&used);save_view("zoom0");
            view_y=-60;render(&box,256,&mask,&used);save_view("zoom1");
            view_zoom=448;view_x=40;view_y=0;render(&box,48,&mask,&used);save_view("zoom2");
            view_zoom=256;view_x=view_y=0;
        }
    }
    printf("Box tests: %u checks, %u failed\n",checks,failed);
    return failed?1:0;
}
