/* The settings file, committed through a temporary with the last good copy
   kept as a backup. */
#ifndef SLOT_CONFIG_H
#define SLOT_CONFIG_H
static void Slot_ConfigSet(const char *name,unsigned value)
{
    if(!strcmp(name,"Skeuomorphic") && value<2)slot_skeuo=value;
    else if(!strcmp(name,"Theme") && value<4) slot_theme=value;
    else if(Slot_ConsoleSet(name,value)){}
    else if(!strcmp(name,"Animations") && value<2) slot_animations=value;
    else if(!strcmp(name,"Wrap") && value<2) slot_wrap=value;
    else if(!strcmp(name,"Sounds") && value<2) launcher_sounds_enabled=value;
    else if(!strcmp(name,"Remember") && value<2) slot_remember=value;
    else if(!strcmp(name,"Addons") && value<2) slot_addon=value;
    else if(!strcmp(name,"Reset") && value<2) gl_reset_on=value;
    else if(!strcmp(name,"States") && value<2) gl_rts_on=value;
    else if(!strcmp(name,"Sleep") && value<2) gl_sleep_on=value;
    else if(!strcmp(name,"Platform") && value<3) slot_last_platform=value;
    else if(!strcmp(name,"GBA") && value<MAX_files) slot_index[0]=value;
    else if(!strcmp(name,"GB") && value<MAX_files) slot_index[1]=value;
    else if(!strcmp(name,"GBC") && value<MAX_files) slot_index[2]=value;
    else if(!strcmp(name,"Clock") && value<2) slot_clock_visible=value;
    else if(!strcmp(name,"Start") && value<=SLOT_SHELF_COUNT) slot_start=value;
    else if(!strcmp(name,"StartFolder")) slot_start_folder=value;
    else if(!strcmp(name,"Shelf") && value<SLOT_SHELF_COUNT) slot_last_shelf=value;
    else if(!strcmp(name,"Favourite")) slot_index[SLOT_FAVOURITES]=value;
    else if(!strcmp(name,"Font") && value<2)slot_chunky_font=value;
    else if(!strcmp(name,"Titles") && value<2)slot_show_titles=value;
    else if(!strcmp(name,"ReturnKey"))slot_return_key=value;
    else if(!strcmp(name,"MenuKeys"))slot_menu_keys=value;
    else if(!strcmp(name,"GBAShelf") && value<SLOT_SHELVES)slot_shelf[0]=value;
    else if(!strcmp(name,"GBShelf") && value<SLOT_SHELVES)slot_shelf[1]=value;
    else if(!strcmp(name,"GBCShelf") && value<SLOT_SHELVES)slot_shelf[2]=value;
}
static const char *const slot_config_keys[]={"Theme","Animations","Wrap","Sounds","Remember","Addons","Reset","States","Sleep","Platform","GBA","GB","GBC","Skeuomorphic","Clock","ReturnKey","MenuKeys","Font","Titles","GBAShelf","GBShelf","GBCShelf","Shelf","Favourite","Start","StartFolder",
    "TimeTheme","GbaModel","DsModel","GbPlayer","Tints"};
enum { SLOT_CONFIG_KEY_COUNT=sizeof(slot_config_keys)/sizeof(*slot_config_keys),
       SLOT_CONFIG_RETURN_KEY=15,SLOT_CONFIG_MENU_KEYS=16,SLOT_CONFIG_SHELF=22,
       SLOT_CONFIG_REQUIRED_MASK=(1u<<14)-1 };
static int Slot_ConfigKey(const char *name)
{
    unsigned i; for(i=0;i<SLOT_CONFIG_KEY_COUNT;i++) if(!strcmp(name,slot_config_keys[i])) return (int)i;
    return -1;
}
static unsigned Slot_ReadConfigFile(const char *path)
{
    unsigned seen=0,ended=0,valid=1,value,pending[SLOT_CONFIG_KEY_COUNT],i,legacy,version;
    if(f_open(&gfile,path,FA_READ)!=FR_OK) return 0;
    if(!f_gets(slot_line,sizeof(slot_line),&gfile)) { f_close(&gfile); return 0; }
    slot_line[strcspn(slot_line,"\r\n")]=0;
    legacy=!strcmp(slot_line,"SlotOmega=1");
    version=legacy?1:!strcmp(slot_line,"SlotOmega=2")?2:!strcmp(slot_line,"SlotOmega=3")?3:0;
    if(!version) { f_close(&gfile); return 0; }
    /* Validate a complete snapshot before changing live settings. A truncated
       primary file cannot poison values restored from the previous snapshot. */
    while(f_gets(slot_line,sizeof(slot_line),&gfile)) {
        char *equals=strchr(slot_line,'='); int k;
        if(!equals || slot_line[0]=='#' || slot_line[0]==';') continue;
        *equals++=0; k=Slot_ConfigKey(slot_line);
        if(k>=0) {
            unsigned limit=Slot_ConsoleLimit(slot_line)?Slot_ConsoleLimit(slot_line):!strcmp(slot_line,"Start")?SLOT_SHELF_COUNT+1:!strcmp(slot_line,"StartFolder")?0x40000000u:!strcmp(slot_line,"Shelf")?SLOT_SHELF_COUNT:!strcmp(slot_line,"Favourite")?SLOT_FAVOURITE_CAPACITY:k==0?4:k==9?3:k>=10 && k<=12?MAX_files:k>=19?SLOT_SHELVES:2;
            if(!Slot_ParseNatural(equals,&value) ||
               (k==SLOT_CONFIG_RETURN_KEY?!Slot_SingleKey(value):
                k==SLOT_CONFIG_MENU_KEYS?!Slot_MenuKeysValid(value):value>=limit)) { valid=0; break; }
            seen|=1u<<k;pending[k]=value;
        } else if(!strcmp(slot_line,"End")) {
            if(!Slot_ParseNatural(equals,&value) || value!=1) valid=0;
            ended=1;
        }
    }
    /* Clock and hotkeys are optional in existing settings snapshots. */
    if(f_error(&gfile) || !ended || (seen&SLOT_CONFIG_REQUIRED_MASK)!=(version<3?8191:16383)) valid=0;
    if(f_close(&gfile)!=FR_OK) valid=0;
    if(valid) {
        slot_start=0;slot_start_folder=0;Slot_ConsoleDefaults();
        slot_clock_visible=1;slot_chunky_font=CART_DEFAULT_CHUNKY;slot_show_titles=0;
        slot_return_key=SLOT_DEFAULT_RETURN_KEY;slot_menu_keys=SLOT_DEFAULT_MENU_KEYS;
        slot_index[SLOT_FAVOURITES]=0;memset(slot_shelf,0,sizeof(slot_shelf));
        for(i=0;i<SLOT_CONFIG_KEY_COUNT;i++)if(seen&(1u<<i))Slot_ConfigSet(slot_config_keys[i],pending[i]);
        if(!(seen&(1u<<SLOT_CONFIG_SHELF)))slot_last_shelf=slot_last_platform;
        if(version<3){slot_skeuo=1;slot_config_dirty=1;}
        if(legacy){slot_addon=1;gl_reset_on=1;slot_config_dirty=1;}
    }
    return valid;
}
static void Slot_ReadConfig(void)
{
    if(!Slot_ReadConfigFile(SLOT_CONFIG)) Slot_ReadConfigFile(SLOT_CONFIG_BAK);
    slot_platform=slot_remember?slot_last_shelf:0;
    if(!slot_remember) {
        memset(slot_index,0,sizeof(slot_index));
        /* A return that carries only a name needs the folder it was in. */
        if(CART_RETURN_HAS_PATH || !slot_return_pending) memset(slot_shelf,0,sizeof(slot_shelf));
    }
}
static unsigned Slot_SaveConfig(void)
{
    unsigned length; UINT written; FRESULT result;char console[80];
    if(!slot_config_dirty) return 1;
    f_mkdir("/SYSTEM"); f_mkdir(SLOT_DIR);
    length=snprintf(slot_line,sizeof(slot_line),
        "SlotOmega=3\nTheme=%u\nAnimations=%u\nWrap=%u\nSounds=%u\nRemember=%u\nAddons=%u\nReset=%u\nStates=%u\nSleep=%u\nPlatform=%u\nGBA=%u\nGB=%u\nGBC=%u\nSkeuomorphic=%u\nClock=%u\nReturnKey=%u\nMenuKeys=%u\nFont=%u\nTitles=%u\nGBAShelf=%u\nGBShelf=%u\nGBCShelf=%u\nShelf=%u\nFavourite=%u\nStart=%u\nStartFolder=%u\n%sEnd=1\n",
        slot_theme,slot_animations,slot_wrap,launcher_sounds_enabled,slot_remember,slot_addon,
        gl_reset_on,gl_rts_on,gl_sleep_on,slot_platform==SLOT_FAVOURITES?slot_last_platform:slot_platform,slot_index[0],slot_index[1],slot_index[2],slot_skeuo,slot_clock_visible,
        slot_return_key,slot_menu_keys,slot_chunky_font,slot_show_titles,slot_shelf[0],slot_shelf[1],slot_shelf[2],
        slot_platform,slot_index[SLOT_FAVOURITES],slot_start,slot_start_folder,Slot_ConsoleConfig(console,sizeof(console)));
    if(length>=sizeof(slot_line) || f_open(&gfile,SLOT_CONFIG_TMP,FA_CREATE_ALWAYS|FA_WRITE)!=FR_OK) return 0;
    result=f_write(&gfile,slot_line,length,&written);
    if(f_close(&gfile)!=FR_OK || result!=FR_OK || written!=length) return 0;
    if(!Slot_CommitSnapshot(SLOT_CONFIG,SLOT_CONFIG_TMP,SLOT_CONFIG_BAK))return 0;
    slot_config_dirty=0; return 1;
}
#endif
