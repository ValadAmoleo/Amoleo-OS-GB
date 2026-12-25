/* The way back from a game on the X5: shared by the front end, return.s and
   the hook that runs in the stock menu. */
#ifndef X5_HOOK_H
#define X5_HOOK_H
#include "../handover.h"

/* Console memory the stock menu leaves alone while it loads a game: its own
   code ends at 0x0200EE1C and its buffers start at 0x02026000. */
#define X5_HOOK_ADDRESS    0x02020000 /* the patcher, linked to run here */
#define X5_HOOK_NOTE       0x02022000 /* the note, for the patcher to pick up */
#define X5_HOOK_LIMIT      0x2000
/* In the stock menu: its last call, which starts the loaded game. */
#define X5_STOCK_LAUNCH_AT 0x020027f6
#define X5_STOCK_LAUNCH    0x020014c0

#define X5_NOTE            (X5_MAILBOX+0x100) /* after the path the stub reads */
#define X5_NOTE_RETURN     0x09FB0000 /* where a game leaves it on the way back */
#define X5_NOTE_MAGIC      0x52354c53 /* "SL5R" */
#define X5_NOTE_SIZE       288
#define X5_NO_HOLD         0x30 /* Left+Right, never both: reset off, menu on */
/* The stock menu's copy of the cartridge's configuration. A game runs with it,
   registers off and cartridge memory read-only; the menu turns both on. */
#define X5_STOCK_CFG       0x0300001c
#define X5_CFG_OPEN        5          /* registers on, memory writable */
/* What the in-game menu keeps aside: the screen it draws on, then registers. */
#define X5_SCREEN          0x12c00
#define X5_BACKUP          (X5_SCREEN+32)

#ifndef __ASSEMBLER__
typedef struct {
    unsigned magic,platform,check,key; /* key: the button to hold, as KEYINPUT bits */
    unsigned menu,background,panel,ink; /* menu: the buttons that open it; colours */
    char path[256];
} X5Note;
_Static_assert(sizeof(X5Note)==X5_NOTE_SIZE,"X5 note ABI");
static inline unsigned X5_NoteCheck(const X5Note *note)
{
    unsigned hash=2166136261u,i;
    hash=(hash^note->platform)*16777619u;
    hash=(hash^note->key)*16777619u;
    hash=(hash^note->menu)*16777619u;
    hash=(hash^note->background)*16777619u;
    hash=(hash^note->panel)*16777619u;
    hash=(hash^note->ink)*16777619u;
    for(i=0;i<sizeof(note->path);i++)hash=(hash^(unsigned char)note->path[i])*16777619u;
    return hash;
}
static inline unsigned X5_NoteValid(const X5Note *note)
{
    return note->magic==X5_NOTE_MAGIC && note->platform<3 &&
           note->key && note->key<=0x3ff &&
           (note->key==X5_NO_HOLD || !(note->key&(note->key-1))) && 
           note->menu<=0x3ff &&
           note->path[0] && !note->path[255] && note->check==X5_NoteCheck(note);
}
#endif
#endif
