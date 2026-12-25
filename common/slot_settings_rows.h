/* Every row a Settings menu can hold. A cartridge lists the ones it has, in
   order, in slot_setting_rows, with the matching names in slot_setting_labels. */
#ifndef SLOT_SETTINGS_ROWS_H
#define SLOT_SETTINGS_ROWS_H
/* Rows up to SET_TITLES are remembered settings; those after open something. */
enum { SET_APPEARANCE, SET_SKEUO, SET_ANIMATION, SET_WRAP, SET_SOUNDS, SET_BOOT, SET_RESET, SET_STATES,
       SET_SLEEP, SET_REMEMBER, SET_START, SET_CLOCK, SET_FONT, SET_TITLES,
       SET_DATE, SET_CARTRIDGE, SET_HOTKEYS, SET_EXIT, SET_HELP, SET_ABOUT };
/* The cartridge's own rows. */
static void Cart_SettingsOpen(unsigned row,unsigned down);
#endif
