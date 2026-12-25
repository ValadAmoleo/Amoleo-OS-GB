/* What a cartridge tells the shared front end. Each build includes its own
   platform/<cartridge>/cart.h before the front end; shared code asks about a
   feature, never which cartridge it is on.

   CART_DEFAULT_CHUNKY     the font a new settings file starts with
   CART_HAS_NOR            a game can be written to NOR (Mode B)
   CART_HAS_GAME_FEATURES  in-game features and save type, game by game
   CART_SAVE_IN_OPTIONS    the save type lives in our game options; 0: in the
                           kernel's own .mde file
   CART_HAS_INGAME_MENU    our hotkeys work inside a running game
   CART_HAS_HOLD_TOGGLE    "In-game reset" can be switched in the hotkeys menu
   CART_MISSING_FEATURES   sensors and motors a game cannot do without (red)
   CART_LACKING_FEATURES   ones it goes without (amber)
   CART_CUSTOM_THEME_BASE  cartridge memory for a custom background
   CART_RETURN_HEADER      how the shelf learns which game it has come back from
   CART_RETURN_HAS_PATH    ...and whether that includes the file's full path
   CART_FRONT_HEADER       the cartridge's code: Cart_Launch, Cart_BootNotes,
                           Cart_AboutExtra, its Settings rows and Cart_SettingsOpen
   CART_CONFIG_DIR         where SETTINGS.TXT lives
   CART_CACHE_BASE, _SLOTS cartridge memory for pictures, and how many
   CART_ART_AHEAD          pictures fetched around the selection (at most 9)
   CART_ART_STAGED         a picture is written to the cartridge in one go

   Behaviour the builds have always differed in, kept until someone decides:
   CART_HAS_TITLE_PLATE, CART_WARMS_BEHIND_SPLASH, CART_SAVES_SHELF_AT_ONCE,
   CART_B_CLEARS_NOTICE, CART_MENU_ARMS, CART_SETTINGS_TICK_CLOCK,
   CART_RELOADS_ART_ON_CLOSE, CART_PAGES_OPEN_ON_ANY, CART_EXIT_VALUE,
   CART_FOLDER_SPINS_TWICE, CART_SPINS_ON_FAVOURITES,
   CART_BLANKS_ON_UNFAVOURITE */
#ifndef SLOT_CART_CONTRACT_H
#define SLOT_CART_CONTRACT_H
#ifndef CART_MENU_ALL_SYSTEMS
#define CART_MENU_ALL_SYSTEMS 0 /* our own in-game hook, in every game */
#endif
#ifndef CART_HOTKEYS_WHERE
#define CART_HOTKEYS_WHERE "GBA games with in-game features, and GB/GBC games, where B resumes."
#endif
#if !defined(CART_DEFAULT_CHUNKY) || !defined(CART_HAS_NOR) || !defined(CART_HAS_GAME_FEATURES) || \
    !defined(CART_SAVE_IN_OPTIONS) || !defined(CART_HAS_INGAME_MENU) || !defined(CART_HAS_HOLD_TOGGLE) || \
    !defined(CART_MISSING_FEATURES) || !defined(CART_LACKING_FEATURES) || !defined(CART_CUSTOM_THEME_BASE)
#error "include this cartridge's cart.h before the front end"
#endif
#endif
