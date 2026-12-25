; Pictures over all of the screen: a manual's pages, a box's sides and About this game's screenshots, as x7_snes_view.py makes
; them. Behind versions.asm in the last part of the program. The Game Boy (view.asm of its own in ../) sends WANT_VIEW in place of a shelf.
; Then it has the files: WANT_SCREEN and 8 times the page and the screen opens one and gives its first block, WANT_MORE and n the
; next, the n'th. WANT_PIECE and n is that one too, in any order. Nothing of the shelf runs meanwhile, and all of video memory is used, so at the end this lets go and
; starts the program again, as the Game Boy does its part.
WANT_VIEW = $701b               ; 6 what it is: 0 a box, 1 a manual, 3 screenshots. 8 the first page, 10 which to start at
WANT_SCREEN = $5000             ; or $3000 when the two bytes would be the same
WANT_MORE = $5800
w_kind = $a8
w_first = $aa
w_page = $ac
w_screen = $ae                  ; 0 all of it, 1 the zoomed one (pan.asm)
w_pages = $b0
w_zooms = $b2                   ; there is a zoomed one
w_blocks = $b6
w_block = $b8
w_to = $ba                      ; where the next tiles go in video memory
w_half = $bc                    ; bytes to come of the top, or bottom, and of the bottom after it
w_after = $be
w_from = $c0                    ; the block's data that is left: where, and how much
w_left = $c2
w_pad = $c4
w_new = $c6
w_lit = $ce                     ; all of it has come
w_box = $c8                     ; it is box.asm's

view:                           ; 7f:0000 has WANT_VIEW
    sei
    rep #$38
    .a16
    .i16
    lda.l $7f0006,x
    sta.b w_kind
    lda.l $7f0008,x
    sta.b w_first
    lda.l $7f000a,x
    and #$00ff
    sta.b w_page
    jsr view_set
    .a16
    stz.b w_box
    lda.b w_kind
    bne view_load
    lda #WANT_BOX               ; a box turns, if the card has what that needs
    jsr fetch
    .a16
    ldx #128
    ldy #box_ready-$7e0000
    lda #4991
    phb
    mvn $7f,$7e
    plb
    lda #WANT_ZOOM
    jsr fetch
    .a16
    ldx #128
    ldy #box_zoom-$7e0000
    lda #ZOOM_ROOM-1
    phb
    mvn $7f,$7e
    plb
    jmp box

view_set:
    .a16
    sep #$20
    .a8
    lda #1                      ; the pads are still read, but nothing else happens between frames
    sta $4200
    stz $420c
    lda #$80
    sta $2100
    ldx #0
view_wipe:                      ; the picture's registers, as at the start
    stz $2101,x
    stz $2101,x
    inx
    cpx #$33
    bne view_wipe
    lda #5
    sta $2105
    lda #$38
    sta $2107
    lda #$ff                    ; the picture starts a line down
    sta $210e
    sta $210e
    lda #1
    sta $212c
    sta $212d
    lda #$80
    sta $2115
    stz $4320                   ; the bottom half's tiles are the other half of video memory
    lda #$0b
    sta $4321
    rep #$20
    .a16
    stz.b asking
    stz.b w_screen
    lda #-1                     ; what is held now is not pressed
    sta.b w_pad
    rts

view_load:                      ; w_page and w_screen
    .a16
    sep #$20
    lda #1
    sta $4200
    stz $210d
    stz $210d
    lda #$ff
    sta $210e
    sta $210e
    stz $2123                   ; no window
    lda #$80
    sta $2100
    sta $2115
    stz $420c
    rep #$20
    stz.b w_lit
    jsr view_first
    .a16
    lda.l $7f0080
    and #$00ff
    bne view_there
    lda.b w_screen              ; not on the card: the whole of it then, or else there is nothing to see
    bne view_to_whole
    jmp view_over
view_to_whole:
    stz.b w_screen
    lda.b w_box
    beq view_load
    jmp box_again
view_first:                     ; the first block of that file
    .a16
    lda.b w_page
    clc
    adc.b w_first
    asl
    asl
    asl
    ora.b w_screen
    ora #WANT_SCREEN
    jmp view_fetch
view_there:
    sta.b w_pages
    lda.b w_screen
    beq view_all_of_it
    jmp pan
view_all_of_it:
    sep #$20
    ldx #halves-$7e0000
    stx $4322
    lda #^halves
    sta $4324
    lda #$38
    sta $2107
    rep #$20
    lda.l $7f0081
    and #$00ff
    sta.b w_zooms
    lda.l $7f0083
    and #$00ff
    sta.b w_blocks
    lda.l $7f0084
    sta.b w_half
    lda.l $7f0086
    sta.b w_after
    jsr view_colours
    .a16
    lda #$3800                  ; the map
    sta $2116
    lda #$1801
    sta $4300
    lda #$01c0
    sta $4302
    lda #1792
    sta $4305
    jsr view_send
    .a16
    lda.l $7f0082               ; text has the theme's colours
    lsr
    bcc view_own_colours
    lda.b theme
    asl
    asl
    asl
    asl
    tax
    sep #$20
    stz $2121
    ldy #1
    jsr look_colours
    .a8
    inx
    inx
    ldy #3
    jsr look_colours
    .a8
    inx
    inx
    inx
    inx
    ldy #1
    jsr look_colours
    .a8
    rep #$20
view_own_colours:
    stz.b w_to
    stz.b w_block
    lda #$08c0                  ; the tiles
    sta.b w_from
    lda #2880
    sta.b w_left
view_tiles:
    lda.b w_half
    bne has_half
    lda.b w_after
    beq view_loaded
    sta.b w_half
    stz.b w_after
    lda #$4000
    sta.b w_to
has_half:
    lda.b w_left
    bne has_left
    inc.b w_block
    lda.b w_block
    cmp.b w_blocks
    bcs view_loaded
    jsr view_buttons            ; something else already?
    .a16
    lda.b w_new
    and #$8f90
    beq view_next
    jmp view_pressed
view_next:
    lda.b w_block
    ora #WANT_MORE
    jsr view_fetch
    .a16
    lda #$0080
    sta.b w_from
    lda #4992
    sta.b w_left
has_left:
    cmp.b w_half
    bcc view_part
    lda.b w_half
view_part:                      ; a = as much as goes to one place
    pha
    sta $4305
    lda.b w_from
    sta $4302
    clc
    adc 1,s
    sta.b w_from
    lda #$1801
    sta $4300
    lda.b w_to
    sta $2116
    jsr view_send
    .a16
    lda.b w_left
    sec
    sbc 1,s
    sta.b w_left
    lda.b w_half
    sec
    sbc 1,s
    sta.b w_half
    pla
    lsr
    clc
    adc.b w_to
    sta.b w_to
    bra view_tiles

view_loaded:                    ; and up it comes
    .a16
    inc.b w_lit
    sep #$20
    jsr next_frame
    .a8
    lda #4
    sta $420c
    lda #1
view_light:
    pha
    jsr next_frame
    .a8
    pla
    sta $2100
    inc
    inc
    cmp #17
    bne view_light
view_wait:
    .a8
    sep #$20
    jsr next_frame
    .a8
    rep #$20
    jsr view_buttons
    .a16
    lda.b w_new
    beq view_wait
view_pressed:                   ; a = what was: B Y Select Start, up down left right, A X L R
    .a16
    ldx.b w_screen
    beq view_whole
    bit #$80a0                  ; zoomed: L, A and B show all of it, and the arrows with Select turn the page
    beq view_sideways
    jmp view_to_whole
view_whole:
    bit #$8000
    bne view_over
    bit #$0090                  ; R and A
    beq view_sideways
    lda.b w_zooms
    beq view_nothing               ; this has none
    lda #1
    sta.b w_screen
    jmp view_load
view_sideways:                  ; the page before, or the next
    bit #$0300
    beq view_ends               ; up and down are a box's
    bit #$0100
    beq view_before
    ldx.b w_page
    lda.b w_kind
    bne next_page
    cpx #3                      ; a box goes round and round: front, right, back, left
    bcc next_page
    ldx #-1
next_page:
    inx
    cpx.b w_pages
    bcc view_page
    lda.b w_kind
    cmp #3                      ; screenshots too
    bne view_nothing
    ldx #0
    bra view_page
view_before:
    ldx.b w_page
    lda.b w_kind
    bne page_before
    cpx #4
    bcs to_front
    cpx #0
    bne page_before
    ldx #4
page_before:
    dex
    bpl view_page
    cmp #3
    bne view_nothing
    ldx.b w_pages
    dex
    bra view_page
to_front:
    ldx #0
view_page:
    cpx.b w_page
    beq view_nothing
    stx.b w_page
    jmp view_load
view_nothing:
    lda.b w_screen
    beq view_not_zoomed
    jmp pan_on
view_not_zoomed:
    lda.b w_lit                 ; or it was not all there yet
    bne view_stays
    jmp view_load
view_stays:
    jmp view_wait
view_ends:
    ldx.b w_kind
    bne view_nothing
    bit #$0c00
    beq view_nothing
    ldx #4                      ; up shows the top and down the underside, and back
    bit #$0800
    bne view_end
    inx
view_end:
    lda.b w_page
    cmp #4
    bcc view_page
    bra to_front

view_over:                      ; the Game Boy's turn, for as long as it may need to see it, and then all from the start
    sep #$20
    .a8
    lda #$80
    sta $2100
    stz $420c
    rep #$20
    jsr our_part
    .a16
    sep #$20
    ldx #20
view_lets_go:
    jsr next_frame
    .a8
    dex
    bne view_lets_go
    jmp start

view_colours:
    .a16
    sep #$20
    stz $2121
    rep #$20
    lda #$2200
    sta $4300
    lda #$00c0
    sta $4302
    lda #256
    sta $4305
view_send:                      ; channel 0, from bank 7f
    .a16
    sep #$20
    lda #$7f
    sta $4304
    lda #1
    sta $420b
    rep #$20
    rts
view_fetch:                     ; a
    .a16
    sta.b w_new
    xba
    eor.b w_new
    and #$00ff
    beq view_twice
    lda.b w_new
    jmp fetch
view_twice:                     ; raw buttons, on both pads
    lda.b w_new
    eor #$6000
    jmp fetch
view_buttons:
    .a16
    sep #$20
view_busy:                      ; they are read as the time between frames starts: after that
    lda $4212
    bmi view_busy
pan_buttons:
    sep #$20
pan_busy:
    lda $4212
    lsr
    bcs pan_busy
    rep #$20
    lda.b w_pad
    eor #$ffff
    and $4218
    sta.b w_new
    lda $4218
    sta.b w_pad
    lda.b w_new
    rts
halves:
    db 112,0,1,4,0
