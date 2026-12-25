#ifndef SLOT_SOURCE_H
#define SLOT_SOURCE_H

/* [Tags] in file and folder names say where a copy came from, or which region
   it is for. On screen they become a picture: an icon like the store's own on
   the cartridge, or its flag. The names on the card are never changed. */
enum {SLOT_FROM_UNKNOWN,SLOT_FROM_3DS,SLOT_FROM_WIIU,SLOT_FROM_SWITCH,SLOT_FROM_STEAM,
      SLOT_FROM_EVERCADE,SLOT_FROM_ITCH,SLOT_FROM_COLLECTION,SLOT_SOURCES,SLOT_FROM_NOWHERE};

static unsigned Slot_Within_(const char *tag,unsigned length,const char *word)
{
    unsigned n=strlen(word),i;
    for(i=0;i+n<=length;i++)if(!strncasecmp(tag+i,word,n))return 1;
    return 0;
}
/* What one tag (without its brackets) says about the source. Long names are cut
   to their first word on some cards, so the first word is enough for most. */
static unsigned Slot_SourceOf(const char *tag,unsigned length)
{
    static const struct {const char *word;unsigned char start,source;} words[]={
        {"Wii Disc",1,SLOT_FROM_COLLECTION},{"Wii",1,SLOT_FROM_WIIU},{"3DS",1,SLOT_FROM_3DS},
        {"Switch",1,SLOT_FROM_SWITCH},{"Steam",1,SLOT_FROM_STEAM},{"Evercade",1,SLOT_FROM_EVERCADE},
        {"Itch",1,SLOT_FROM_ITCH},{"No-Intro",1,SLOT_FROM_NOWHERE},{"Collection",0,SLOT_FROM_COLLECTION},
        {"Remix",0,SLOT_FROM_COLLECTION},{"Anthology",0,SLOT_FROM_COLLECTION},
        {"Sonic Advance +",1,SLOT_FROM_COLLECTION},{"Pokemon Box",1,SLOT_FROM_COLLECTION},
        {"Teenage",1,SLOT_FROM_COLLECTION},{"Charlie",1,SLOT_FROM_COLLECTION}};
    unsigned i;
    for(i=0;i<sizeof(words)/sizeof(*words);i++) {
        unsigned n=strlen(words[i].word);
        if(words[i].start?length>=n && !strncasecmp(tag,words[i].word,n):Slot_Within_(tag,length,words[i].word))
            return words[i].source;
    }
    return SLOT_FROM_UNKNOWN;
}
/* The region a tag names, as a country or a language; 0 if it names something else. */
static unsigned Slot_RegionOf(const char *tag,unsigned length)
{
    static const struct {const char *word;unsigned char region;} words[]={
        {"Japan",1},{"Japanese",1},{"USA",2},{"English",2},{"Europe",3},{"PAL",3},{"Germany",4},{"German",4},
        {"France",5},{"French",5},{"Italy",6},{"Italian",6},{"Spain",7},{"Spanish",7},{"Korea",8},
        {"China",9},{"Australia",10},{"World",11}};
    unsigned first=0,i,start=0,end;
    /* Every part of "USA, Australia" or "Spanish & Italian" has to be one. */
    for(end=0;end<=length;end++) {
        unsigned n,region=0;
        if(end<length && tag[end]!=',' && tag[end]!='&')continue;
        while(start<end && tag[start]==' ')start++;
        for(n=end-start;n && tag[start+n-1]==' ';n--){}
        for(i=0;i<sizeof(words)/sizeof(*words);i++)
            if(strlen(words[i].word)==n && !strncasecmp(tag+start,words[i].word,n)){region=words[i].region;break;}
        if(!region)return 0;
        if(!first)first=region;
        start=end+1;
    }
    return first;
}
/* The name without the tags a picture stands for. regions also drops region
   tags. Returns the source to show; region, if asked for, gets the first one. */
static unsigned Slot_PlainName(const char *name,char *out,unsigned size,unsigned regions,unsigned *region)
{
    unsigned used=0,source=SLOT_FROM_UNKNOWN;
    if(region)*region=0;
    while(*name && used+1<size) {
        const char *close=*name=='['?strchr(name,']'):0;
        if(close) {
            unsigned length=(unsigned)(close-name-1),from=Slot_SourceOf(name+1,length);
            unsigned land=regions?Slot_RegionOf(name+1,length):0;
            if(from || land) {
                if(from && from!=SLOT_FROM_NOWHERE && !source)source=from;
                if(land && region && !*region)*region=land;
                name=close+1;
                while(*name==' ')name++;
                continue;
            }
        }
        out[used++]=*name++;
    }
    while(used && (out[used-1]==' ' || out[used-1]=='-'))used--;
    out[used]=0;
    return source;
}
/* What a version is called on screen: one that only differs by region or
   source is the game as it was. */
static void Slot_VersionLabel(const char *name,char *out,unsigned size)
{
    Slot_PlainName(name,out,size,1,0);
    if(!out[0])snprintf(out,size,"Original");
}

/* An icon after each store's own, 11 by 11 inside a dark edge. */
static void Slot_SourceIcon(uint16_t *pixels,unsigned stride,unsigned source)
{
    static const char *const art[SLOT_SOURCES-1][11]={
        /* 3DS eShop: the orange shopping bag */
        {"ooooooooooo","oooowwwoooo","ooowoooweoo","oowwwwwwwoo","oowwwwwwwoo","oowwowowwoo",
         "oowwwwwwwoo","oowwooowwoo","oowwwwwwwoo","oowwwwwwwoo","ooooooooooo"},
        /* Wii U: blue, with the GamePad */
        {"ccccccccccc","ccccccccccc","cwwwwwwwwwc","wwcccccccww","wkcwwwwwckw","wwcwwwwwcww",
         "wkcwwwwwcww","wwcccccccww","cwwwwwwwwwc","ccccccccccc","ccccccccccc"},
        /* Switch: the two Joy-Con */
        {"rrrrrrrrrrr","rrwwwrwwrrr","rwrrwrwwwrr","rwwrwrwwwwr","rwrrwrwwwwr","rwrrwrwwrwr",
         "rwrrwrwwwwr","rwrrwrwwwwr","rwrrwrwwwrr","rrwwwrwwrrr","rrrrrrrrrrr"},
        /* Steam: the wheel and crank */
        {"nnnnnnnnnnn","nnnnnnwwwnn","nnnnnwnnnwn","nnnnnwnwnwn","nnnnnwnnnwn","wwnnwnwwwnn",
         "nwwwnwnnnnn","nnwnnnwnnnn","nnwnnnwnnnn","nnnwwwnnnnn","nnnnnnnnnnn"},
        /* Evercade: Cadey, its cartridge mascot */
        {"dddddddddrr","ddddddddddr","dwwwwwwwwda","dwkkkkkkkwa","rakwkwkwkaa","awkwkwkwkwd",
         "dwkkkkkkkwd","rwwwwwwwwwd","rddrrddrrdd","dddrrddrddd","drrddrrdddd"},
        /* itch.io: the shop front */
        {"wwwwwwwwwww","wiiiiiiiiiw","iiwiiwiiwii","iwiiwiiwiiw","wiiiiiiiiiw","wiiwwwwwiiw",
         "wiwwiiiwwiw","wiwiiiiiwiw","wiiiwwwiiiw","wiiiiiiiiiw","wwwwwwwwwww"},
        /* A collection: a stack of games */
        {"ggggggggggg","gggkkkkkkkg","gggkwwwwwkg","gkkkkkkkwkg","gkwwwwwkwkg","kkkkkkkwwkg",
         "kwwwwwkwkkg","kwwwwwkwkgg","kwwwwwkkkgg","kkkkkkkgggg","ggggggggggg"}};
    unsigned x,y;
    if(!source || source>=SLOT_SOURCES)return;
    for(y=0;y<13;y++)for(x=0;x<13;x++) {
        uint16_t colour=SLOT_RGB(48,32,8);
        if(x && x<12 && y && y<12)switch(art[source-1][y-1][x-1]) {
            case 'o':colour=SLOT_RGB(240,128,8);break;
            case 'e':colour=SLOT_RGB(240,128,8);break;
            case 'c':colour=SLOT_RGB(0,156,204);break;
            case 'r':colour=SLOT_RGB(228,8,24);break;
            case 'n':colour=SLOT_RGB(24,40,72);break;
            case 'i':colour=SLOT_RGB(248,88,88);break;
            case 'g':colour=SLOT_RGB(232,168,32);break;
            case 'a':colour=SLOT_RGB(148,148,156);break;
            case 'd':colour=SLOT_RGB(64,64,74);break;
            case 'k':colour=SLOT_RGB(40,40,47);break;
            default:colour=SLOT_RGB(250,250,250);
        }
        pixels[y*stride+x]=colour;
    }
}
#endif
