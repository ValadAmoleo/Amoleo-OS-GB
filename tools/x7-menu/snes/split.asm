; A game opens into its versions, and closes again, as common/slot_split.h has it: the big cartridge stays until the small ones are
; here, which then come out from behind the chosen one, a column of tiles a frame. For that long `job` sends one part of the map, put
; together here each time, in place of the slots' own. Behind shelf.asm, in the same part.
SPLIT_MAPS = $2000              ; bank 7e: the three's parts of the map, 336 bytes each
SPLIT_MAP = $2400               ; and what is sent: 34 columns of 14 words
opening = $fc                   ; 0 not, 1 until they are here, 2 they open, 3 they close, 4 closed
split_k = $fe                   ; how far it is, of 10
SPLIT_SLOTS = $1f00             ; the slots in SPLIT_MAPS, 2 bytes each, the chosen one last
SPLIT_ROOM = $1f08              ; how far each goes, in columns
SPLIT_MANY = $1f10
SPLIT_MIDDLE = $1f12            ; the column where the big one is
SPLIT_SEND = $1f14              ; 1 the map is to be sent, 2 with its colours, 3 the rest of it is to be cleared
SPLIT_HELD = $1f16              ; the slot that still has the big one, and what it is for from then on
SPLIT_STEP = $1f18

will_open:                      ; from `new_shelf`, when it goes from a shelf to versions: c is set if so
    .a16
    .i16
    lda.b options
    and #2
    bne opens_not
    ldx.b slot
    lda.b slot_state,x
    cmp #4
    bne opens_not
    lda.b games
    cmp #2
    bcc opens_not
    stx SPLIT_HELD              ; it has a place that is not one of the three's: two on from the chosen one, or two back
    lda #1
    sta.b opening
    ldy.b game
    bne held_on
    lda #-2
    sta SPLIT_STEP
    txa
    clc
    adc #4
    bra held_is
held_on:
    lda #2
    sta SPLIT_STEP
    txa
    clc
    adc #6
held_is:
    cmp #10
    bcc held_in
    sbc #10
held_in:
    sta.b slot
    sec
    rts
opens_not:
    stz.b slot
    stz.b at_column
    clc
    rts

will_close:                     ; from B
    .a16
    lda.b options
    and #2
    ora.b alone
    ora.b opening
    bne closes_not
    lda.b games
    cmp #2
    bcc closes_not
    lda.b offset
    clc
    adc #2
    cmp #5
    bcs closes_not
    ldx #8
all_placed:
    jsr is_seen
    .a16
    bcc placed_one
    lda.b slot_state,x
    cmp #4
    bcc closes_not
placed_one:
    dex
    dex
    bpl all_placed
    jsr split_parts
    .a16
    lda #10
    sta.b split_k
    lda #3
    sta.b opening
closes_not:
    rts

split_step:                     ; each frame, while `opening`
    .a16
    .i16
    lda SPLIT_SEND
    bne closes_not
    lda.b opening
    cmp #2
    beq opens_on
    cmp #3
    beq closes_on
    cmp #1
    bne closes_not
    ldx #8                      ; are they all here?
all_here:
    jsr is_seen
    .a16
    bcc here_one
    lda.b slot_state,x
    cmp #3
    bcc closes_not
here_one:
    dex
    dex
    bpl all_here
    inc.b opening
    jsr split_parts
    .a16
    jsr lean_is
    .a16
    sta.b lean
    stz.b split_k
    jsr split_compose
    .a16
    lda #2
    sta SPLIT_SEND
    rts
opens_on:
    lda.b split_k
    cmp #10
    beq all_open
    inc.b split_k
split_goes:
    jsr split_compose
    .a16
    lda #1
    sta SPLIT_SEND
    rts
closes_on:
    dec.b split_k
    bne split_goes
    inc.b opening
    bra split_goes
all_open:                       ; from here on they are the slots'
    ldx #8
placed_now:
    lda.b slot_state,x
    cmp #3
    bne not_placed_now
    jsr is_seen
    .a16
    bcc not_placed_now
    inc.b slot_state,x
not_placed_now:
    dex
    dex
    bpl placed_now
    stz.b opening
    lda #3
    sta SPLIT_SEND
    lda #1
    sta.b title_state
    ldx SPLIT_HELD
    lda SPLIT_STEP
    jmp assign

split_parts:                    ; each one's part of the map, and where it goes
    .a16
    .i16
    stz SPLIT_MANY
    jsr lean_is
    .a16
    cmp #$8000
    ror
    cmp #$8000
    ror
    cmp #$8000
    ror
    clc
    adc.b at_column
    sta SPLIT_MIDDLE
    ldx #8
split_find:
    cpx.b slot
    beq not_split
    lda.b slot_state,x
    cmp #5
    beq not_split
    jsr is_seen
    .a16
    bcc not_split
    phx
    jsr split_part
    .a16
    plx
not_split:
    dex
    dex
    bpl split_find
    ldx.b slot
split_part:
    ldy SPLIT_MANY
    txa
    sta SPLIT_SLOTS,y
    lda.b slot_column,x
    sec
    sbc SPLIT_MIDDLE
    and #63
    cmp #32
    bcc room_right
    ora #$ffc0
room_right:
    sta SPLIT_ROOM,y
    inx
    inx
    stx.b to_build
    jsr build
    .a16
    stz.b built
    ldx SPLIT_MANY
    lda.l split_at,x
    tay
    inc SPLIT_MANY
    inc SPLIT_MANY
    ldx #MAP
    lda #335
    phb
    mvn $7e,$7e
    plb
    rts
split_at:
    dw SPLIT_MAPS,SPLIT_MAPS+336,SPLIT_MAPS+672

split_compose:                  ; the map with split_k of the way gone
    .a16
    .i16
    ldx #950
    lda #0
split_wipe:
    sta.l $7e0000+SPLIT_MAP,x
    dex
    dex
    bpl split_wipe
    ldx #0
split_each:
    phx
    lda SPLIT_ROOM,x
    php
    bpl room_plus
    eor #$ffff
    inc
room_plus:
    cmp #6                      ; 0, 5 or 10 columns
    bcs room_all
    cmp #1
    lda #0
    bcc room_is
    lda.b split_k
    lsr
    bra room_is
room_all:
    lda.b split_k
room_is:
    plp
    bpl room_there
    eor #$ffff
    inc
room_there:
    clc
    adc #12                     ; the first column of a part is empty, and the map starts 11 to the left
    sta.b n0                    ; 28 a column
    asl
    asl
    asl
    sec
    sbc.b n0
    asl
    asl
    adc #SPLIT_MAP
    tay
    lda.l split_at,x
    clc
    adc #28
    tax
    lda #279
    phb
    mvn $7e,$7e
    plb
    plx
    inx
    inx
    cpx SPLIT_MANY
    bne split_each
    rts

split_job:                      ; between frames
    .a16
    .i16
    ldx SPLIT_SEND
    stz SPLIT_SEND
    cpx #3
    beq split_clears
    cpx #2
    bne no_split_colours
    ldy #0
split_colours:
    phy
    ldx SPLIT_SLOTS,y
    jsr slot_colours
    .a16
    ply
    iny
    iny
    cpy SPLIT_MANY
    bne split_colours
no_split_colours:
    ldy #$1801
    ldx #SPLIT_MAP
    lda #34
    sta.b rows_left
    lda SPLIT_MIDDLE
    sec
    sbc #11
    bra split_put
split_clears:                   ; what is out of sight
    ldy #$1809
    ldx #zero-$7e0000
    lda #30
    sta.b rows_left
    lda SPLIT_MIDDLE
    clc
    adc #23
split_put:
    and #63
    sta.b n0
    lda #28
    sta.b n1
    lda #$7060
    sta.b n2
    jmp map_place
