; What box.asm needs before it can draw: its picture, tables, and what stays in video memory. In the part of the program behind
; pan.asm, as box.asm has no room, and gone by the time that draws: its picture comes over it.
box:                            ; from view.asm, the first time
    .a16
    .i16
    stz STARTED
box_again:                      ; and after a side up close
    .a16
    .i16
    sep #$20
    lda #$80
    sta $2100
    stz $420c
    lda #1
    sta $4200
    rep #$20
    lda #BOX_PICTURE
    jsr view_fetch
    .a16
    lda.l $7f0080
    and #$00ff
    bne box_there
    stz.b w_box
    jmp view_load
box_there:
    lda #1
    sta.b w_box
    ldx #14
box_info:
    lda.l $7f0080,x
    sta INFO,x
    dex
    dex
    bpl box_info
    lda #B_PAGE
    tcd
    jsr box_video
    .a16
    ldx #950
box_colours:
    lda.l $7f0090,x
    sta.l SOURCES,x
    dex
    dex
    bpl box_colours
    lda #1
    sta.b t_0
box_block:                      ; 20 columns of the two pictures. What is to be where the shelf's program is waits elsewhere
    lda #$1e00
    tcd
    lda B_PAGE+t_0
    ora #$5800
    jsr view_fetch
    .a16
    lda #B_PAGE
    tcd
    lda.b t_0
    dec
    ldx #$4000
    cmp #8
    bcc box_front
    ldx #$6000
box_front:
    stx.b t_1
    and #7
    asl
    asl
    sta.b t_2
    asl
    asl
    adc.b t_2                   ; 20 a block
    xba
    adc.b t_1
    sta.b t_1
    lda #20
    sta.b t_2
    ldx #$0080
box_column:
    ldy.b t_1
    lda.b t_0
    cmp #9
    lda #223
    phb
    bcc to_7f
    cpy #$8000
    bcc to_7e
    cpy #$c000
    bcs to_7e
    cpy #$a000
    bcs to_7f_later
    pha
    tya
    sec
    sbc #$4000
    tay
    pla
to_7e:
    mvn $7f,$7e
    bra box_copied
to_7f_later:
    pha
    tya
    sec
    sbc #$8000
    tay
    pla
to_7f:
    mvn $7f,$7f
box_copied:
    plb
    lda.b t_1
    clc
    adc #$0100
    sta.b t_1
    dec.b t_2
    bne box_column
    inc.b t_0
    lda.b t_0
    cmp #17
    bne box_block
    jsr box_tables
    .a16
    jmp box_ready

; ---- at the start
box_video:                      ; the picture's registers and what stays in video memory. The first block is at 7f:0000
    .a16
    sep #$20
    ldx #0
box_wipe:
    stz $2101,x
    stz $2101,x
    inx
    cpx #$33
    bne box_wipe
    lda #1                      ; sprites from 2000 and 3000
    sta $2101
    lda #$7c
    sta $2107
    lda #4
    sta $210b
    lda #$80                    ; nothing outside mode 7's picture
    sta $211a
    lda #$11
    sta $212c
    lda #$80
    sta $2115
    ldx #0
    stx ZERO_W
    stx $2116
    ldx #$1809
    stx $4300
    ldx #ZERO_W
    stx $4302
    stz $4304
    ldx #0
    stx $4305
    lda #1
    sta $420b
    stz $2115                   ; mode 7's map: empty, but for 11 by 11, which count down and then across
    ldx #0
    stx $2116
    ldx #$4000
    lda #B_BLANK
map_empty:
    sta $2118
    dex
    bne map_empty
    ldy #0
map_row:
    rep #$20
    tya
    xba
    lsr                         ; 128 a row
    sta $2116
    sep #$20
    tya
    asl
    asl
    asl
    sta B_PAGE+t_0
    tya
    asl
    clc
    adc B_PAGE+t_0
    sta B_PAGE+t_0
    tya
    clc
    adc B_PAGE+t_0              ; 11 a row
    ldx #11
map_tile:
    sta $2118
    inc
    dex
    bne map_tile
    iny
    cpy #11
    bne map_row
    lda #$80                    ; the name
    sta $2115
    ldx #$3cc0
    stx $2116
    ldx #$1801
    stx $4300
    ldx #$0448                  ; 128 and 968
    stx $4302
    lda #$7f
    sta $4304
    ldx #1664
    stx $4305
    lda #1
    sta $420b
    ldx #0
    stx $2102
    ldy #0
name_sprite:
    tya
    cmp #26
    bcc name_above
    sbc #26
name_above:
    asl
    asl
    asl
    adc #24
    sta $2104
    lda #199
    cpy #26
    bcc name_first
    lda #207
name_first:
    sta $2104
    tya
    clc
    adc #204
    sta $2104
    lda #$3f                    ; the last palette, in front, and the second 256 tiles
    sta $2104
    iny
    cpy #52
    bne name_sprite
    lda #240
no_sprites:
    sta $2104
    sta $2104
    stz $2104
    stz $2104
    iny
    cpy #128
    bne no_sprites
    ldy #32
no_more_bits:
    stz $2104
    dey
    bne no_more_bits
    rep #$20
    ldx #510
    lda #0
no_colours:
    sta COLOURS,x
    dex
    dex
    bpl no_colours
    sep #$20
    lda #241
    sta $2121
    lda #$ff
    sta $2122
    lda #$7f
    sta $2122
    rep #$20
    rts

box_tables:
    .a16
    ldx #256
sines_kept:
    lda.l sines,x
    sta SINES,x
    dex
    dex
    bpl sines_kept
    ldx #$8000                  ; a 0 in the console's own ROM, for `clear`
find_zero:
    inx
    lda.l $000000,x
    and #$00ff
    bne find_zero
    stx.b b_zero
    lda #160
    sta.b t_1
    ldy #0
recips:                         ; 2^23 over each
    stz.b v_0
    lda #$0080
    sta.b v_2
    phy
    jsr divide
    .a16
    ply
    lda.b v_0
    sta RECIP,y
    iny
    iny
    inc.b t_1
    lda.b t_1
    cmp #641
    bne recips
    ldx #0                      ; the rows' program
    ldy #0
    lda #ROWCODE
row_program:
    sta ROWADDR,y
    tax
    clc
    adc #7
    pha
    lda #$00b9
    sta.l $7e0000,x
    lda #$9f00
    sta.l $7e0002,x
    tya
    lsr
    pha
    and #7
    sta.b t_0
    pla
    and #$00f8
    asl
    asl
    asl
    ora.b t_0
    ora #$e000
    sta.l $7e0004,x
    lda #$b97f                  ; and the next one's first
    sta.l $7e0006,x
    pla
    iny
    iny
    cpy #402
    bne row_program
    ldx #0                      ; each bit in a byte of its own
spread:
    txa
    lsr
    pha
    jsr spread_two
    .a16
    sta.l SPREAD,x
    pla
    lsr
    lsr
    pha
    jsr spread_two
    .a16
    sta.l SPREAD+512,x
    pla
    lsr
    lsr
    pha
    jsr spread_two
    .a16
    sta.l SPREAD+1024,x
    pla
    lsr
    lsr
    jsr spread_two
    .a16
    sta.l SPREAD+1536,x
    inx
    inx
    cpx #512
    bne spread
    ldx #0                      ; line_made: for each two planes the eight dots' bits, one after the other
    stz.b t_0
line_planes:
    stz.b t_1
line_dot:
    lda #$00a6                  ; ldx.b g_c+
    jsr line_byte
    lda.b t_1
    clc
    adc #g_c
    jsr line_byte
    lda #$001d                  ; ora $0000,x, or lda the first time
    ldy.b t_1
    bne line_not_first
    lda #$00bd
line_not_first:
    jsr line_byte
    lda #0
    jsr line_byte
    lda.b t_0
    jsr line_byte
    inc.b t_1
    inc.b t_1
    lda.b t_1
    cmp #16
    beq line_stored
    lda #$000a                  ; asl
    jsr line_byte
    bra line_dot
line_stored:
    lda #$0099                  ; sta $0800,y
    jsr line_byte
    lda.b t_0
    asl
    asl
    asl
    jsr line_byte
    lda #$0008
    jsr line_byte
    inc.b t_0
    inc.b t_0
    lda.b t_0
    cmp #8
    bne line_planes
    lda #$0060
line_byte:
    .a16
    sta.l $7e0000+line_made,x
    inx
    rts
spread_two:
    .a16
    and #3
    lsr
    bcc spread_low
    ora #$0100                  ; now the higher is in the low byte
spread_low:
    xba
    rts
sines:
    dw 0,201,402,603,804,1005,1205,1406,1606,1806,2006,2205
    dw 2404,2603,2801,2999,3196,3393,3590,3786,3981,4176,4370,4563
    dw 4756,4948,5139,5330,5520,5708,5897,6084,6270,6455,6639,6823
    dw 7005,7186,7366,7545,7723,7900,8076,8250,8423,8595,8765,8935
    dw 9102,9269,9434,9598,9760,9921,10080,10238,10394,10549,10702,10853
    dw 11003,11151,11297,11442,11585,11727,11866,12004,12140,12274,12406,12537
    dw 12665,12792,12916,13039,13160,13279,13395,13510,13623,13733,13842,13949
    dw 14053,14155,14256,14354,14449,14543,14635,14724,14811,14896,14978,15059
    dw 15137,15213,15286,15357,15426,15493,15557,15619,15679,15736,15791,15843
    dw 15893,15941,15986,16029,16069,16107,16143,16176,16207,16235,16261,16284
    dw 16305,16324,16340,16353,16364,16373,16379,16383,16384
