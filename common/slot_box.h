/* A game's retail box as a rotating 3D object. Art comes from
   tools/make_box_art.py: SYSTEM/SLOT/BOXES/<system>/<game>.box
     bytes 0..15  "SBX1", width, height, depth (texels), faces mask,
                  colours per face (0 means 112), 7 zero
     then, for each face in the mask (front, right side, back, left side, top, bottom):
     that many colours (BGR555), then width x height texels (depth x height for
     a side, width x depth for an end), stored column by column. A box never
     shows both faces of a pair, so the front and back share one run of the
     palette, the sides a second and the ends a third, and lighting a face is
     just dimming its run. Texels are stored already offset into their run:
     16 for front and back, then 16+colours, then 16+2*colours. A file with an
     end therefore has at most 80 colours a face. */
#define BOX_COLOURS 112     /* the most, without an end */
#define BOX_TOP_COLOURS 80
#define BOX_MAX_WIDTH 192
#define BOX_MAX_HEIGHT 192
#define BOX_MAX_DEPTH 64
#define BOX_ROWS 144        /* rows the box is drawn in; the name sits below */
#define BOX_CENTRE 72
#define BOX_ZOOM_MIN 256    /* Q8: the whole box on screen */
#define BOX_ZOOM_MAX 640
#define BOX_TURN 512        /* one full rotation */
enum { BOX_BACKGROUND, BOX_INK, BOX_TOP, BOX_BOTTOM, BOX_FIRST=16 };
typedef struct {
    int width,height,depth,colours;
    const unsigned char *face[6];   /* 0: this face has no scan */
    const uint16_t *palette[6];
} SlotBox;
/* One screen column: texel pointer (or 0 with a flat index), rows and step. */
typedef struct {
    const unsigned char *texels;
    int top,bottom,v,step,flat;
} BoxColumn;

static const int16_t box_sine[129]={0,201,402,603,804,1005,1205,1406,1606,1806,2006,2205,2404,2603,2801,2999,3196,3393,3590,3786,3981,4176,4370,4563,4756,4948,5139,5330,5520,5708,5897,6084,6270,6455,6639,6823,7005,7186,7366,7545,7723,7900,8076,8250,8423,8595,8765,8935,9102,9269,9434,9598,9760,9921,10080,10238,10394,10549,10702,10853,11003,11151,11297,11442,11585,11727,11866,12004,12140,12274,12406,12537,12665,12792,12916,13039,13160,13279,13395,13510,13623,13733,13842,13949,14053,14155,14256,14354,14449,14543,14635,14724,14811,14896,14978,15059,15137,15213,15286,15357,15426,15493,15557,15619,15679,15736,15791,15843,15893,15941,15986,16029,16069,16107,16143,16176,16207,16235,16261,16284,16305,16324,16340,16353,16364,16373,16379,16383,16384};
static int Box_Sin(int angle)
{
    int a=angle&(BOX_TURN-1),sign=1;
    if(a>=256){a-=256;sign=-1;}
    return sign*box_sine[a>128?256-a:a];
}
static int Box_Cos(int angle){return Box_Sin(angle+128);}

/* Reads and checks a .box file image. */
static unsigned Box_Parse(SlotBox *box,const unsigned char *data,unsigned size)
{
    unsigned i,at=16;
    if(size<16 || memcmp(data,"SBX1",4)) return 0;
    box->width=data[4]; box->height=data[5]; box->depth=data[6];
    if(box->width<8 || box->width>BOX_MAX_WIDTH || box->height<8 ||
       box->height>BOX_MAX_HEIGHT || !box->depth || box->depth>BOX_MAX_DEPTH) return 0;
    box->colours=data[8]?data[8]:BOX_COLOURS;
    if(box->colours>((data[7]&48)?BOX_TOP_COLOURS:BOX_COLOURS)) return 0;
    for(i=0;i<6;i++) {
        unsigned across=i==1||i==3?box->depth:box->width,bytes=across*(i>=4?box->depth:box->height);
        unsigned padded=(bytes+1)&~1u; /* keeps the next palette aligned */
        box->face[i]=0; box->palette[i]=0;
        if(!(data[7]&(1<<i))) continue;
        if(at+box->colours*2+padded>size) return 0;
        box->palette[i]=(const uint16_t*)(data+at); at+=box->colours*2;
        box->face[i]=data+at; at+=padded;
    }
    return 1;
}
static uint16_t Box_Dim(uint16_t colour,int light)
{
    int r=(colour&31)*light>>8,g=(colour>>5&31)*light>>8,b=(colour>>10&31)*light>>8;
    return r|g<<5|b<<10;
}
/* The palette for one viewing angle: only the visible faces' halves matter. */
static void Box_Palette(const SlotBox *box,int angle,int pitch,const int *visible,uint16_t *palette)
{
    int f,i;
    palette[BOX_BACKGROUND]=3|3<<5|4<<10;
    palette[BOX_INK]=0x7fff;
    { /* an end with no scan: plain card */
        int facing=Box_Sin(pitch);
        if(facing<0) facing=-facing;
        palette[BOX_TOP]=palette[BOX_BOTTOM]=Box_Dim((uint16_t)(12|12<<5|13<<10),112+(144*facing>>14));
    }
    for(f=0;f<6;f++) {
        int facing,light,first=BOX_FIRST+(f>=4?2:f&1)*box->colours;
        if(!visible[f] || (f>=4 && !box->face[f])) continue;
        if(f>=4) facing=Box_Sin(pitch);
        else facing=(int)((long long)(f&1?Box_Sin(angle):Box_Cos(angle))*Box_Cos(pitch)>>14);
        if(facing<0) facing=-facing;
        light=112+(144*facing>>14);
        for(i=0;i<box->colours;i++)
            palette[first+i]=Box_Dim(box->face[f]?box->palette[f][i]:(uint16_t)(12|12<<5|13<<10),light);
    }
}
/* Projects the four upright edges and fills in what each screen column shows.
   visible[f] is set for the faces that face the camera. */
/* zoom is Q8; pan_x and pan_y slide the picture, in screen pixels. half draws
   at 120 x 72, for doubling: a quarter of the work while the box is moving. */
static void Box_Project(const SlotBox *box,int angle,int zoom,int pan_x,int pan_y,int half,
                        BoxColumn *columns,int *visible)
{
    int s=Box_Sin(angle),c=Box_Cos(angle);
    int half_w=box->width/2,half_d=box->depth/2;
    /* The camera stays 3.3 box heights away. Scaled so the front face, head
       on and not zoomed, is 116 rows tall. */
    int distance=box->height*420/128;
    int focal=(116*(distance-half_d)/box->height*zoom>>8)>>half;
    int width=240>>half,rows=BOX_ROWS>>half,middle=BOX_CENTRE>>half;
    int sx[4],iz[4],f,x;
    const int px[4]={-half_w,box->width-half_w,box->width-half_w,-half_w};
    const int pz[4]={-half_d,-half_d,box->depth-half_d,box->depth-half_d};
    for(f=0;f<4;f++) {
        int rx=(px[f]*c-pz[f]*s)>>6,z=(distance<<8)+((px[f]*s+pz[f]*c)>>6); /* Q8 */
        sx[f]=(((120+pan_x)<<8)>>half)+focal*rx/(z>>8);
        iz[f]=(1<<30)/z;
    }
    for(x=0;x<width;x++){columns[x].texels=0;columns[x].top=columns[x].bottom=middle;columns[x].flat=BOX_BACKGROUND;}
    for(f=0;f<4;f++) {
        int next=(f+1)&3,across=f&1?box->depth:box->width;
        int left=sx[f],right=sx[next],span=right-left,first,last,diz,duz;
        long long iz_at,uz_at;
        visible[f]=span>0;
        if(span<=0) continue;
        first=(left+127)>>8; last=(right+127)>>8; /* columns whose centre is inside */
        if(first<0) first=0;
        if(last>width) last=width;
        /* 1/z and u/z are straight lines across the screen: perspective correct. */
        diz=(int)(((long long)(iz[next]-iz[f])<<16)/span);      /* per Q8 step */
        duz=(int)(((long long)across*iz[next]<<16)/span);
        iz_at=((long long)iz[f]<<16)+(long long)diz*((first<<8)+128-left);
        uz_at=(long long)duz*((first<<8)+128-left);
        for(x=first;x<last;x++,iz_at+=(long long)diz<<8,uz_at+=(long long)duz<<8) {
            BoxColumn *column=&columns[x];
            int w=(int)(iz_at>>16),u=(int)(uz_at>>16)/w;
            int rows_q8=(focal*box->height*w)>>14;              /* column height */
            int top=(((BOX_CENTRE+pan_y)<<8)>>half)-rows_q8/2,step=(int)(((unsigned)box->height<<24)/rows_q8);
            int y0=(top+127)>>8,y1=(top+rows_q8+127)>>8;
            if(u<0) u=0;
            if(u>=across) u=across-1;
            column->v=(int)((long long)step*((y0<<8)+128-top)>>8);
            column->step=step;
            if(y0<0){column->v+=-y0*step;y0=0;}
            if(y1>rows) y1=rows;
            column->top=y0; column->bottom=y1;
            column->texels=box->face[f]?box->face[f]+u*box->height:0;
            column->flat=BOX_FIRST+(f&1)*box->colours;
        }
    }
}
/* 8-bit VRAM takes 16-bit writes only, so columns are drawn two at a time. */
static inline unsigned Box_Texel(const BoxColumn *c,int y,int *v)
{
    unsigned index=c->flat;
    if(y<c->top || y>=c->bottom) return BOX_BACKGROUND;
    if(c->texels){index=c->texels[*v>>16];*v+=c->step;}
    return index;
}
/* The 120 columns of a half resolution projection, each pixel doubled. */
static void SLOT_FAST Box_DrawHalf(uint16_t *page,const BoxColumn *columns)
{
    const uint16_t blank=BOX_BACKGROUND|BOX_BACKGROUND<<8;
    int x,y;
    for(x=0;x<120;x++) {
        const BoxColumn *c=&columns[x];
        uint16_t *out=page+x;
        const unsigned char *texels=c->texels;
        int v=c->v,step=c->step,flat=c->flat*0x101;
        for(y=0;y<c->top;y++,out+=240) out[0]=out[120]=blank;
        if(texels)
            for(;y<c->bottom;y++,out+=240,v+=step){unsigned p=texels[v>>16];out[0]=out[120]=(uint16_t)(p|p<<8);}
        else
            for(;y<c->bottom;y++,out+=240) out[0]=out[120]=(uint16_t)flat;
        for(;y<BOX_ROWS/2;y++,out+=240) out[0]=out[120]=blank;
    }
}
static void SLOT_FAST Box_Draw(uint16_t *page,const BoxColumn *columns)
{
    const uint16_t blank=BOX_BACKGROUND|BOX_BACKGROUND<<8;
    int x,y;
    for(x=0;x<240;x+=2) {
        const BoxColumn *a=&columns[x],*b=&columns[x+1];
        uint16_t *out=page+x/2;
        int top=a->top<b->top?a->top:b->top,bottom=a->bottom>b->bottom?a->bottom:b->bottom;
        int both=a->top>b->top?a->top:b->top,end=a->bottom<b->bottom?a->bottom:b->bottom;
        int va=a->v,vb=b->v;
        if(!a->texels || !b->texels || both>=end) both=end=bottom;
        for(y=0;y<top;y++,out+=120) *out=blank;
        for(;y<both;y++,out+=120){unsigned lo=Box_Texel(a,y,&va);*out=lo|Box_Texel(b,y,&vb)<<8;}
        {   /* the bulk: both columns textured, no tests per pixel */
            const unsigned char *ta=a->texels,*tb=b->texels;int sa=a->step,sb=b->step;
            for(;y<end;y++,out+=120){*out=ta[va>>16]|tb[vb>>16]<<8;va+=sa;vb+=sb;}
        }
        for(;y<bottom;y++,out+=120){unsigned lo=Box_Texel(a,y,&va);*out=lo|Box_Texel(b,y,&vb)<<8;}
        for(;y<BOX_ROWS;y++,out+=120) *out=blank;
    }
}

/* Tilted, the upright edges are no longer upright, so the columns above do not
   apply: each face is filled as a four-cornered shape, row by row, into a line
   buffer. Perspective is exact every 32 pixels and straight between. */
typedef struct { int x,y,iz,uz,vz; } BoxPoint;   /* x,y Q8 on screen */
typedef struct {
    int top,bottom,x;                            /* rows in Q8, x at the top */
    int iz,uz,vz;
    long long dx,diz,duz,dvz;                    /* Q16 per Q8 row */
} BoxEdge;
typedef struct {
    BoxEdge edge[4];
    const unsigned char *texels;
    int top,bottom,across,down,flat;
} BoxShape;
/* Corner signs (x, y, z) of each face, clockwise from the texture's top left. */
static const signed char box_corners[6][4][3]={
    {{-1,-1,-1},{ 1,-1,-1},{ 1, 1,-1},{-1, 1,-1}},   /* front */
    {{ 1,-1,-1},{ 1,-1, 1},{ 1, 1, 1},{ 1, 1,-1}},   /* right side */
    {{ 1,-1, 1},{-1,-1, 1},{-1, 1, 1},{ 1, 1, 1}},   /* back */
    {{-1,-1, 1},{-1,-1,-1},{-1, 1,-1},{-1, 1, 1}},   /* left side */
    {{-1,-1, 1},{ 1,-1, 1},{ 1,-1,-1},{-1,-1,-1}},   /* top */
    {{-1, 1,-1},{ 1, 1,-1},{ 1, 1, 1},{-1, 1, 1}},   /* bottom */
};
/* Fills shapes[] with the faces that face the camera; returns how many. */
static unsigned Box_Shapes(const SlotBox *box,int angle,int pitch,int zoom,int pan_x,int pan_y,int half,
                           BoxShape *shapes,int *visible)
{
    int s=Box_Sin(angle),c=Box_Cos(angle),sp=Box_Sin(pitch),cp=Box_Cos(pitch);
    int distance=box->height*420/128;
    int focal=(116*(distance-box->depth/2)/box->height*zoom>>8)>>half;
    unsigned count=0;int f,i;
    for(f=0;f<6;f++) {
        BoxPoint p[4];long long area=0;
        BoxShape *shape=&shapes[count];
        int across=f==1||f==3?box->depth:box->width,down=f>=4?box->depth:box->height;
        for(i=0;i<4;i++) {
            const signed char *k=box_corners[f][i];
            int x=k[0]>0?box->width-box->width/2:-(box->width/2);
            int y=k[1]>0?box->height-box->height/2:-(box->height/2);
            int z=k[2]>0?box->depth-box->depth/2:-(box->depth/2);
            int x1=(x*c-z*s)>>6,z1=(x*s+z*c)>>6;                  /* Q8: turn */
            int y2=(int)((((long long)y<<8)*cp+(long long)z1*sp)>>14);       /* tilt */
            int z2=(int)((-((long long)y<<8)*sp+(long long)z1*cp)>>14)+(distance<<8);
            p[i].x=(((120+pan_x)<<8)>>half)+(int)((long long)focal*x1/(z2>>8));
            p[i].y=(((BOX_CENTRE+pan_y)<<8)>>half)+(int)((long long)focal*y2/(z2>>8));
            p[i].iz=(1<<30)/(z2>>4);
            p[i].uz=i==1||i==2?across*p[i].iz:0;
            p[i].vz=i>=2?down*p[i].iz:0;
        }
        for(i=0;i<4;i++) {
            const BoxPoint *a=&p[i],*b=&p[(i+1)&3];
            area+=(long long)a->x*b->y-(long long)b->x*a->y;
        }
        visible[f]=area>0;
        if(area<=0) continue;
        shape->top=0x7fffffff;shape->bottom=-0x7fffffff;
        for(i=0;i<4;i++) {
            const BoxPoint *a=&p[i],*b=&p[(i+1)&3];
            BoxEdge *e=&shape->edge[i];
            int rows;
            if(a->y>b->y){const BoxPoint *t=a;a=b;b=t;}
            rows=b->y-a->y;
            e->top=a->y;e->bottom=b->y;e->x=a->x;e->iz=a->iz;e->uz=a->uz;e->vz=a->vz;
            if(rows) {
                e->dx=((long long)(b->x-a->x)<<16)/rows;
                e->diz=((long long)(b->iz-a->iz)<<16)/rows;
                e->duz=((long long)(b->uz-a->uz)<<16)/rows;
                e->dvz=((long long)(b->vz-a->vz)<<16)/rows;
            }
            if(a->y<shape->top)shape->top=a->y;
            if(b->y>shape->bottom)shape->bottom=b->y;
        }
        shape->texels=box->face[f];
        shape->across=across;shape->down=down;
        shape->flat=f==4?BOX_TOP:f==5?BOX_BOTTOM:BOX_FIRST+(f&1)*box->colours;
        count++;
    }
    return count;
}
/* tz/iz in Q16, given one reciprocal of iz for both texture axes. */
static inline int Box_Texture(int tz,unsigned reciprocal,int size)
{
    unsigned t=(unsigned)(((unsigned long long)(unsigned)tz*reciprocal)>>16);
    if(t>=(unsigned)size<<16) t=((unsigned)size<<16)-1;
    return (int)t;
}
static void SLOT_FAST Box_Solid(uint16_t *page,const BoxShape *shapes,unsigned count,int half)
{
    uint32_t line[60];
    unsigned char *pixels=(unsigned char*)line;
    int y,i;unsigned n;
    int width=240>>half;
    for(y=0;y<BOX_ROWS>>half;y++,page+=120<<half) {
        int centre=(y<<8)+128;
        for(i=0;i<width/4;i++) line[i]=BOX_BACKGROUND*0x01010101u;
        for(n=0;n<count;n++) {
            const BoxShape *shape=&shapes[n];
            int left=0x7fffffff,right=-0x7fffffff,first,last,x,span;
            int iz[2]={0,0},uz[2]={0,0},vz[2]={0,0};
            unsigned scale;
            if(centre<shape->top || centre>=shape->bottom) continue;
            for(i=0;i<4;i++) {
                const BoxEdge *e=&shape->edge[i];
                int off,at,end;
                if(centre<e->top || centre>=e->bottom) continue;
                off=centre-e->top;
                at=e->x+(int)(e->dx*off>>16);
                for(end=0;end<2;end++) {
                    if(end?at<=right:at>=left) continue;
                    if(end) right=at; else left=at;
                    iz[end]=e->iz+(int)(e->diz*off>>16);
                    uz[end]=e->uz+(int)(e->duz*off>>16);
                    vz[end]=e->vz+(int)(e->dvz*off>>16);
                }
            }
            first=(left+127)>>8;last=(right+127)>>8;
            if(first<0)first=0;
            if(last>width)last=width;
            if(first>=last) continue;
            if(!shape->texels) {
                for(x=first;x<last;x++) pixels[x]=shape->flat;
                continue;
            }
            span=right-left;
            scale=(1u<<24)/(unsigned)span;
            {
                int u=0,v=0,have=0;
                for(x=first;x<last;) {
                    int step=last-1-x,u1,v1,du,dv,w,t;
                    if(step>32) step=32;
                    if(!have) {
                        t=(int)((((x<<8)+128)-left)*scale);
                        w=(int)(0xffffffffu/(unsigned)(iz[0]+(int)((long long)(iz[1]-iz[0])*t>>24)));
                        u=Box_Texture(uz[0]+(int)((long long)(uz[1]-uz[0])*t>>24),(unsigned)w,shape->across);
                        v=Box_Texture(vz[0]+(int)((long long)(vz[1]-vz[0])*t>>24),(unsigned)w,shape->down);
                        have=1;
                    }
                    if(!step){pixels[x]=shape->texels[(u>>16)*shape->down+(v>>16)];break;}
                    t=(int)(((((x+step)<<8)+128)-left)*scale);
                    w=(int)(0xffffffffu/(unsigned)(iz[0]+(int)((long long)(iz[1]-iz[0])*t>>24)));
                    u1=Box_Texture(uz[0]+(int)((long long)(uz[1]-uz[0])*t>>24),(unsigned)w,shape->across);
                    v1=Box_Texture(vz[0]+(int)((long long)(vz[1]-vz[0])*t>>24),(unsigned)w,shape->down);
                    if(step==32){du=(u1-u)/32;dv=(v1-v)/32;}else{du=(u1-u)/step;dv=(v1-v)/step;}
                    {
                        const unsigned char *texels=shape->texels;
                        int down=shape->down,end=x+step;
                        for(;x<end;x++,u+=du,v+=dv) pixels[x]=texels[(u>>16)*down+(v>>16)];
                    }
                    u=u1;v=v1;
                }
            }
        }
        if(half) {                              /* each pixel twice, each row twice */
            for(i=0;i<120;i++) page[i]=page[i+120]=(uint16_t)(pixels[i]*0x101);
        } else
            for(i=0;i<60;i++) ((uint32_t*)page)[i]=line[i];
    }
}
