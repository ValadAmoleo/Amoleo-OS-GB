static void omega_font_title_tests(void)
{
    unsigned i,x,y,changed;uint16_t *before=malloc(240*160*2);
    slot_chunky_font=0;slot_show_titles=0;
    /* Main Settings: up seven reaches Font, up six reaches Show titles. */
    events(KEY_UP,KEY_UP,KEY_UP,KEY_UP,KEY_UP);mock_keys[5]=KEY_UP;mock_keys[6]=KEY_UP;
    mock_keys[7]=KEY_A;mock_keys[8]=KEY_B;Slot_SettingsMenu();CHECK(slot_chunky_font==1);
    slot_chunky_font=0;Slot_ReadConfig();CHECK(slot_chunky_font==1);
    events(KEY_UP,KEY_UP,KEY_UP,KEY_UP,KEY_UP);mock_keys[5]=KEY_UP;
    mock_keys[6]=KEY_A;mock_keys[7]=KEY_B;Slot_SettingsMenu();CHECK(slot_show_titles==1);
    slot_show_titles=0;Slot_ReadConfig();CHECK(slot_show_titles==1);
    memset(slot_frame,0,240*160*2);Slot_Text("A",5,5,0x1234);
    for(y=0;y<8;y++)for(x=0;x<8;x++)CHECK(slot_frame[(7+y)*240+5+x]==((slot_unscii['A'-32][y]&(128>>x))?0x1234:0));
    CHECK(Slot_TextWidth("Testing")==56);slot_chunky_font=0;CHECK(Slot_TextWidth("Testing")==42);
    slot_platform=0;slot_index[0]=0;slot_count=1;
    Launcher_StoreFileRecord(0,"A long game title that will need truncation at either font width.gba",1);Slot_ReadTitle();
    for(i=0;i<2;i++){
        slot_chunky_font=i;slot_show_titles=0;slot_partial_motion=0;Slot_ResetCache();Slot_FillCache();
        Slot_DrawShelf(0,0,0,0);memcpy(before,slot_frame,240*160*2);slot_show_titles=1;
        Slot_DrawShelf(0,0,0,0);changed=0;
        for(y=0;y<160;y++)for(x=0;x<240;x++)if(before[y*240+x]!=slot_frame[y*240+x]){CHECK(y>=128 && y<141);changed++;}
        CHECK(changed>10 && slot_redraw_bottom>=141);
        strcpy(slot_title,"Changed title");slot_partial_motion=1;Slot_DrawShelf(0,0,0,0);memcpy(before,slot_frame,240*160*2);
        slot_partial_motion=0;Slot_DrawShelf(0,0,0,0);CHECK(!memcmp(before,slot_frame,240*160*2));
    }
    /* Exercise the actual Help renderer with every rebindable key pair.
       Observe untruncated text bounds rather than merely nonzero pixels. */
    check_text_bounds=1;
    for(i=0;i<2;i++){
        slot_chunky_font=i;Slot_Help(0,KEY_SELECT,KEY_START|KEY_SELECT);
        for(x=0;x<10;x++)for(y=0;y<10;y++)if(x!=y)
            Slot_Help(1,1u<<x,(1u<<x)|(1u<<y));
    }
    for(i=0;i<2;i++){
        unsigned colour;slot_chunky_font=i;
        events(0,0,0,0,0);for(x=0;x<18;x++)mock_keys[x]=KEY_DOWN;mock_keys[18]=KEY_B;
        Slot_SettingsMenu();
        events(0,KEY_B,0,0,0);Slot_HotkeysMenu();
        events(0,KEY_DOWN,KEY_DOWN,KEY_DOWN,KEY_DOWN);mock_keys[5]=KEY_DOWN;mock_keys[6]=KEY_B;Slot_ClockMenu();
        events(0,KEY_DOWN,KEY_DOWN,KEY_DOWN,KEY_DOWN);mock_keys[5]=KEY_DOWN;mock_keys[6]=KEY_B;Slot_CartridgeSettings();
        for(colour=0;colour<8;colour++){
            gl_Breathing_R=gl_SD_R=colour>>2;gl_Breathing_G=gl_SD_G=(colour>>1)&1;gl_Breathing_B=gl_SD_B=colour&1;
            events(0,KEY_DOWN,KEY_DOWN,KEY_B,0);Slot_EditLedSettings();
        }
    }
    check_text_bounds=0;
    slot_chunky_font=slot_show_titles=0;slot_count=0;Slot_ResetCache();free(before);
}
