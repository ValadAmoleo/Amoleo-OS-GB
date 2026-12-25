; A zoomed picture of view.asm's, which moves about by the dot. It is larger than video memory, and comes from the card in pieces of 16
; by 4 cells (x7_snes_view.py's SCREEN01.BIN). As many as there is room for are kept in work RAM (`slots`), and `pan_frame`, between
; frames, puts the next row or column of cells into video memory from them. It moves only as far as there is something to see;
; `pan_loop` asks for the pieces on the way there.
; In video memory cell column c of row r is at column c & 31 of row r mod 31, 1024 words a row, and the map is at 7c00. The place its
; tiles count from changes on the way down the screen, by HDMA. The first 8 dots are covered, so that 32 columns do.
WANT_PIECE = $5c00
SLOTS = 18
PAN_SPEED = 3
; low RAM, which is in bank 0 too
PAN_BANKS = $0200               ; for each piece from 1 on, a word: the bank it is in, or 0
PAN_ADDRS = $0300               ; and where
PAN_OWNERS = $0400              ; the piece in each slot
PAN_FIRSTS = $0440              ; the first piece of each row of pieces, less 1
PAN_MODS = $0480                ; r mod 31, for each row
PAN_WORDS = $0580               ; 32 words of the map
PAN_ROWS = $05c0                ; a byte for each row of tiles of the block that comes: it is here
PAN_LIST = $0600                ; what is to go: to where, from where, the bank, how much, all words
PAN_TABLE = $0800               ; two of the HDMA's, 128 each
q_x = $10                       ; where the screen is on the picture
q_y = $12
q_most_x = $14
q_most_y = $16
q_column = $18                  ; the first of the 32 columns that are in video memory
q_row = $1a                     ; and of the rows
q_rows = $1c                    ; how many of those: 31, or all
q_all_rows = $1e
q_all_columns = $20
q_across = $22                  ; pieces
q_list = $24                    ; bytes in the list
q_map = $26                     ; where in the map those words go
q_down = $28                    ; $80 or $81: along a row of the map or down a column
q_table = $2a                   ; which of the two is on its way
q_over = $2c                    ; a button that is for view.asm
q_dx = $2e                      ; which way it last went
q_dy = $30
q_wanted = $32                  ; the piece asked for, or 0
q_slot = $34                    ; the next to be used, twice its number
q_r = $36                       ; `cell`'s: which
q_c = $38
q_from = $3a                    ; where its tiles are, and the byte for its palette
q_bank = $3c
q_colour = $3e
q_colour_bank = $40
q_n = $42
q_at = $44
q_new = $46
q_t = $48
q_last = $78
q_sent = $7a
q_loop_r = $4a                  ; pan_loop's own `cell`
q_loop_n = $4c

pan:                            ; its first block is at 7f:0000
    .a16
    .i16
    sep #$20
    lda #$7c
    sta $2107
    stz $2126                   ; a window over the first 8 dots, in which the background is off
    lda #7
    sta $2127
    lda #2
    sta $2123
    lda #1
    sta $212e
    sta $212f
    lda #0
    sta $4324
    rep #$20
    lda.l $7f0081
    and #$00ff
    sta.b q_across
    lda.l $7f0084
    pha
    lsr
    lsr
    lsr
    sta.b q_all_columns
    pla
    sec
    sbc #256
    sta.b q_most_x
    lda.l $7f0086
    pha
    lsr
    lsr
    lsr
    sta.b q_all_rows
    cmp #31
    bcc rows_fit
    lda #31
rows_fit:
    sta.b q_rows
    pla
    sec
    sbc #224
    sta.b q_most_y
    jsr view_colours
    .a16
    ldx #$01fe                  ; no pieces yet
no_pieces:
    stz PAN_BANKS,x
    dex
    dex
    bpl no_pieces
    ldx #SLOTS*2-2
no_owners:
    stz PAN_OWNERS,x
    dex
    dex
    bpl no_owners
    stz.b bright
    ldx #0
    txa
piece_rows:
    sta PAN_FIRSTS,x
    clc
    adc.b q_across
    inx
    inx
    cpx #64
    bne piece_rows
    ldx #0
    txa
row_mods:
    sta PAN_MODS,x
    inc
    cmp #31
    bcc in_ring
    lda #0
in_ring:
    inx
    inx
    cpx #256
    bne row_mods
    stz.b q_slot
    stz.b q_over
    stz.b q_list
    stz.b q_table
    stz.b q_dx
    lda #1
    sta.b q_dy
    stz.b q_x                   ; a page from its top left, and a side of a box from its middle
    stz.b q_y
    lda.b w_kind
    bne has_start
    lda.b q_most_x
    lsr
    sta.b q_x
    lda.b q_most_y
    lsr
    sta.b q_y
has_start:
    lda.b q_x
    clc
    adc #8
    lsr
    lsr
    lsr
    sta.b q_column
    clc
    adc #32
    cmp.b q_all_columns
    bcc has_column
    lda.b q_all_columns
    sbc #32
    sta.b q_column
has_column:
    lda.b q_y
    lsr
    lsr
    lsr
    sta.b q_row
    clc
    adc.b q_rows
    cmp.b q_all_rows
    bcc has_first_row
    lda.b q_all_rows
    sbc.b q_rows
    sta.b q_row
has_first_row:
    lda.b q_row                 ; row by row, still dark
    sta.b q_loop_r
    lda.b q_rows
    sta.b q_loop_n
first_rows:
    lda.b q_loop_r
    jsr row_missing
    .a16
    beq row_is_here
    sta.b q_wanted
    ora #WANT_PIECE
    jsr view_fetch
    .a16
    jsr keep_piece
    .a16
    jsr view_buttons            ; something else already?
    .a16
    lda.b w_new
    and #$80a0
    beq first_rows
    stz.b w_screen
    jmp view_load
row_is_here:
    lda.b q_loop_r
    jsr list_row
    .a16
    jsr send_list
    .a16
    inc.b q_loop_r
    dec.b q_loop_n
    bne first_rows
    inc.b w_lit
    jsr pan_table
    .a16
pan_on:                         ; and up it comes, or goes on
    .a16
    stz.b q_over
    stz.b q_wanted
    lda #pan_frame-$7e0000
    sta.b view_nmi
    lda.b w_pad                 ; what is held now is not pressed
    sta.b w_new
    sep #$20
    jsr next_frame
    .a8
    lda #4
    sta $420c
    lda $4210
    lda #$81
    sta $4200

pan_loop:
    .a8
    .i16
    lda.b q_over
    ora.b q_over+1
    bne pan_ends
    ldx.b got
    bne pan_has
    ldx.b q_wanted
    bne pan_rows
    rep #$20
    jsr pan_wants
    .a16
    sta.b q_wanted
    tax
    beq pan_idle
    ora #WANT_PIECE
    jsr ask_rows
    .a16
    sep #$20
    bra pan_rows
pan_idle:                       ; the last goes on coming, and is not wanted again
    sep #$20
    bra pan_loop
pan_rows:
    lda $6000
    cmp $6000
    bne pan_rows
    cmp.b last
    beq pan_loop
    jsr any_row
    .a8
    bra pan_loop
pan_has:
    rep #$20
    jsr keep_piece
    .a16
    stz.b got
    stz.b q_wanted
    sep #$20
    bra pan_loop
pan_ends:                       ; what was pressed is for view.asm
    lda #1
    sta $4200
    rep #$20
    lda.b q_over
    jmp view_pressed

ask_rows:                       ; for a, to come with `any_row`
    .a16
    stz.b dest
    stz.b got
    stz.b asking
    jsr ask
    .a16
    ldx #16
no_rows_yet:
    stz PAN_ROWS,x
    dex
    dex
    bpl no_rows_yet
    rts
any_row:                        ; as `row`, but a row that was missed is waited for: there is no time for all of them in each frame
    .a8
    .i16
    xba                         ; the one before is whole
    lda.b last
    xba
    sta.b last
    xba
    pha
    and #3
    sta $6001
    pla
    lsr
    lsr
    lsr
    cmp #17
    bcs row_done
    sta.b q_t+4
    stz.b q_t+5
    ldx.b q_t+4
    beq row_first
    ldy PAN_ROWS                ; only after its first
    beq row_done
    ldy PAN_ROWS-1,x
    cpy #$0100
    bcs row_done
row_first:
    jsr copy_row
    .a8
    ldx.b q_t+4
    bne row_known
    rep #$20
    lda.l $7f0002
    cmp.b asked
    sep #$20
    bne row_done
row_known:
    lda #1
    sta PAN_ROWS,x
    ldx #16
rows_all:
    lda PAN_ROWS,x
    beq row_done
    dex
    bpl rows_all
    ldx #16
rows_again:
    stz PAN_ROWS,x
    dex
    bpl rows_again
    jmp whole
row_done:
    rts

keep_piece:                     ; the q_wanted'th, from 7f:0080 to the next slot
    .a16
    .i16
    ldx.b q_slot
    phx
    lda PAN_OWNERS,x            ; the one that was there is not any more
    tax
    stz PAN_BANKS,x
    plx
keep_waits:
    lda.b q_list                ; and is not still to go in the next frame
    bne keep_waits
    lda.b q_wanted
    asl
    sta PAN_OWNERS,x
    tay
    lda.l slots,x
    sta PAN_ADDRS,y
    phy
    tay
    lda.l slot_banks,x
    pha
    ldx #128
    lsr
    lda #4159
    phb
    bcs keep_far
    mvn $7f,$7e
    bra kept
keep_far:
    mvn $7f,$7f
kept:
    plb
    pla
    ply
    sta PAN_BANKS,y
    lda.b q_slot
    inc
    inc
    cmp #SLOTS*2
    bcc slot_on
    lda #0
slot_on:
    sta.b q_slot
    rts

pan_wants:                      ; a = the piece that is needed next, or 0
    .a16
    .i16
    lda.b q_dx
    bmi wants_left
    lda.b q_column
    clc
    adc #32
    bra wants_column
wants_left:
    lda.b q_column
    dec
wants_column:
    jsr column_missing
    .a16
    bne wants_it
    lda.b q_dy
    bmi wants_up
    lda.b q_row
    clc
    adc.b q_rows
    pha
    jsr row_missing
    .a16
    ply
    cmp #0
    bne wants_it
    tya
    adc #3
    bra row_missing
wants_up:
    lda.b q_row
    dec
    pha
    jsr row_missing
    .a16
    ply
    cmp #0
    bne wants_it
    tya
    sec
    sbc #4
    bra row_missing
wants_it:
    rts
row_missing:                    ; a = the first piece of row a that is not here, or 0. There may be no such row
    .a16
    .i16
    cmp.b q_all_rows
    bcs none_missing
    lsr
    lsr
    asl
    tax
    lda PAN_FIRSTS,x
    sta.b q_t
    lda.b q_column
    clc
    adc #31
    lsr
    lsr
    lsr
    lsr
    sec
    adc.b q_t                   ; the third, or the last there is
    sta.b q_last
    lda.b q_column
    lsr
    lsr
    lsr
    lsr
    sec
    adc.b q_t
    pha
    lda.b q_t
    clc
    adc.b q_across
    cmp.b q_last
    bcs third_is
    sta.b q_last
third_is:
    pla
missing_across:
    pha
    asl
    tax
    lda PAN_BANKS,x
    beq missing_one
    pla
    inc
    cmp.b q_last
    bcc missing_across
    beq missing_across
none_missing:
    lda #0
    rts
missing_one:
    pla
    cmp #0
    rts
column_missing:                 ; the same for column a, in the rows that are in video memory
    .a16
    .i16
    cmp.b q_all_columns
    bcs none_missing
    lsr
    lsr
    lsr
    lsr
    inc
    sta.b q_t
    lda.b q_row
    clc
    adc.b q_rows
    dec
    lsr
    lsr
    asl
    sta.b q_last               ; the last row of pieces, twice
    lda.b q_row
    lsr
    lsr
    asl
    tax
missing_down:
    lda PAN_FIRSTS,x
    clc
    adc.b q_t
    phx
    pha
    asl
    tax
    lda PAN_BANKS,x
    beq missing_there
    pla
    plx
    inx
    inx
    cpx.b q_last
    bcc missing_down
    beq missing_down
    bra none_missing
missing_there:
    pla
    plx
    cmp #0
    rts

cell:                           ; q_r and q_c, which are here
    .a16
    .i16
    lda.b q_r
    lsr
    lsr
    asl
    tax
    lda.b q_c
    lsr
    lsr
    lsr
    lsr
    sec
    adc PAN_FIRSTS,x
    asl
    tax
    lda PAN_BANKS,x
    sta.b q_bank
    sta.b q_colour_bank
    lda.b q_c
    and #15
    sta.b q_n
    lda.b q_r
    and #3
    asl
    asl
    asl
    asl
    pha
    ora.b q_n
    adc PAN_ADDRS,x
    adc #4096
    sta.b q_colour
    pla
    ora.b q_n
    asl
    asl
    asl
    asl
    asl
    asl
    clc
    adc PAN_ADDRS,x
    sta.b q_from
    rts
cell_word:                      ; what the map has for it: a. And y = where it is in video memory
    .a16
    .i16
    lda.b q_r
    asl
    tax
    lda PAN_MODS,x
    pha
    xba
    asl
    asl
    sta.b q_n
    lda.b q_c
    and #31
    asl
    asl
    asl
    asl
    asl
    ora.b q_n
    tay
    pla
    and #3
    asl
    asl
    asl
    asl
    asl
    asl
    sta.b q_n
    lda.b q_c
    and #31
    asl
    ora.b q_n
    sta.b q_n
    lda [q_colour]
    and #$00ff
    xba
    ora.b q_n
    rts

list_row:                       ; row a: tiles in up to three runs, and the map's words
    .a16
    .i16
    sta.b q_r
    lda.b q_column
    sta.b q_c
    ldx #0
    stx.b q_at
row_cell:
    jsr cell
    .a16
    jsr cell_word               ; a run starts here, and goes on to the end of its piece, or of the row
    .a16
    pha
    ldx.b q_at
    tya
    sta PAN_LIST,x
    lda.b q_from
    sta PAN_LIST+2,x
    lda.b q_bank
    sta PAN_LIST+4,x
    txa
    clc
    adc #8
    sta.b q_at
    pla
    ldy #0
row_words:
    pha
    lda.b q_c
    and #31
    asl
    tax
    pla
    sta PAN_WORDS,x
    iny
    inc.b q_c
    lda.b q_c
    sec
    sbc.b q_column
    cmp #32
    bcs run_ends
    lda.b q_c
    and #15
    beq run_ends
    inc.b q_colour
    phy
    jsr cell_word
    .a16
    ply
    bra row_words
run_ends:
    ldx.b q_at
    tya
    asl
    asl
    asl
    asl
    asl
    asl
    sta PAN_LIST-2,x
    lda.b q_c
    sec
    sbc.b q_column
    cmp #32
    bcc row_cell
    lda.b q_r
    and #31
    asl
    asl
    asl
    asl
    asl
    adc #$7c00
    sta.b q_map
    lda #$80
    sta.b q_down
    lda.b q_at
    sta.b q_list
    rts

list_column:                    ; column a
    .a16
    .i16
    sta.b q_c
    lda.b q_row
    sta.b q_r
    stz.b q_at
column_cell:
    jsr cell
    .a16
    jsr cell_word
    .a16
    pha
    lda.b q_r
    and #31
    asl
    tax
    pla
    sta PAN_WORDS,x
    ldx.b q_at
    tya
    sta PAN_LIST,x
    lda.b q_from
    sta PAN_LIST+2,x
    lda.b q_bank
    sta PAN_LIST+4,x
    lda #64
    sta PAN_LIST+6,x
    txa
    clc
    adc #8
    sta.b q_at
    inc.b q_r
    lda.b q_r
    sec
    sbc.b q_row
    cmp.b q_rows
    bcc column_cell
    lda.b q_c
    and #31
    clc
    adc #$7c00
    sta.b q_map
    lda #$81
    sta.b q_down
    lda.b q_at
    sta.b q_list
    rts

send_list:                      ; to video memory
    .a16
    .i16
    lda.b q_list
    beq list_sent
    sta.b q_sent
    lda #$1801
    sta $4300
    ldx #0
    sep #$20
    lda #$80
    sta $2115
send_run:
    ldy PAN_LIST,x
    sty $2116
    ldy PAN_LIST+2,x
    sty $4302
    lda PAN_LIST+4,x
    sta $4304
    ldy PAN_LIST+6,x
    sty $4305
    lda #1
    sta $420b
    rep #$20
    txa
    clc
    adc #8
    tax
    sep #$20
    cpx.b q_sent
    bcc send_run
    ldy.b q_map
    sty $2116
    lda.b q_down
    sta $2115
    ldy #PAN_WORDS
    sty $4302
    stz $4304
    ldy #64
    sty $4305
    lda #1
    sta $420b
    rep #$20
    stz.b q_list
list_sent:
    rts

pan_table:                      ; for each row of the screen, where its tiles count from; and where the screen is
    .a16
    .i16
    lda.b q_table
    eor #$80
    sta.b q_table
    tax
    lda.b q_y
    lsr
    lsr
    lsr
    asl
    tay
    lda.b q_y
    and #7
    eor #7
    inc
    sta.b q_n
    sep #$20
table_row:
    lda.b q_n
    sta PAN_TABLE,x
    lda PAN_MODS,y
    lsr
    lsr
    sta PAN_TABLE+1,x
    lda #8
    sta.b q_n
    iny
    iny
    inx
    inx
    txa
    and #$7f
    cmp #58
    bne table_row
    stz PAN_TABLE,x
    rep #$20
    rts

pan_frame:                      ; from `nmi`, with a of 8 bits
    .a8
    .i16
    lda.b q_x                   ; as it was planned in the last frame
    sta $210d
    lda.b q_x+1
    sta $210d
    rep #$20
    lda.b q_y
    dec
    sep #$20
    sta $210e
    xba
    sta $210e
    rep #$20
    lda.b q_table
    clc
    adc #PAN_TABLE
    sta $4322
    jsr send_list
    .a16
    sep #$20
    lda.b bright
    cmp #15
    beq pan_bright
    inc
    sta.b bright
    sta $2100
pan_bright:
    rep #$20
    lda.b q_t                   ; pan_loop may be using them
    pha
    lda.b q_last
    pha
    jsr pan_buttons
    .a16
    lda.b q_over
    bne pan_frame_over
    lda.b w_new
    bit #$80a0                  ; A, B and L are for view.asm
    beq no_pan_over
    sta.b q_over
    bra pan_frame_over
no_pan_over:
    lda.b w_pad                 ; and the arrows with Select
    bit #$2000
    beq pan_moves
    lda.b w_new
    and #$0f00
    sta.b q_over
    bra pan_frame_over
pan_moves:
    jsr pan_sideways
    .a16
    jsr pan_updown
    .a16
    jsr pan_table
    .a16
pan_frame_over:
    pla
    sta.b q_last
    pla
    sta.b q_t
    jmp nmi_over

pan_sideways:
    .a16
    .i16
    lda.b w_pad
    bit #$0100
    bne pan_right
    bit #$0200
    beq pan_stays
    lda #-1
    sta.b q_dx
    lda.b q_x
    sec
    sbc #PAN_SPEED
    bcs left_on
    lda #0
left_on:
    sta.b q_new
    adc #7                      ; (carry is set, or it is 0)
    lsr
    lsr
    lsr
    cmp.b q_column
    bcs pan_x
    lda.b q_column              ; another column on the left
    dec
    pha
    jsr column_missing
    .a16
    ply
    cmp #0
    bne left_waits
    tya
    sta.b q_column
    jsr list_column
    .a16
pan_x:
    lda.b q_new
    sta.b q_x
pan_stays:
    rts
left_waits:                     ; as far as there is something
    lda.b q_column
    dec
    asl
    asl
    asl
    sta.b q_x
    rts
pan_right:
    lda #1
    sta.b q_dx
    lda.b q_x
    clc
    adc #PAN_SPEED
    cmp.b q_most_x
    bcc right_on
    lda.b q_most_x
right_on:
    sta.b q_new
    clc
    adc #255
    lsr
    lsr
    lsr
    sec
    sbc.b q_column
    cmp #32
    bcc pan_x
    lda.b q_column
    clc
    adc #32
    pha
    jsr column_missing
    .a16
    ply
    cmp #0
    bne right_waits
    inc.b q_column
    tya
    jsr list_column
    .a16
    bra pan_x
right_waits:
    lda.b q_column
    asl
    asl
    asl
    sta.b q_x
    rts

pan_updown:                     ; there is a row or two to spare, and only one thing can go in a frame
    .a16
    .i16
    lda.b w_pad
    bit #$0400
    bne pan_down
    bit #$0800
    beq pan_stays
    lda #-1
    sta.b q_dy
    lda.b q_y
    sec
    sbc #PAN_SPEED
    bcs up_on
    lda #0
up_on:
    sta.b q_new
    lsr
    lsr
    lsr
    dec
    cmp.b q_row
    bpl pan_y                   ; a row above what is seen is here
    lda.b q_row
    beq pan_y
    lda.b q_list
    bne up_waits
    lda.b q_row
    dec
    pha
    jsr row_missing
    .a16
    ply
    cmp #0
    bne up_waits
    tya
    sta.b q_row
    jsr list_row
    .a16
up_waits:
    lda.b q_row
    asl
    asl
    asl
    cmp.b q_new
    bcc pan_y
    sta.b q_new
pan_y:
    lda.b q_new
    sta.b q_y
    rts
pan_down:
    lda #1
    sta.b q_dy
    lda.b q_y
    clc
    adc #PAN_SPEED
    cmp.b q_most_y
    bcc down_on
    lda.b q_most_y
down_on:
    sta.b q_new
    clc
    adc #231                    ; the row after the last that is seen
    lsr
    lsr
    lsr
    sec
    sbc.b q_row
    cmp.b q_rows
    bcc pan_y
    lda.b q_row
    clc
    adc.b q_rows
    cmp.b q_all_rows
    bcs pan_y
    pha
    lda.b q_list
    bne down_waits_1
    lda 1,s
    jsr row_missing
    .a16
    cmp #0
    bne down_waits_1
    pla
    inc.b q_row
    jsr list_row
    .a16
    bra down_waits
down_waits_1:
    pla
down_waits:
    lda.b q_row
    clc
    adc.b q_rows
    asl
    asl
    asl
    sbc #223
    cmp.b q_new
    bcs pan_y
    sta.b q_new
    bra pan_y

slots:                          ; 4160 bytes each
    dw $1540,$2580,$35c0,$4600,$5640,$6680,$76c0,$8700,$9740,$a780,$b7c0,$c800,$d840,$e880,$6000,$c000,$d040,$e080
slot_banks:
    dw $7f,$7f,$7f,$7f,$7f,$7f,$7f,$7f,$7f,$7f,$7f,$7f,$7f,$7f,$7e,$7e,$7e,$7e
