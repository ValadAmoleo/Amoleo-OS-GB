/* Shared by the stub in the stock menu and the front end it loads. */
#define X5_FRONTEND_ADDRESS 0x08400000
#define X5_FRONTEND_CODE    0x35584c53 /* "SLX5" in the ROM header */
#define X5_SNAP_EWRAM 0x08C00000
#define X5_SNAP_IWRAM 0x08C40000
#define X5_SNAP_VRAM  0x08C48000
#define X5_SNAP_PAL   0x08C60000
#define X5_SNAP_STATE 0x08C60400 /* sp, ime, ie, dispstat, waitcnt, dispcnt, bg0-3cnt */
#define X5_MAILBOX    0x08C61000 /* path[256] */
#define X5_LAUNCH  1
#define X5_BROWSER 2
