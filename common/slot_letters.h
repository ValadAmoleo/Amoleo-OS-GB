/* B held for a second on a shelf: the letters it has games for slide in from
   the left. A goes to the first game with the chosen letter; B closes the list
   and stays on the same game. */
#define SLOT_LETTER_MAX 27 /* A to Z, and # for everything else */
#define SLOT_LETTER_ROWS 14
#define SLOT_LETTER_STEP 11
#define SLOT_LETTER_CELL 28
#define SLOT_LETTER_FRAMES 8
/* The letters in the order the shelf has them, and the first game of each. */
static unsigned Slot_ListLetters(char *letters,uint16_t *starts)
{
    unsigned i,count=0,seen=0;
    for(i=0;i<slot_count;i++) {
        unsigned letter=Slot_Initial(i),bit=1u<<(letter=='#'?0:letter-'A'+1);
        if(seen&bit)continue;
        seen|=bit;letters[count]=letter;starts[count++]=i;
    }
    return count;
}
static unsigned Slot_LetterRows(unsigned count){return count>SLOT_LETTER_ROWS?(count+1)/2:count;}
static int Slot_LetterWidth(unsigned count){return 8+SLOT_LETTER_CELL*(count>SLOT_LETTER_ROWS?2:1);}
static void Slot_DrawLetters(const char *letters,unsigned count,unsigned selected)
{
    unsigned i,rows=Slot_LetterRows(count);int width=Slot_LetterWidth(count),top=(160-(int)rows*SLOT_LETTER_STEP)/2;
    Slot_Rect(0,0,width,160,Slot_PanelGround());
    Slot_Rect(width-1,0,1,160,Slot_SelectionGround());
    for(i=0;i<count;i++) {
        char text[2]={letters[i],0};int x=3+(int)(i/rows)*SLOT_LETTER_CELL,y=top+(int)(i%rows)*SLOT_LETTER_STEP;
        if(i==selected)Slot_Rect(x,y,SLOT_LETTER_CELL,12,Slot_SelectionGround());
        Slot_Text(text,x+(SLOT_LETTER_CELL-(int)Slot_TextWidth(text))/2,y,i==selected?Slot_SelectionInk():Slot_PanelInk());
    }
}
/* The panel as far in as `edge`; the shelf beside it is on the screen already. */
static void Slot_ShowLetters(int width,int edge)
{
    int y;
    VBlankIntrWait();UIAudio_Update();
    for(y=0;y<160;y++)dmaCopy(slot_frame+y*240+width-edge,VideoBuffer+y*240,edge*2);
}
/* slot_frame has the shelf without the panel: uncover it as the panel leaves. */
static void Slot_HideLetters(int width)
{
    int y,step,edge=width;
    for(step=SLOT_LETTER_FRAMES-1;step>=0;step--) {
        int next=slot_animations?width*step/SLOT_LETTER_FRAMES:0;
        VBlankIntrWait();UIAudio_Update();
        for(y=0;y<160;y++) {
            volatile uint16_t *row=(volatile uint16_t*)VideoBuffer+y*240;int x;
            for(x=0;x<next;x++)row[x]=row[x+edge-next];
            dmaCopy(slot_frame+y*240+next,VideoBuffer+y*240+next,((step==SLOT_LETTER_FRAMES-1?240:edge)-next)*2);
        }
        edge=next;
        if(!edge)break;
    }
}
static void Slot_LetterMenu(void)
{
    char letters[SLOT_LETTER_MAX];uint16_t starts[SLOT_LETTER_MAX];
    unsigned index=slot_index[slot_platform],count,rows,selected=0,dirty=0,armed=0,step;int width;
    count=Slot_ListLetters(letters,starts);
    if(!count)return;
    Slot_CancelArt();Slot_ClearNav();
    index=slot_index[slot_platform]; /* where a slide under way was going */
    while(selected<count && letters[selected]!=(char)Slot_Initial(index))selected++;
    rows=Slot_LetterRows(count);width=Slot_LetterWidth(count);
    UIAudio_PlaySfx(UI_SFX_MOVE);
    Slot_DrawShelf(index,0,0,0);
    slot_redraw_top=0;slot_redraw_bottom=160;Slot_Present();
    Slot_DrawLetters(letters,count,selected);
    for(step=slot_animations?1:SLOT_LETTER_FRAMES;step<=SLOT_LETTER_FRAMES;step++)
        Slot_ShowLetters(width,width*(int)step/SLOT_LETTER_FRAMES);
    while(1) {
        unsigned down,repeat;
        if(dirty){Slot_DrawLetters(letters,count,selected);Slot_ShowLetters(width,width);dirty=0;}
        else {VBlankIntrWait();UIAudio_Update();}
        scanKeys();down=keysDown();repeat=down|keysDownRepeat();
        if(!armed){if(!keysHeld())armed=1;continue;} /* B is still held from opening this */
        if(down&KEY_B){UIAudio_PlayBack();break;}
        if(down&KEY_A) {
            if(index!=starts[selected]) {
                slot_index[slot_platform]=index=starts[selected];slot_config_dirty=1;
                Slot_ReadTitle();Slot_ResetCache();Slot_FillCache();
            }
            UIAudio_PlaySfx(UI_SFX_MOVE);break;
        }
        if(repeat&(KEY_UP|KEY_DOWN))selected=(selected+(repeat&KEY_UP?count-1:1))%count;
        else if(down&(KEY_LEFT|KEY_RIGHT) && count>rows) {
            selected=selected<rows?selected+rows:selected-rows;
            if(selected>=count)selected=count-1;
        } else continue;
        dirty=1;UIAudio_PlaySfx(UI_SFX_MOVE);
    }
    slot_title_start=slot_vblanks;
    Slot_DrawShelf(index,0,0,0);
    Slot_HideLetters(width);
}
