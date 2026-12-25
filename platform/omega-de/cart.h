/* slot. advance on the EZ-Flash Omega and Omega DE: what this cartridge is.
   common/slot_cart.h says what each name means. */
#ifndef SLOT_CART_H
#define SLOT_CART_H
#define CART_DEFAULT_CHUNKY 0
#define CART_HAS_NOR 1
#define CART_HAS_GAME_FEATURES 1
#define CART_SAVE_IN_OPTIONS 0
#define CART_HAS_INGAME_MENU 1
#define CART_HAS_HOLD_TOGGLE 1
#define CART_MISSING_FEATURES (1u<<SLOT_MOTION | 1u<<SLOT_SOLAR)
#define CART_LACKING_FEATURES 0u
#define CART_CUSTOM_THEME_BASE 0x08FB0000u
#define CART_RETURN_HEADER "slot_return_io.h"
#define CART_FRONT_HEADER "../platform/omega-de/cart_front.h"
#define CART_CONFIG_DIR "/SYSTEM/SLOT"
#define CART_CACHE_BASE 0x08FD0000
#define CART_CACHE_SLOTS 5
#define CART_ART_AHEAD 5
#define CART_ART_STAGED 0
#define CART_HAS_TITLE_PLATE 1
#define CART_WARMS_BEHIND_SPLASH 0
#define CART_RETURN_HAS_PATH 0
#define CART_SAVES_SHELF_AT_ONCE 0
#define CART_B_CLEARS_NOTICE 1
#define CART_MENU_ARMS 0
#define CART_SETTINGS_TICK_CLOCK 1
#define CART_RELOADS_ART_ON_CLOSE 1
#define CART_PAGES_OPEN_ON_ANY 1
#define CART_EXIT_VALUE ""
#define CART_FOLDER_SPINS_TWICE 0
#define SLOT_FAVOURITE_BASE 0x08900000 /* PSRAM; rebuilt after every launch */
#define CART_SPINS_ON_FAVOURITES 1
#define CART_BLANKS_ON_UNFAVOURITE 1
#endif
