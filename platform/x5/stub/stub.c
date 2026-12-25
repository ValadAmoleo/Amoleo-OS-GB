/* Takes the place of the stock menu's file browser (and fits in the space of
   its diagnostics menu): load our front end, let it choose, then start the
   game with the stock menu's own code. Holding B at power on skips it all. */
typedef unsigned short u16;
typedef unsigned int u32;
#include "handover.h"

#define STOCK(type,offset) ((type)(0x02000000u+(offset)+1u))
#define CLEAR()        STOCK(void(*)(void),0x6a3c)()
#define LINE(row)      STOCK(void(*)(unsigned),0x6bac)(row)
#define PRINT(text)    STOCK(void(*)(const char*),0x6e70)(text)
#define OPEN(path)     STOCK(int(*)(const char*,int),0x35d8)(path,1)
#define READ(to,bytes) STOCK(int(*)(void*,u32),0x3630)(to,bytes)
#define CLOSE()        STOCK(int(*)(void),0x361c)()
#define MOUNT()        STOCK(int(*)(void),0x3410)()
#define STOP_READ()    STOCK(int(*)(void),0x1f7c)()
#define SELECT(path)   STOCK(int(*)(char*,int),0x252c)(path,1)
#define START()        STOCK(int(*)(void),0x2764)()
#define BROWSER()      STOCK(int(*)(void),0x30ec)()
#define KEYS()         (~*(volatile u16*)0x04000130u&0x3ffu)

int x5_handover(void);

static void show(const char *text,int code)
{
    static const char hex[]="0123456789ABCDEF";
    char line[3];
    line[0]=hex[(code>>4)&15];line[1]=hex[code&15];line[2]=0;
    CLEAR();
    LINE(7);PRINT(text);
    LINE(9);PRINT(line);
    LINE(11);PRINT("B: stock menu");
    while(!(KEYS()&2));
    while(KEYS()&2);
}

__attribute__((section(".text.entry"),used))
int x5_main(void)
{
    char path[256];
    const char *from=(const char*)X5_MAILBOX;
    unsigned i;
    int result;
    if(KEYS()&2) return BROWSER();
    CLEAR();LINE(9);PRINT("Amoleo OS"); /* over whatever the stock menu last showed */
    result=OPEN("GBASYS/SLOT/FRONTEND.BIN");
    if(!result){
        result=READ((void*)X5_FRONTEND_ADDRESS,0x100000);
        CLOSE();
    }
    if(result || *(volatile u32*)(X5_FRONTEND_ADDRESS+0xAC)!=X5_FRONTEND_CODE){
        show("Amoleo OS not loaded",result);
        return BROWSER();
    }
    STOP_READ();
    result=x5_handover();
    i=(unsigned)MOUNT();
    if(i){show("Card error",(int)i);return BROWSER();}
    if(result!=X5_LAUNCH) return BROWSER();
    for(i=0;i<sizeof(path)-1 && from[i];i++) path[i]=from[i];
    path[i]=0;
    result=SELECT(path);
    if(!result) result=START();
    show("Game did not start",result);
    return BROWSER();
}
