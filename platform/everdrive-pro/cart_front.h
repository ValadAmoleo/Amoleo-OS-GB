/* The GBA Pro's share of the front end: launching, its Settings rows and the
   in-game hotkeys. */
#ifndef SLOT_CART_FRONT_H
#define SLOT_CART_FRONT_H
#include "../../common/slot_settings_rows.h"
#include "../../common/slot_hotkeys_menu.h"
#include "launch.h"
static void Cart_BootNotes(void){}
static void Cart_AboutExtra(void)
{
#ifdef SLOT_ED_TEST_BUILD
    Slot_Centred(slot_ed_running_firmware_test==SLOT_ED_TEST_BUILD_ID?
        "IRQ test 5: firmware OK":"IRQ test 5: FW mismatch",128,slot_theme==2?0x1084:0x7fff);
#endif
}
static const char *const slot_setting_labels[]={"Appearance","Skeuomorphic","Animation","Wrap carousel",
    "UI sounds","In-game features","Remember shelf","Start shelf","Show clock","Font","Show titles","In-game hotkeys","EverDrive menu","Help","About"};
static const unsigned char slot_setting_rows[]={SET_APPEARANCE,SET_SKEUO,SET_ANIMATION,SET_WRAP,
    SET_SOUNDS,SET_BOOT,SET_REMEMBER,SET_START,SET_CLOCK,SET_FONT,SET_TITLES,SET_HOTKEYS,SET_EXIT,SET_HELP,SET_ABOUT};
static void SlotEd_HotkeysMenu(void)
{
    Slot_HotkeysPage();
}
static void Cart_SettingsOpen(unsigned row,unsigned down)
{
    if(!(down&KEY_A))return;
    if(row==SET_HOTKEYS)SlotEd_HotkeysMenu();
    else if(row==SET_EXIT)SlotEd_NativeMenu();
}
#endif
