/* The X5's share of the front end. The in-game hook is in hook/. */
#ifndef SLOT_CART_FRONT_H
#define SLOT_CART_FRONT_H
#include "../../common/slot_settings_rows.h"
#include "../../common/slot_hotkeys_menu.h"
#include "../everdrive-pro/launch.h"
#include "../../common/slot_clock_menu.h"
static void Cart_BootNotes(void){}
static void Cart_AboutExtra(void){}
static const char *const slot_setting_labels[]={"Appearance","Skeuomorphic","Animation","Wrap carousel",
    "UI sounds","In-game features","Remember shelf","Start shelf","Show clock","Font","Show titles",
    "In-game hotkeys","Set date and time","Exit to EverDrive menu","Help","About"};
static const unsigned char slot_setting_rows[]={SET_APPEARANCE,SET_SKEUO,SET_ANIMATION,SET_WRAP,
    SET_SOUNDS,SET_BOOT,SET_REMEMBER,SET_START,SET_CLOCK,SET_FONT,SET_TITLES,SET_HOTKEYS,SET_DATE,SET_EXIT,SET_HELP,SET_ABOUT};
static void SlotX5_HotkeysMenu(void)
{
    Slot_HotkeysPage();
}
static void Cart_SettingsOpen(unsigned row,unsigned down)
{
    if(!(down&KEY_A))return;
    if(row==SET_HOTKEYS)SlotX5_HotkeysMenu();
    else if(row==SET_DATE)Slot_ClockMenu();
    else if(row==SET_EXIT)SlotEd_NativeMenu();
}
#endif
