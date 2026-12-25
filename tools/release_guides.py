"""Shared wording for the cartridge installation guides."""
PROJECT = 'https://github.com/FrankieT19/slot-advance'
FOLDERS = {
    'omega': 'EZ-FLASH Omega',
    'omega-de': 'EZ-FLASH Omega DE',
    'everdrive-pro': 'EverDrive GBA Pro',
}

def guide(target, version):
    model = FOLDERS[target]
    if target == 'everdrive-pro':
        install = '''Keep the existing edgba folder on your card. Add the supplied files to it;
do not delete the folder or replace it with an empty one.

5. Safely eject the card from your computer, put it back into the EverDrive
   and turn on the GBA.
6. In the EverDrive's original file browser, open the top level of the card
   and select slot-advance-pro.efu. Choose Install Firmware and follow the
   on-screen instructions. If slot. advance is already installed, press
   Start and choose EverDrive menu to reach that file browser first.
7. Once the update has finished, restart the GBA. It will now open
   slot. advance automatically.

For future updates, copy all the supplied SD_CARD contents again before
installing slot-advance-pro.efu. The update needs both that file and
SLOTADV/FRONTEND.BIN.'''
        artwork = '''1. Connect your SD card to your computer and open slot. Cart Studio:
   https://studio.slot-cfw.fyi/
2. Select your SD card's top-level folder in Cart Studio. Let it scan your
   games, then choose the labels and cartridge colours you want.
3. Click Write to card and wait for it to finish. Leave the card connected;
   you do not need to eject it when Cart Studio tells you to.
4. Open Label Converter.exe from the extracted slot. advance download.
   Click Select SD card... and select the same top-level folder.
5. Click Convert labels and shells and wait for the Done message. The
   converter creates the cartridge artwork in SYSTEM/SLOT on your card.
6. Safely eject the card, put it back into the EverDrive and turn on the GBA.

Cart Studio supplies the labels and colours. Label Converter prepares
them for slot. advance on EverDrive; both steps are needed.
If Cart Studio downloads labels.zip instead of writing to the card,
extract it and copy its Labels folder to the top level of the card
before running Label Converter.'''
        saves = 'EverDrive saves remain in the edgba/gamedata folder.'
        options = '''Press B on a GBA game to open its game options, or to go back in menus.
Press Select on a game to add it to favourites or remove it from favourites.
You can change the font and turn game titles on or off in Settings.
To set the clock or change cartridge options, open Settings and choose
EverDrive menu, then use the original EverDrive settings.
GBA in-game shortcuts work in games supported by EverDrive's in-game menu.'''
        recovery = '''
RETURNING TO THE ORIGINAL EVERDRIVE FIRMWARE
1. Connect the card to your computer. In this download's RESTORE folder,
   find edgba-pro-fw-v26.1026.efu. Copy it to the top level of the card
   and rename the copy to restore.efu.
2. Safely eject the card and start the GBA. slot. advance will notice
   restore.efu and open the original EverDrive file browser.
3. Select restore.efu, choose Install Firmware and follow the instructions.
   Restart the GBA after the update has finished.
4. Remove restore.efu from the card after restoring the firmware.

If the cartridge cannot open either menu, use recovery.efu as the filename
in step 1 instead. Start the cartridge to run its firmware recovery, then
remove recovery.efu after recovery has finished.
The supplied original firmware is Krikzz's Pro v26.1026.
'''
    else:
        kernel = 'ezkernel.bin' if target == 'omega' else 'ezkernelnew.bin'
        install = f'''5. Safely eject the card from your computer, put it back into the {model}
   and turn on the GBA while holding R.
6. Follow the on-screen instructions to update the kernel. Keep the
   supplied filename, {kernel}, so the updater can find it.
7. Once the update has finished, restart the GBA to open slot. advance.'''
        if target == 'omega-de':
            install += '\n\nThis download is for the original Omega DE, Rev A / Rev B. It is not\ncompatible with the newer DE B / EZODE-B.'
        artwork = '''1. Connect your SD card to your computer and open slot. Cart Studio:
   https://studio.slot-cfw.fyi/
2. Select your SD card's top-level folder in Cart Studio. Let it scan your
   games, then choose the labels and cartridge colours you want.
3. Click Write to card and wait for it to finish. Cart Studio recognises
   the ezkernel.bin or ezkernelnew.bin file on your card and automatically
   creates the artwork in SYSTEM/SLOT. You do not need Label Converter.
4. Safely eject the card, put it back into your cartridge and turn on the GBA.

If Cart Studio offers Download for slot. advance instead, download and
extract the ZIP. Copy its contents to the top level of your card, adding
the files to the existing folders.

If Cart Studio only supplies ordinary labels, use the included converter
as a fallback. Make sure its Labels folder is on your card, then open
Label Converter.exe. Click Select SD card... and select the card's
top-level folder, then click Convert labels and shells. Wait for Done
before safely ejecting the card. You do not need to eject it between
using Cart Studio and running the converter.'''
        saves = 'EZ-FLASH saves remain in SYSTEM/SAVER: .sav for GBA and .esv for GB/GBC.'
        options = '''Press B on a GBA game to open its game options, or to go back in menus.
For GBA in-game shortcuts, In-game features must be Yes. This is the default.
You can change the font and turn game titles on or off in Settings.
To set the clock, open Settings and choose Set date and time. Choose
Cartridge settings to change the other EZ-FLASH hardware options.'''
        recovery = ''
    return f'''slot. advance {version} - {model}

INSTALLATION
1. Extract this ZIP on your computer and back up your SD card and saves.
2. Open the extracted SD_CARD folder. Copy everything inside it to the
   top level of your SD card, rather than copying the SD_CARD folder itself.
   The top level is the first folder you see when opening the card, such
   as D:\\ on Windows. Add files to existing folders when asked.
3. If you are updating, keep your existing saves and USERNAME.TXT. Replace
   the other supplied program files when asked.
4. Copy GBA games into Games/GBA, GB games into Games/GB, and GBC games
   into Games/GBC on the card. These folders are included in the download.
{install}

ADDING LABEL ARTWORK
{artwork}

CUSTOM BACKGROUNDS
1. Open the THEME_STUDIO folder in this download and run Theme Studio.exe.
2. Click Choose image and select your background. Keep image proportions
   centres and crops it; turn that option off to stretch it to fill the screen.
3. Choose a black, white or custom slot colour. Use the preview to check
   both cartridge styles and the Home and Settings screens.
4. Select your cartridge, click Select SD card... and choose the top level
   of your card. Click Save to SD card and wait for confirmation.
5. Safely eject the card and restart the GBA. Open Settings and change
   Appearance to Custom.

Install this version of slot. advance before using custom backgrounds.
Theme Studio saves SYSTEM/SLOT/THEME.BIN; it does not install firmware.
To change your background later, save a new theme and restart the GBA.

ADDING YOUR NAME
Open USERNAME.TXT at the top level of the card in a text editor. Enter your
name on the first line and save the file. slot. advance displays up to
10 characters in the footer. Leave the file empty if you do not want a name.

CONTROLS AND SETTINGS
Press Left or Right to choose a game, or hold either button to scroll.
Press L or R to change shelves. Press A to play and Start to open Settings.
In Settings, press Up or Down to choose an item and A to open or change it.
Press B to return to the previous menu.
{options}

Game options remembers In-game features and Save type for each GBA game.
Press A or Left/Right to change a choice and B to close. Changes save
immediately. Default follows In-game features in Settings. No turns them off
for that game (Clean boot on Omega, Safe boot on EverDrive).
Leave Save type on Auto unless a game needs a specific type.

While playing, press Start and Select together to open the in-game menu.
Hold Select for three seconds to return to the shelf with the eject animation.
To change these shortcuts, open Settings and choose In-game hotkeys.
GB/GBC borders are disabled by default. To hide the clock in slot. advance,
open Settings and set Show clock to Off. Settings also contains a Help page.

MOVING BETWEEN CARTRIDGES
Games and converted artwork use the same folders on all three versions.
{saves}
Copying games and artwork does not transfer saved progress. Follow the
manual save-transfer instructions if you are changing cartridge families:
{PROJECT}/blob/main/docs/MOVING_CARDS.md
{recovery}
Source code, credits and licences are available at:
{PROJECT}
'''
