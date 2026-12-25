/* slot. advance on the EverDrive GBA Mini / X5: what this cartridge is.
   common/slot_cart.h says what each name means. */
#ifndef SLOT_CART_H
#define SLOT_CART_H
#define CART_DEFAULT_CHUNKY 1
#define CART_HAS_NOR 0
#define CART_HAS_GAME_FEATURES 0 /* the stock menu has no per-game features */
#define CART_SAVE_IN_OPTIONS 1
#define CART_HAS_INGAME_MENU 1 /* Resume and Return to shelf: see hook/ */
#define CART_MENU_ALL_SYSTEMS 1
#define CART_HOTKEYS_WHERE "In every game. B resumes."
#define CART_HAS_HOLD_TOGGLE 1
#define CART_MISSING_FEATURES (1u<<SLOT_MOTION | 1u<<SLOT_SOLAR)
#define CART_LACKING_FEATURES (1u<<SLOT_RUMBLE)
#define CART_CUSTOM_THEME_BASE 0x08740000u
#define CART_RETURN_HEADER "../platform/x5/return.h"
#define CART_FRONT_HEADER "../platform/x5/cart_front.h"
#define CART_CONFIG_DIR "/GBASYS/SLOT"
#define CART_CACHE_BASE 0x08680000
#define CART_CACHE_SLOTS 32
#define CART_ART_AHEAD 9
#define CART_ART_STAGED 1
#define CART_HAS_TITLE_PLATE 0
#define CART_WARMS_BEHIND_SPLASH 1
#define CART_RETURN_HAS_PATH 1
#define CART_SAVES_SHELF_AT_ONCE 1
#define CART_B_CLEARS_NOTICE 0
#define CART_MENU_ARMS 1
#define CART_SETTINGS_TICK_CLOCK 0
#define CART_RELOADS_ART_ON_CLOSE 0
#define CART_PAGES_OPEN_ON_ANY 0
#define CART_EXIT_VALUE ""
#define CART_FOLDER_SPINS_TWICE 1
#define CART_SPINS_ON_FAVOURITES 0
#define CART_BLANKS_ON_UNFAVOURITE 0
#endif
