/* A small star on the label of every cartridge that is a favourite. It is drawn
   into the cached artwork, so it scales and moves with the cartridge. */
#include "slot_source.h"
/* Where this cartridge's original ROM is. */
static unsigned Slot_CartPath(unsigned index,char *path,unsigned size)
{
    char stem[100];int n;
    if(slot_platform==SLOT_FAVOURITES)n=snprintf(path,size,"%s",Slot_FavouriteAt(index)->path);
    else if(pFilename_buffer[index].filesize==SLOT_FOLDER_ENTRY){
        Slot_Stem(index,stem,sizeof(stem));
        n=snprintf(path,size,"%s/%s/%s",slot_folder,stem,pFilename_buffer[index].filename);
    }else n=snprintf(path,size,"%s/%s",slot_folder,pFilename_buffer[index].filename);
    return n>0 && n<(int)size;
}
static unsigned Slot_IsFavourite(unsigned index)
{
    char path[MAX_path_len];unsigned i;
    if(slot_platform==SLOT_FAVOURITES)return 1;
    if(!slot_favourite_list_valid || !slot_favourite_count)return 0;
    if(!Slot_CartPath(index,path,sizeof(path)))return 0;
    for(i=0;i<slot_favourite_count;i++)if(!strcasecmp(Slot_FavouriteAt(i)->path,path))return 1;
    return 0;
}
static void Slot_Star(uint16_t *pixels,unsigned index,unsigned kind)
{
    static const char *const star[]={
        "     o     ",
        "    o#o    ",
        "    o#o    ",
        "oooo###oooo",
        "o#########o",
        " oo#####oo ",
        "  o#####o  ",
        "  o##o##o  ",
        " o#oo oo#o ",
        " ooo   ooo "};
    unsigned width=slot_widths[kind],x,y;
    unsigned left=slot_labels[kind][0]+slot_labels[kind][2]-12,top=slot_labels[kind][1]+1;
    if(!Slot_IsFavourite(index))return;
    for(y=0;y<sizeof(star)/sizeof(*star);y++)for(x=0;x<11;x++)
        if(star[y][x]!=' ')pixels[(top+y)*width+left+x]=star[y][x]=='#'?SLOT_RGB(255,206,48):SLOT_RGB(48,32,8);
}
/* Read the list for the stars, without it reporting as the shelf's own error. */
static void Slot_LoadStars(void)
{
    unsigned warning=slot_warning,error=slot_scan_error;
    if(slot_platform!=SLOT_FAVOURITES)Slot_ScanFavourites();
    slot_warning=warning;slot_scan_error=error;
}

/* A flag in the other corner, from the game folder's region tag: an empty file
   named as No-Intro writes the countries, such as [Europe].txt or
   [USA, Europe].txt. Two countries share the flag, half each. */
enum {SLOT_NO_FLAG,SLOT_JAPAN,SLOT_USA,SLOT_EUROPE,SLOT_GERMANY,SLOT_FRANCE,SLOT_ITALY,SLOT_SPAIN,SLOT_KOREA,SLOT_CHINA,
      SLOT_AUSTRALIA,SLOT_WORLD};
static DIR slot_flag_dir EWRAM_BSS;
static FILINFO slot_flag_info EWRAM_BSS;
static unsigned Slot_Country(const char *name,unsigned length)
{
    static const char *const names[]={"Japan","USA","Europe","Germany","France","Italy","Spain","Korea","China","Australia","World"};
    unsigned i;
    for(i=0;i<sizeof(names)/sizeof(*names);i++)
        if(strlen(names[i])==length && !strncasecmp(names[i],name,length))return i+1;
    return SLOT_NO_FLAG;
}
/* The first country, and the second above it; 0 if the name is not a region tag. */
static unsigned Slot_TagRegion(const char *name)
{
    unsigned length=strlen(name),first,second=0;
    const char *end,*comma;
    if(length<7 || name[0]!='[' || strcasecmp(name+length-5,"].txt"))return SLOT_NO_FLAG;
    end=name+length-5;name++;
    for(comma=name;comma<end && *comma!=',';comma++){}
    first=Slot_Country(name,comma-name);
    if(!first)return SLOT_NO_FLAG;
    if(comma<end){
        const char *next=comma+1,*stop;
        while(*next==' ')next++;
        for(stop=next;stop<end && *stop!=',';stop++){}
        second=Slot_Country(next,stop-next);
    }
    return first|second<<8;
}
/* Features worth knowing before playing on a GBA, Analogue Pocket or Game Boy
   Player, each shown as a symbol along the bottom of the label. */
enum {SLOT_LINK,SLOT_CLOCK,SLOT_RUMBLE,SLOT_MOTION,SLOT_SOLAR,SLOT_COLOUR,SLOT_ADVANCE,SLOT_PLAYER,SLOT_FEATURES};
static unsigned Slot_TagFeature(const char *name) /* a bit, or 0 */
{
    static const struct {const char *name;unsigned feature;} tags[]={
        {"[Link Cable Supported].txt",SLOT_LINK},
        {"[Link Cable Supported - Split Screen].txt",SLOT_LINK},
        {"[Link Cable Supported - Single Screen].txt",SLOT_LINK},
        {"[Real-Time Clock].txt",SLOT_CLOCK},
        {"[Rumble Support].txt",SLOT_RUMBLE},
        {"[Rumble Support on Pocket].txt",SLOT_RUMBLE},
        {"[Motion Sensor].txt",SLOT_MOTION},
        {"[Solar Sensor].txt",SLOT_SOLAR},
        {"[GBC Enhanced].txt",SLOT_COLOUR},
        {"[GBC Compatible].txt",SLOT_COLOUR},
        {"[GBA Enhanced].txt",SLOT_ADVANCE},
        {"[Game Boy Player Enhanced].txt",SLOT_PLAYER}};
    unsigned i;
    for(i=0;i<sizeof(tags)/sizeof(*tags);i++)if(!strcasecmp(name,tags[i].name))return 1u<<tags[i].feature;
    return 0;
}
/* The region in the low half, the feature bits above it. */
static unsigned Slot_Tags(unsigned index)
{
    char path[MAX_path_len],*name,*folder;unsigned region=SLOT_NO_FLAG,features=0,length;
    if(!Slot_CartPath(index,path,sizeof(path)))return 0;
    /* Only a game with a folder of its own, named after it, has tags. */
    name=strrchr(path,'/');if(!name)return 0;
    *name++=0;
    folder=strrchr(path,'/');if(!folder)return 0;
    folder++;length=strlen(folder);
    if(strncasecmp(folder,name,length) || name[length]!='.' || strchr(name+length+1,'.'))return 0;
    if(f_opendir(&slot_flag_dir,path)!=FR_OK)return 0;
    while(f_readdir(&slot_flag_dir,&slot_flag_info)==FR_OK && slot_flag_info.fname[0]){
        if(slot_flag_info.fattrib&AM_DIR)continue;
        if(!region)region=Slot_TagRegion(slot_flag_info.fname);
        features|=Slot_TagFeature(slot_flag_info.fname);
    }
    f_closedir(&slot_flag_dir);
    return region|features<<16;
}
static unsigned Slot_Region(unsigned index){return Slot_Tags(index)&0xffffu;}
/* Features this flash cartridge lacks are crossed out: red when the game cannot
   be played without one, amber when it plays but goes without. The GBA Pro has
   the sensors but no rumble; the Omega DE has no sensors. Both have a clock. */
#define SLOT_MISSING CART_MISSING_FEATURES
#define SLOT_LACKING CART_LACKING_FEATURES
/* A symbol, 11 by 10 with its border, at the given place in a picture. */
static void Slot_Symbol(uint16_t *pixels,unsigned stride,unsigned feature)
{
    static const char *const shapes[SLOT_FEATURES][8]={
        {"         ","kk     kk","kk     kk","kkkkkkkkk","kkkkkkkkk","kk     kk","kk     kk","         "},
        {"  kkkkk  "," k  k  k ","k   k   k","k   kkk k","k       k","k       k"," k     k ","  kkkkk  "},
        {"         "," k kkk k ","k  kkk  k"," k kkk k ","k  kkk  k"," k kkk k ","k  kkk  k","         "},
        {"  kkkk k "," k    kk ","k    kkk ","k        ","        k"," kkk    k"," kk    k "," k kkkk  "},
        {"    y    "," y  y  y ","   yyy   ","yyyyyyyyy","yyyyyyyyy","   yyy   "," y  y  y ","    y    "},
        {"rrrrrrrrr","rrrrrrrrr","yyyyyyyyy","yyyyyyyyy","ggggggggg","ggggggggg","bbbbbbbbb","bbbbbbbbb"},
        {"         "," ppppppp ","ppsssssp ","pksssssrp","pksssssrp"," psssssp "," ppppppp ","         "},
        {"  ppppp  "," p   pp  ","ppppp p  ","pwwwp p  ","pwwwp p  ","pwwwp p  ","pwwwpp   ","ppppp    "}};
    unsigned x,y;
    for(y=0;y<10;y++)for(x=0;x<11;x++){
        uint16_t colour=SLOT_RGB(48,32,8);
        if(x && x<10 && y && y<9){
            switch(shapes[feature][y-1][x-1]){
                case 'k':colour=SLOT_RGB(40,40,47);break;
                case 'y':colour=SLOT_RGB(232,160,0);break;
                case 'r':colour=SLOT_RGB(206,30,48);break;
                case 'g':colour=SLOT_RGB(20,140,70);break;
                case 'b':colour=SLOT_RGB(24,52,140);break;
                case 'p':colour=SLOT_RGB(94,66,160);break;
                case 's':colour=SLOT_RGB(150,190,120);break;
                case 'w':colour=SLOT_RGB(190,170,230);break;
                default:colour=SLOT_RGB(250,250,250);
            }
        }
        pixels[y*stride+x]=colour;
    }
    if((SLOT_MISSING|SLOT_LACKING)&(1u<<feature))for(y=0;y<10;y++){
        uint16_t cross=SLOT_MISSING&(1u<<feature)?SLOT_RGB(220,20,30):SLOT_RGB(255,160,0);
        x=(y*10+4)/9;
        pixels[y*stride+x]=pixels[y*stride+10-x]=cross;
    }
}
static uint16_t Slot_FlagPixel(unsigned region,unsigned x,unsigned y) /* 11 by 8 */
{
    const uint16_t white=SLOT_RGB(250,250,250),red=SLOT_RGB(206,30,48),blue=SLOT_RGB(24,52,140),
                   gold=SLOT_RGB(255,206,48),black=SLOT_RGB(20,20,20),green=SLOT_RGB(20,140,70),
                   sea=SLOT_RGB(60,130,220);
    static const char *const globe[]={
        "   llsss   ","  lllssll  "," llllsslll "," sllssslll ",
        " ssllsslll "," sslllslls ","  sllssls  ","   lssss   "};
    int dx=2*(int)x-10,dy=2*(int)y-7,far=dx*dx+dy*dy;
    switch(region){
        case SLOT_JAPAN:return far<=29?red:white;
        case SLOT_USA:return x<5 && y<4?((x+y)&1?white:blue):(y&1?white:red);
        case SLOT_EUROPE:return ((x==5 && (y==1 || y==6)) || (y>=3 && y<=4 && (x==2 || x==8)) ||
                                 ((y==2 || y==5) && (x==3 || x==7)))?gold:blue;
        case SLOT_GERMANY:return y<3?black:y<5?red:gold;
        case SLOT_FRANCE:return x<4?blue:x<7?white:red;
        case SLOT_ITALY:return x<4?green:x<7?white:red;
        case SLOT_SPAIN:return y<2 || y>5?red:gold;
        case SLOT_KOREA:return far<=29?(dy<0?red:blue):white;
        case SLOT_AUSTRALIA:
            if(x<5 && y<4)return x==2 || y==1?red:(x==y || x+y==3)?white:blue;
            return (x==8 && (y==1 || y==6)) || (x==9 && y==3) || (x==2 && y==6)?white:blue;
        case SLOT_WORLD:return globe[y][x]=='s'?sea:globe[y][x]=='l'?green:black;
        default:return x>=1 && x<=3 && y>=1 && y<=3?gold:red;
    }
}
static unsigned slot_flag_override; /* a region to fly instead of the game's */
static unsigned slot_source_override; /* a version's own source, if it names one */
static void Slot_TagBadges(uint16_t *pixels,unsigned index,unsigned kind)
{
    unsigned width=slot_widths[kind],x,y,feature,shown=0;
    unsigned left=slot_labels[kind][0]+1,top=slot_labels[kind][1]+1;
    unsigned bottom=slot_labels[kind][1]+slot_labels[kind][3];
    unsigned tags=Slot_Tags(index),region=slot_flag_override?slot_flag_override:tags,first=region&255,second=(region>>8)&255;
    /* Nothing tells a Game Boy Player apart without showing its logo screen, so
       this goes by the setting for one. */
    if(Slot_Console()!=SLOT_CONSOLE_PLAYER)tags&=~(1u<<(16+SLOT_PLAYER));
    if(first)for(y=0;y<10;y++)for(x=0;x<13;x++)
        pixels[(top+y)*width+left+x]=x && x<12 && y && y<9?
            Slot_FlagPixel(second && x>6?second:first,x-1,y-1):SLOT_RGB(48,32,8);
    {
        /* Where this copy came from, between the flag and the star. */
        char name[100],plain[100];unsigned source;
        Slot_Stem(index,name,sizeof(name));
        source=Slot_PlainName(name,plain,sizeof(plain),0,0);
        if(slot_source_override)source=slot_source_override;
        Slot_SourceIcon(pixels+top*width+width/2-6,width,source);
    }
    for(feature=0;feature<SLOT_FEATURES && shown<6;feature++)
        if(tags&(1u<<(16+feature)))Slot_Symbol(pixels+(bottom-11)*width+left+12*shown++,width,feature);
}
/* Everything drawn onto a cartridge's label. */
static void Slot_Badges(uint16_t *pixels,unsigned index,unsigned kind){Slot_Star(pixels,index,kind);Slot_TagBadges(pixels,index,kind);}
