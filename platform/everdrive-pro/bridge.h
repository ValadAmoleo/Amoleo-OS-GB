#ifndef SLOT_ED_BRIDGE_H
#define SLOT_ED_BRIDGE_H
#include <stdint.h>

#define SLOT_ED_PAYLOAD_ADDRESS 0x08400000u
#define SLOT_ED_PAYLOAD_FCI 0x04400000u
#define SLOT_ED_PAYLOAD_PATH "SLOTADV/FRONTEND.BIN"
#define SLOT_ED_MAILBOX_ADDRESS 0x08060000u
#define SLOT_ED_MAILBOX_FCI 0x04060000u
#define SLOT_ED_MAGIC 0x50544c53u
#define SLOT_ED_TEST_BUILD_ADDRESS 0x08061040u
#define SLOT_ED_TEST_BUILD_FCI 0x04061040u
#define SLOT_ED_TEST_BUILD_ID 0x49525135u
enum { SLOT_ED_IDLE, SLOT_ED_LAUNCH, SLOT_ED_BROWSER };
/* Native v26.1026 launch modes: 0 normal, 1 safe, 2 Mode-A, 3 Mode-B.
   Safe and Mode-B bypass the native in-game-menu installer. */
#define SLOT_ED_NATIVE_NORMAL 0u
#define SLOT_ED_NATIVE_SAFE 1u
#define SLOT_ED_GAME_ADDRESS 0x08061060u
#define SLOT_ED_GAME_FCI 0x04061060u
#include "slot_game_options.h"

typedef struct {
    uint32_t magic,action,platform,boot_mode;
    char path[256];
    uint32_t checksum;
} SlotEdMailbox;

static inline uint32_t SlotEd_Checksum(const SlotEdMailbox *mailbox)
{
    const unsigned char *bytes=(const unsigned char*)mailbox;
    uint32_t hash=2166136261u;
    unsigned i;
    for(i=0;i<sizeof(*mailbox)-4;i++)hash=(hash^bytes[i])*16777619u;
    return hash;
}

static inline unsigned SlotEd_Valid(const SlotEdMailbox *mailbox)
{
    unsigned i;
    if(mailbox->magic!=SLOT_ED_MAGIC || mailbox->action>SLOT_ED_BROWSER ||
       mailbox->platform>2 || !mailbox->path[0] || mailbox->path[255] ||
       mailbox->checksum!=SlotEd_Checksum(mailbox))return 0;
    for(i=0;mailbox->path[i];i++)if((unsigned char)mailbox->path[i]<32)return 0;
    return 1;
}
#endif
