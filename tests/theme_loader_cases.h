/* Shared integration cases: actual filesystem loader, bounded IO and drawing. */
static void custom_theme_tests(void)
{
    unsigned char *file=calloc(1,SLOT_CUSTOM_HEADER+SLOT_CUSTOM_BYTES);unsigned i,style,platform,font;
    uint16_t *reference=malloc(240*160*2);uint32_t crc;
    memcpy(file,"SLTTHM1\0",8);file[8]=240;file[10]=160;
    file[12]=SLOT_CUSTOM_BYTES&255;file[13]=(SLOT_CUSTOM_BYTES>>8)&255;file[14]=(SLOT_CUSTOM_BYTES>>16)&255;
    for(i=0;i<8;i++){file[16+i*2]=0x42;file[17+i*2]=0x21;}
    for(i=0;i<SLOT_CUSTOM_PIXELS;i++){
        unsigned c=(i*7)&0x7fff;file[40+i*2]=c;file[41+i*2]=c>>8;
    }
    crc=Slot_CustomCRC(Slot_CustomCRC(0xffffffffu,file,32),file+40,SLOT_CUSTOM_BYTES)^0xffffffffu;
    for(i=0;i<4;i++)file[32+i]=(crc>>(i*8))&255;
    f_unlink("/SYSTEM/SLOT/THEME.BIN");slot_theme=3;Slot_ReadCustomTheme();
    CHECK(!slot_custom_ready && slot_theme==0 && Slot_ThemeCount()==4);
    put_file("/SYSTEM/SLOT/THEME.BIN",file,SLOT_CUSTOM_HEADER+SLOT_CUSTOM_BYTES);
    slot_theme=3;io_max_read=0;Slot_ReadCustomTheme();
    CHECK(slot_custom_ready && Slot_CustomActive() && Slot_ThemeCount()==5);
    CHECK(io_max_read==4096);
    CHECK(!memcmp((void*)SLOT_CUSTOM_BASE,file+40,SLOT_CUSTOM_BYTES));
    /* Custom body ink supplies the same contrast decision to the spinner. */
    slot_custom_colours[SLOT_CT_INK]=0x7fff;CHECK(Slot_LoadingDark());
    slot_custom_colours[SLOT_CT_INK]=0;CHECK(!Slot_LoadingDark());
    slot_theme=0;CHECK(Slot_LoadingDark());slot_theme=1;CHECK(Slot_LoadingDark());
    slot_theme=2;CHECK(!Slot_LoadingDark());slot_theme=3;
    slot_custom_colours[SLOT_CT_INK]=0x2142;
    Slot_CycleTheme(1);CHECK(slot_theme==1);Slot_CycleTheme(-1);CHECK(slot_theme==3);
    /* Dark, Light, Time of day, Wood, Custom. */
    slot_theme=2;Slot_CycleTheme(1);CHECK(slot_time_theme);
    Slot_ApplyTimeTheme("07:00");CHECK(slot_theme==2);Slot_ApplyTimeTheme("18:59");CHECK(slot_theme==2);
    Slot_ApplyTimeTheme("19:00");CHECK(slot_theme==1);Slot_ApplyTimeTheme("06:59");CHECK(slot_theme==1);
    Slot_ApplyTimeTheme("--:--");CHECK(slot_theme==1);Slot_CycleTheme(1);CHECK(!slot_time_theme && slot_theme==0);
    Slot_ApplyTimeTheme("12:00");CHECK(slot_theme==0);
    /* The DS is found from its BIOS; other consoles are chosen. */
    slot_ds_known=0;slot_bios_sum=0xbaae1880;slot_ds_model=1;CHECK(Slot_Console()==5);
    slot_ds_known=0;slot_bios_sum=0xbaae187f;slot_gba_model=2;CHECK(Slot_Console()==2);
    slot_gb_player=1;CHECK(Slot_Console()==SLOT_CONSOLE_PLAYER);slot_gb_player=0;slot_gba_model=0;
    Slot_CycleTint(3,1);Slot_CycleTint(3,1);CHECK(Slot_Tint(3)==0);
    Slot_CycleTint(1,-1);CHECK(Slot_Tint(1)==3 && Slot_Tint(0)==0);
    slot_theme=2;slot_config_dirty=1;CHECK(Slot_SaveConfig());slot_tints=0;Slot_ReadConfig();CHECK(Slot_Tint(1)==3);
    slot_tints=0;slot_theme=3;
    slot_chunky_font=1;slot_show_titles=1;slot_config_dirty=1;CHECK(Slot_SaveConfig());
    slot_chunky_font=slot_show_titles=0;slot_theme=0;Slot_ReadConfig();
    CHECK(slot_theme==3 && slot_chunky_font==1 && slot_show_titles==1);
    /* No card reads while drawing custom frames, even with partial updates. */
    io_read_calls=0;
    for(platform=0;platform<3;platform++)for(style=0;style<2;style++)for(font=0;font<2;font++){
        const uint16_t *sources[5]={0};slot_platform=platform;slot_skeuo=style;slot_chunky_font=font;
        sources[1]=sources[2]=sources[3]=Slot_Fallback(platform);Slot_InvalidateFast();
        slot_partial_motion=0;
#ifdef SLOT_EVERDRIVE_PRO
        {unsigned kinds[5]={platform,platform,platform,platform,platform};Slot_DrawShelfCarts(sources,kinds,0,0);}
#else
        Slot_DrawShelfCarts(sources,0,0,0);
#endif
        Slot_Chrome(3,1,0,0,0);
        slot_partial_motion=1;
#ifdef SLOT_EVERDRIVE_PRO
        {unsigned kinds[5]={platform,platform,platform,platform,platform};Slot_DrawShelfCarts(sources,kinds,64,0);}
#else
        Slot_DrawShelfCarts(sources,0,64,0);
#endif
        Slot_Chrome(3,1,0,0,0);memcpy(reference,slot_frame,240*160*2);
        slot_partial_motion=0;
#ifdef SLOT_EVERDRIVE_PRO
        {unsigned kinds[5]={platform,platform,platform,platform,platform};Slot_DrawShelfCarts(sources,kinds,64,0);}
#else
        Slot_DrawShelfCarts(sources,0,64,0);
#endif
        Slot_Chrome(3,1,0,0,0);CHECK(!memcmp(reference,slot_frame,240*160*2));
    }
    CHECK(!io_read_calls);
    io_fail_read=1;slot_theme=3;Slot_ReadCustomTheme();io_fail_read=0;CHECK(!slot_custom_ready && slot_theme==0);
    put_file("/SYSTEM/SLOT/THEME.BIN",file,100);slot_theme=3;Slot_ReadCustomTheme();CHECK(!slot_custom_ready && slot_theme==0);
    file[40]^=1;put_file("/SYSTEM/SLOT/THEME.BIN",file,SLOT_CUSTOM_HEADER+SLOT_CUSTOM_BYTES);
    slot_theme=3;Slot_ReadCustomTheme();CHECK(!slot_custom_ready && slot_theme==0);file[40]^=1;
    file[16]^=1;put_file("/SYSTEM/SLOT/THEME.BIN",file,SLOT_CUSTOM_HEADER+SLOT_CUSTOM_BYTES);
    slot_theme=3;Slot_ReadCustomTheme();CHECK(!slot_custom_ready && slot_theme==0);file[16]^=1;
    file[6]='9';put_file("/SYSTEM/SLOT/THEME.BIN",file,SLOT_CUSTOM_HEADER+SLOT_CUSTOM_BYTES);
    slot_theme=3;Slot_ReadCustomTheme();CHECK(!slot_custom_ready && slot_theme==0);
    f_unlink("/SYSTEM/SLOT/THEME.BIN");slot_theme=0;slot_custom_ready=0;slot_chunky_font=0;slot_show_titles=0;
    free(file);free(reference);
}
