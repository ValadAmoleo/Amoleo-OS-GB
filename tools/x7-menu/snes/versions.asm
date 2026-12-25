; A game's versions, as the GBA menus have them (common/slot_split.h): up to three smaller cartridges next to each other, the
; chosen one a little higher and each with its name under it. The last part of shelf.asm's program, which has a block of its own.
; They are in the shelf's five slots, only nearer to each other (10 columns), and the view is not over the chosen one but over the
; three (`lean`). When one is to start, its big picture comes into a slot over it, and then all goes on as on the shelf (`alone`).
; while the names are drawn: panel.asm's own for when it draws
v_long = $a8
v_lit = $aa
v_x = $ae
v_first = $b0
v_k = $b4
v_at = $c2
v_over = $c4
org $7e9000
last_part:
lean_is:                        ; a = how far to the right of the chosen one the view is to be
    .a16
    .i16
    lda.b in_versions
    beq no_lean
    lda.b alone
    bne no_lean
    lda.b opening               ; the big one is there yet
    lsr
    bne lean_opens
    bcs no_lean
lean_opens:
    lda.b games
    cmp #2
    bcc no_lean
    beq lean_two
    lda.b game
    beq lean_right
    inc
    cmp.b games
    bne no_lean
    lda #-80
    rts
lean_right:
    lda #80
    rts
lean_two:
    lda.b game
    bne lean_left
    lda #40
    rts
lean_left:
    lda #-40
    rts
no_lean:
    lda #0
    rts

new_lean:                       ; what is seen stays where it is
    .a16
    .i16
    lda.b lean
    pha
    jsr lean_is
    .a16
    sta.b lean
    eor #$ffff
    sec
    adc 1,s
    plx
    pha
    clc
    adc.b offset
    sta.b offset
    pla
    asl
    asl
    asl
    asl
    asl
    asl
    asl
    clc
    adc.b position
    sta.b position
    rts
stepped:                        ; from `step`: n2 is 1 or -1
    .a16
    .i16
    lda.b in_versions
    beq step_seen
    jsr new_lean
    .a16
    lda #1
    sta.b title_state
    sta.b name_state
    stz.b names_at
    ldx #8
gone_ones:                      ; two next to the three would share colours with one of them
    lda.b slot_state,x
    cmp #4
    bne not_gone
    jsr is_seen
    .a16
    bcs not_gone
    dec.b slot_state,x
    lda.b slot_column,x
    sta.b slot_clear,x
not_gone:
    dex
    dex
    bpl gone_ones
    ldx.b slot
    jsr put_again
    .a16
    lda.b n2                    ; the one that was
    asl
    eor #$ffff
    sec
    adc.b slot
    bpl was_low
    lda #8
was_low:
    cmp #10
    bcc was_high
    lda #0
was_high:
    tax
put_again:                      ; slot x's part of the map, higher or lower
    lda.b slot_state,x
    cmp #4
    bne step_seen
    dec.b slot_state,x
step_seen:
    rts
past_end:                       ; from the last on to the first, or back: all the way
    .a16
    lda.b in_versions
    beq step_seen
    lda.b options
    lsr
    bcs step_seen
    lda.b games
    dec
    bit.b n2
    bmi to_last
    eor #$ffff
    inc
to_last:
    sta.b owed
    rts

is_seen:                        ; c is set if slot x is one of the three; on a shelf, always. Keeps x and y
    .a16
    lda.b in_versions
    beq seen_one
    lda.b alone
    bne seen_one
    jsr first_seen
    .a16
    cmp.b slot_want,x
    beq seen_one
    bcs unseen_one
    adc #2
    cmp.b slot_want,x
    rts
unseen_one:
    clc
    rts
seen_one:
    sec
    rts
first_seen:                     ; a = the first of the three
    .a16
    lda.b games
    sec
    sbc #3
    bcs has_more
    lda #0
has_more:
    pha
    lda.b game
    beq first_game
    dec
first_game:
    cmp 1,s
    bcc before_last
    lda 1,s
before_last:
    sta 1,s
    pla
    rts

raised:                         ; a = 0 on a shelf, 1 among versions, 2 the chosen one there: for slot x
    .a16
    lda.b in_versions
    beq raised_is
    lda.b alone
    cmp #2
    bcs is_flat
    cpx.b slot
    bne is_flat
    lda #2
    rts
is_flat:
    lda #1
raised_is:
    rts

start_one:                      ; A on a version, which is here
    .a16
    .i16
    lda.b alone
    bne step_seen
    lda.b slot
    pha
    ldx #8
others_out:
    txa
    cmp 1,s
    beq not_out
    lda.b slot_state,x
    cmp #5
    beq not_out
    lda.b slot_column,x
    sta.b slot_clear,x
    lda #5
    sta.b slot_state,x
    lda #-1
    sta.b slot_want,x
not_out:
    dex
    dex
    bpl others_out
    plx
    txa                         ; the big one: two slots on
    clc
    adc #4
    cmp #10
    bcc big_slot
    sbc #10
big_slot:
    tay
    sty.b alone_slot
    lda.b slot_column,x
    pha
    lda.b slot_turn,x
    inc
    cmp #3
    bcc big_turn
    lda #0
big_turn:
    tyx
    sta.b slot_turn,x
    pla
    sta.b slot_column,x
    lda #-1
    sta.b slot_clear,x
    sta.b asking
    lda.b game
    sta.b slot_want,x
    stz.b slot_state,x
    stz.b built
    stz.b owed
    lda #1
    sta.b alone
    sta.b title_state
    jmp new_lean
alone_step:                     ; until it is there
    .a16
    .i16
    lda.b alone
    cmp #1
    bne step_seen
    ldx.b alone_slot
    lda.b slot_state,x
    cmp #4
    bne step_seen
    lda.b offset
    clc
    adc #2
    cmp #5
    bcs step_seen
    ldy.b slot
    stx.b slot
    lda #2
    sta.b alone
    tyx
    lda #5
    sta.b slot_state,x
    stz.b position
    stz.b velocity
    stz.b offset
    lda.b game
    ora #$8000
    sta.b shelf_wanted
    rts

names_tick:                     ; those that are too long go by
    .a16
    lda.b in_versions
    beq no_tick
    lda.b names_long
    beq no_tick
    lda.b asking
    inc
    bne no_tick
    inc.b names_at
    lda.b names_at
    lsr
    bcs no_tick
    lda.b title_state
    bne no_tick
    inc.b title_state
no_tick:
    rts

; ---- the words, out of the time between frames
draw_names:                     ; to TITLE. a = 8 bits outside
    .a8
    .i16
    rep #$20
    ldx #1022
    lda #0
wipe_names:
    sta.l $7e0000+TITLE,x
    dex
    dex
    bpl wipe_names
    stz.b v_long
    lda.b alone
    beq name_each
    lda.b slot                  ; only the one that starts, in the middle
    xba
    asl
    asl
    asl
    asl
    clc
    adc #STORE+WORDS
    sta.b source
    lda #TITLE
    jsr words
    .a8
    rep #$20
    stz.b v_lit
    lda #0
    ldy #32
    jsr both_colours
    .a16
    jmp names_over
name_each:
    lda.b games                 ; the first of those that are seen, and where its letters can start
    ldx #92
    cmp #2
    bcc names_from
    ldx #52
    cmp #2
    beq names_from
    ldx #12
names_from:
    stx.b v_x
    jsr first_seen
    .a16
    sta.b v_first
    stz.b v_k
name_one:
    jsr one_name
    .a16
    inc.b v_first
    lda.b v_x
    clc
    adc #80
    sta.b v_x
    inc.b v_k
    lda.b v_k
    cmp #3
    bcs names_drawn
    cmp.b games
    bcc name_one
names_drawn:
    lda.b games                 ; there are more on that side
    cmp #4
    bcc names_over
    lda.b v_first               ; past the last that is seen
    cmp.b games
    beq no_more_right
    ldx #249
    ldy #$3e
    lda #31
    jsr arrow
    .a16
no_more_right:
    lda.b v_first
    cmp #3
    beq names_over
    ldx #1
    ldy #$3c
    lda #0
    jsr arrow
    .a16
names_over:
    lda #42
    sta.b letters_most
    lda.b v_long
    sta.b names_long
    sep #$20
    rts
arrow:
    .a16
    .i16
    pha
    stx.b at_x
    tya
    sta.l $7fcf80
    lda #$cf80
    sta.b source
    lda #TITLE
    jsr words_more
    .a8
    rep #$20
    stz.b v_lit
    pla
    ldy #1
    jmp both_colours

one_name:                       ; the v_first'th, in 72 from v_x
    .a16
    .i16
    ldx #8
name_slot:
    lda.b slot_want,x
    cmp.b v_first
    bne not_its_slot
    lda.b slot_state,x
    beq not_its_slot
    cmp #5
    bne its_slot
not_its_slot:
    dex
    dex
    bpl name_slot
    rts
its_slot:
    txa
    xba
    asl
    asl
    asl
    asl
    adc #STORE+WORDS
    sta.b source
    tax
    ldy #0
name_length:
    lda.l $7f0000,x
    and #$00ff
    beq has_length
    inx
    iny
    cpy #62
    bne name_length
has_length:
    tya                         ; six each
    asl
    sta.b v_at
    asl
    adc.b v_at
    sta.b v_at
    lda #72
    sec
    sbc.b v_at
    bcc too_long
    lsr
    adc.b v_x
    sta.b at_x
    bra name_goes
too_long:                       ; it stands for a second, goes by, stands, and starts again
    eor #$ffff
    inc
    sta.b v_over
    inc.b v_long
    clc
    adc #60
    asl
    sta.b v_at
    lda.b names_at
name_time:
    cmp.b v_at
    bcc time_is
    sbc.b v_at
    bra name_time
time_is:
    sec
    sbc #60
    bcs moves_on
    lda #0
moves_on:
    lsr
    cmp.b v_over
    bcc letters_past
    lda.b v_over
letters_past:
    cmp #6
    bcc into_letter
    sbc #6
    inc.b source
    bra letters_past
into_letter:
    eor #$ffff
    sec
    adc.b v_x
    sta.b at_x
name_goes:
    lda #13
    sta.b letters_most
    lda #TITLE
    jsr words_more
    .a8
    rep #$20
    stz.b v_lit
    lda.b v_first
    cmp.b game
    bne not_lit_one
    inc.b v_lit
not_lit_one:
    lda.b v_x                   ; tiles: from the half of one to the half of the tenth
    lsr
    lsr
    lsr
    pha
    ldy #10
    jsr both_colours
    .a16
    pla
    pha
    ldx #$f0f0                  ; and nothing in the other halves
    jsr clear_half
    .a16
    lda 1,s                     ; a letter can reach into the tile after
    clc
    adc #10
    ldx #$f0f0
    jsr clear_half
    .a16
    pla
    clc
    adc #9
    ldx #$0f0f
clear_half:                     ; of tile a in both rows: the bits x
    .a16
    .i16
    pha
    txa
    eor #$ffff
    sta.b v_at
    pla
    asl
    asl
    asl
    asl
    tax
    jsr clear_eight
    .a16
    txa
    clc
    adc #496
    tax
clear_eight:
    ldy #8
clear_line:
    lda.l $7e0000+TITLE,x
    and.b v_at
    sta.l $7e0000+TITLE,x
    inx
    inx
    dey
    bne clear_line
    rts
both_colours:                   ; y tiles from a in both rows: letters in colour 3, and with v_lit a ground of 2
    .a16
    .i16
    asl
    asl
    asl
    asl
    tax
    tya
    asl
    asl
    asl
    sta.b v_at                  ; lines
    phx
    jsr colour_lines
    .a16
    plx
    txa
    clc
    adc #512
    tax
colour_lines:
    ldy.b v_at
colour_line:
    lda.l $7e0000+TITLE,x
    and #$00ff
    sta.b v_over
    xba
    ora.b v_over
    pha
    lda.b v_lit
    beq not_on_ground
    pla
    ora #$ff00
    bra line_coloured
not_on_ground:
    pla
line_coloured:
    sta.l $7e0000+TITLE,x
    inx
    inx
    dey
    bne colour_line
    rts

draw_head:                      ; the game's title, and with more than three which one it is. a = 8 bits outside
    .a8
    .i16
    rep #$20
    lda #28
    sta.b letters_most
    lda #$cf00
    sta.b source
    lda #NAME
    jsr words
    .a8
    rep #$20
    lda.b games
    cmp #4
    bcc head_drawn
    ldx #0
    lda.b game
    inc
    jsr number
    .a16
    lda #$6f20                  ; " of "
    sta.l $7fcf80,x
    lda #$2066
    sta.l $7fcf82,x
    inx
    inx
    inx
    inx
    lda.b games
    jsr number
    .a16
    lda #0
    sta.l $7fcf80,x
    txa                         ; against the right edge
    asl
    sta.b v_at
    asl
    adc.b v_at
    eor #$ffff
    sec
    adc #252
    sta.b at_x
    lda #$cf80
    sta.b source
    lda #NAME
    jsr words_more
    .a8
    rep #$20
head_drawn:
    lda #42
    sta.b letters_most
    sep #$20
    rts
number:                         ; a, below 100, at x of 7f:cf80
    .a16
    .i16
    ldy #$0030
tens:
    cmp #10
    bcc has_tens
    sbc #10
    iny
    bra tens
has_tens:
    pha
    cpy #$0030
    beq only_ones
    tya
    sta.l $7fcf80,x
    inx
only_ones:
    pla
    clc
    adc #$0030
    sta.l $7fcf80,x
    inx
    rts
