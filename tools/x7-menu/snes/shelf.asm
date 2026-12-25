; The shelf, drawn by the SNES itself: 65816 code for a Super Game Boy, sent there by the menu (DATA_TRN to
; 7e:b000, then JUMP) in place of the SGB's own program. It has the whole screen, its colours and all of the pad.
; The Game Boy stays the one with the card. The two talk like this:
;   SNES to Game Boy: 16 bits, what is wanted, as the buttons of pads 1 and 2 (6004, 6005), until it has it.
;   Game Boy to SNES: 5440 bytes, as the first 17 rows of tiles of its picture, for as long as nothing else is wanted:
;     0 "AO", 2 what this is, 4 a word that makes all the words add up to 0, 6 how many games, 8 which one is picked,
;     10 1 when it is a game's versions, 11 1 when that game, or the picked one, is a favourite, 12 and 13 where on the
;     cartridge its star goes, 16 two palettes of sixteen colours, 80 a word for each column of tiles: a bit for
;     each of them from the top, 1 for the second palette. 128 156 tiles, 12 across and 13 down. 5120 words, 64 bytes, 0
;     after the last, and with a shelf two more in the next 64: the player's name and the time. The rest zeros.
; What is wanted: 0 and up a game of the shelf, $8000 more to start it; the rest below. After a shelf before or after, a
; start or a B the block that comes is only an answer. The SNES then lets go of everything ($ffff), and it is the Game Boy's
; turn: it has the same menu as ever behind this one, does with that what the button does there, and when it next waits
; for a button it sends the shelf it is on (WANT_SHELF). Or WANT_GOING when a game starts: that needs an answer, for a few
; frames, and then the SNES waits for a screen of text with 255 letters of help, which says that the game is in place, and restarts
; the SGB. That sees the menu's cartridge then, not the game's, so it goes on taking commands after any game (sgb_game.asm).
; Behind the shelf the Game Boy also has screens of text (menus, lists). One goes over as WANT_TEXT, 512 bytes (snes_part.py has
; what is where), while a shelf is waited for; panel.asm draws it, and the buttons are then the Game Boy's: both of its pads have
; what is held, until there is a shelf again.
; `nmi` does everything seen, in the time between frames. The rest of the time is for taking rows (`take`), which
; the SGB's chip keeps for three rows' time only; a missed one is taken from the next frame.
WANT_BIG = $4000                ; added to a game: its picture as on the shelf, not as among versions
WANT_PICK = $6000               ; and up: that game is the picked one, before a button that has to do with it. The answer is empty.
                                ; $200 more when its bytes would be the same, as only raw buttons are
WANT_LETTERS = $7000
WANT_ONE = $7001                ; the two consoles, 26 tiles by 6
WANT_TWO = $7002
WANT_LAST = $7003               ; the last part of this program
WANT_BEFORE = $7010             ; the shelf before or after, and its first game's place
WANT_AFTER = $7011
WANT_SHELF = $7012              ; the shelf it is on
WANT_GOING = $7013              ; a game starts
WANT_BACK = $7014               ; B
WANT_TEXT = $7015               ; a screen of text
WANT_START = $7016
WANT_SELECT = $7017
WANT_HELD = $7018               ; Select, for a second
WANT_LEAVE = $701a              ; it is to be the Game Boy's again
WANT_LETTER = $7020             ; and up: to the first game with this letter
WANT_NOTHING = $7fff
HELLO = $5aa5

; the direct page, at 1e00
last = $00                      ; what 6000 said
expect = $01                    ; the row to come
dest = $02                      ; where the block goes, in bank 7f
asked = $04
got = $06                       ; where a block is that is whole, and 1 more; nmi puts it back to 0
source = $08                    ; words to draw, bank 7f
strip = $0a                     ; where, bank 7e
x_at = $0c
column = $0e
factor = $10
t0 = $12
t1 = $14
t2 = $16
title_for = $18                 ; the game the title is of
title_state = $1a               ; 0 nothing to do, 1 to be drawn, 2 to be sent
name_state = $1c
; nmi's own
slot_want = $20                 ; five words each
slot_state = $2a                ; 0 wanted, 1 here, 2 half sent, 3 sent, 4 on the shelf, 5 no game
slot_column = $34
slot_clear = $3e                ; the column to be cleared, or -1
games = $48
game = $4a
slot = $4c                      ; twice its number
at_column = $4e
offset = $50                    ; how far there is to go, in pixels
asking = $52                    ; the slot asked for, -1 none, -2 a shelf
shelf_wanted = $54
clear_all = $56
pad = $58
pad_new = $5a
held_for = $5c
mode = $5e                      ; 0 the shelf, 2 going in, 4 waiting for the game, 6 off to the Game Boy, 8 a screen of text, 10 the letters
sunk = $60
speed = $62
bright = $64
theme = $66
console = $68
n0 = $6a
n1 = $6c
n2 = $6e
frames = $70
in_versions = $74
turn = $78                      ; the picked one's place, 0 to 2: any three next to each other have palettes of their own
slot_turn = $7a                 ; five words
built = $84                     ; 2 and twice the slot whose part of the map is ready at MAP
to_build = $86
recolour = $88                  ; the console's palette is to be sent
at_x = $8c                      ; for `words_more`, and how many letters there were
at_y = $8e
letting_go = $76                ; frames until all is let go after WANT_GOING
n3 = $72                         ; not nmi's: where the block being added up is
; panel.asm's
text_new = $90                  ; there is one to be drawn
text_seq = $92                  ; the number of the last
text_age = $94                  ; frames since it was last there
panel_on = $96                  ; 0 none, 1 text, 2 the letters
panel_up = $98                  ; for nmi: 1 lines of it to send and then the map, 2 only the map
up_row = $9a                    ; those lines, eight at a time
up_end = $9c
panel_shut = $9e                ; it is to go
settings_was = $a0              ; c136 and c137 as they last came
is_up = $dc                     ; the game is in place, or has started
told = $de                      ; the game that the Game Boy has as the picked one
position = $e0                  ; offset in 128ths, how much it changes in a frame, and the steps still to do
velocity = $e2
owed = $e4
lean = $e6                      ; versions.asm's: more to the scroll
alone = $e8                     ; 1 the big picture is to come, to alone_slot, 2 it is there
alone_slot = $ea
wide = $ec                      ; for `put_map`: all twelve columns, among versions
rows_left = $ee
height = $f0                    ; `raised`, for `build`
letters_most = $f2              ; that `words` draws
names_at = $f4                  ; frames, for names that go by
names_long = $f6                ; some do
viewing = $f8                   ; view.asm is to have it all
view_nmi = $fa                  ; and what runs between frames then
look = $a2                      ; the theme's colours are to be sent
GAP = 14                        ; columns from a cartridge to the next
STORE = $2000                   ; the slots' blocks in bank 7f: here and each $2000 after
LETTERS = $d000                 ; bank 7f
TITLE = $c000                   ; bank 7e
NAME = $c400
MAP = $cc00                     ; 12 columns of 13 words
CONSOLES = $d800                ; bank 7f: their palettes
WORDS = 5120                    ; in a block
BGMAP = $7800                   ; bank 7e: the words' layer, as it is to be
NO_TILE = $23ff

    .a8
    .i16
start:
    sei
    clc
    xce
    rep #$38
    ldx #$1dff
    txs
    lda #$1e00
    tcd
    sep #$20
    lda #0
    pha
    plb
    stz $4200
    stz $420c
    lda #$80
    sta $2100
    lda #$91                    ; two pads, the Game Boy running at its usual speed
    sta $6003
    lda #<HELLO
    sta $6004
    lda #>HELLO
    sta $6005
    ldx #$1fe                   ; the direct page, and what split.asm has behind it
wipe:
    stz.b 0,x
    dex
    bpl wipe
    ldx #0                      ; the picture's registers: 0, twice over for those that take two
wipe_registers:
    stz $2101,x
    stz $2101,x
    inx
    cpx #$33
    bne wipe_registers
    ldx #0
registers:
    rep #$20
    lda.l settings,x            ; which, and what
    inx
    inx
    tay
    and #$00ff
    beq registers_set
    phx
    tax
    tya
    xba
    sep #$20
    sta $2100,x
    plx
    bra registers
registers_set:
    sep #$20
    lda #$ff                    ; the picture starts a line down: the console's last is on the last
    sta $210e
    sta $210e
    ldx #0                      ; all of video memory 0
    stx $2116
    lda #$80
    sta $2115
    ldx #$1809                  ; words, and always the same one
    stx $4300
    ldx #zero-$7e0000
    stx $4302
    lda #^zero
    sta $4304
    ldx #0
    stx $4305
    lda #1
    sta $420b
    stz $2121
    ldx #512
wipe_colours:
    stz $2122
    dex
    bne wipe_colours
    ldx #8                      ; long enough for the Game Boy to see the hello
hello:
    jsr next_frame
    dex
    bne hello
    rep #$20
    lda #WANT_LETTERS
    ldx #0
    jsr fetch
    .a16
    ldx #128                    ; out of the way of the rest
    ldy #LETTERS
    lda #1151
    phb
    mvn $7f,$7f
    plb
    ldx #1280                   ; and the rest of this program
    ldy #more-$7e0000
    lda #3839
    phb
    mvn $7f,$7e
    plb
    jsr star_tiles
    .a16
    lda #WANT_ONE
    jsr fetch
    .a16
    lda #$5000
    ldx #CONSOLES
    jsr put_console
    .a16
    lda #WANT_TWO
    jsr fetch
    .a16
    lda #$5a00
    ldx #CONSOLES+32
    jsr put_console
    .a16
    lda #$6400                  ; the consoles' maps, in palette 1
    ldx #$2401                  ; in front of the star of a cartridge that goes in
    jsr console_map
    .a16
    lda #$6800
    ldx #$24a1
    jsr console_map
    .a16
    lda #WANT_LAST
    jsr fetch
    .a16
    ldx #128
    ldy #last_part-$7e0000
    lda #4991
    phb
    mvn $7f,$7e
    plb
    lda #42
    sta.b letters_most
    inc.b recolour
    inc.b look
    jsr plain_map               ; the words' layer: title and name
    .a16
    jsr send_map
    .a16
    lda #-1                     ; no shelf yet: there is one to come
    sta.b title_for
    ldx #8
no_slots:
    sta.b slot_want,x
    sta.b slot_clear,x
    dex
    dex
    bpl no_slots
    ldx #5
    stx.b slot_state
    stx.b slot_state+2
    stx.b slot_state+4
    stx.b slot_state+6
    stx.b slot_state+8
    lda #-2
    sta.b asking
    sta.b shelf_wanted
    sta.b console
    sta.b text_seq
    stz.b dest
    stz.b got
    jsr our_part
    .a16
    sep #$20
    lda $4210
    lda #$81
    sta $4200

take:                           ; for ever: the rows of the Game Boy's picture as they come
    .a8
    .i16
    lda.b viewing
    beq not_viewing
    ldx.b dest
    jmp view
not_viewing:
    ldx.b got
    bne no_row
    lda $6000
    cmp $6000
    bne take
    cmp.b last
    beq no_row
    jsr row
    bra take
no_row:
    lda.b panel_up              ; the last is on its way yet
    bne no_panel
    lda.b panel_shut
    beq stays_open
    jsr shut_panel
    .a8
    bra take
stays_open:
    lda.b text_new
    beq no_panel
    jsr draw_text
    .a8
    jmp take
no_panel:
    lda.b title_state
    cmp #1
    beq draw_title
    lda.b name_state
    cmp #1
    bne take
    lda #3                      ; being drawn: if it is 1 again by the end, once more
    sta.b name_state
    lda.b in_versions
    beq draw_name
    jsr draw_head
    .a8
    bra name_drawn
draw_name:
    rep #$20
    lda #WORDS                  ; the shelf's name is still where it came
    sta.b source
    lda #NAME
    jsr words
    .a8
    rep #$20                    ; the player's name on the left, and the time on the right
    lda #WORDS+64
    sta.b source
    lda #4
    sta.b at_x
    lda #NAME
    jsr words_more
    .a8
    rep #$20
    lda.b source                ; the time is behind the name's 0
    sec
    adc.b at_y
    sta.b source
    lda #222
    sta.b at_x
    lda #NAME
    jsr words_more
    .a8
name_drawn:
    lda.b name_state
    lsr
    beq name_again
    dec.b name_state
name_again:
    jmp take
draw_title:
    lda #3
    sta.b title_state
    lda.b in_versions
    beq one_title
    jsr draw_names
    .a8
    bra title_drawn
one_title:
    rep #$20
    lda.b slot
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
title_drawn:
    lda.b title_state
    lsr
    beq title_again
    dec.b title_state
title_again:
    jmp take

row:                            ; a = what 6000 says now: the row before is whole
    .a8
    .i16
    xba
    lda.b last
    xba
    sta.b last
    xba
    pha
    and #3
    sta $6001
    ldx.b asking                ; the last block goes on coming: only what is waited for may be written, as rows can be missed
    inx
    bne is_awaited
    pla
    stz.b expect
    rts
is_awaited:
    pla
    lsr
    lsr
    lsr
    beq first_row
    cmp.b expect
    beq wanted_row
    stz.b expect
    rts
first_row:
    stz.b expect
wanted_row:
    jsr copy_row
    .a8
    lda.b expect
    inc
    sta.b expect
    cmp #17
    beq whole
    cmp #2                      ; all there is of a text
    bne more_rows
    lda.b asking
    cmp #$fe
    bne more_rows
    jmp text_here
more_rows:
    rts
copy_row:                       ; a, to its place in the block
    .a8
    rep #$20
    and #$00ff
    asl
    tax
    lda.l row_at,x
    clc
    adc.b dest
    sta $2181
    lda #$8008                  ; from one place to 2180
    sta $4310
    lda #$7800
    sta $4312
    lda #320
    sta $4315
    sep #$20
    lda #1
    sta $2183
    stz $4314
    lda #2
    sta $420b
    rts
whole:
    stz.b expect
    ldx.b dest
    stx.b n3
    rep #$20
    lda.l $7f0000,x
    cmp #$4f41                  ; "AO"
    bne not_it
    lda.l $7f0002,x
    cmp.b asked
    beq is_it
    cmp #WANT_LEAVE             ; can come in place of a shelf
    beq for_shelf
    cmp #WANT_VIEW
    beq for_shelf
    cmp #WANT_GOING
    bne not_it
for_shelf:
    lda.b asked
    cmp #WANT_SHELF
    bne not_it
is_it:
    phb
    pea $7f7f
    plb
    plb
    lda #0
    ldy #340
add_up:                         ; eight words at a time
    clc
    adc 0,x
    clc
    adc 2,x
    clc
    adc 4,x
    clc
    adc 6,x
    clc
    adc 8,x
    clc
    adc 10,x
    clc
    adc 12,x
    clc
    adc 14,x
    pha
    txa
    clc
    adc #16
    tax
    pla
    dey
    bne add_up
    plb
    cmp #0
    bne not_it
    ldx.b n3
    inx
    stx.b got
not_it:
    sep #$20
    lda $6000                   ; that took a while
    sta.b last
    rts
row_at:
    dw 0,320,640,960,1280,1600,1920,2240,2560,2880,3200,3520,3840,4160,4480,4800,5120

ask:                            ; for a
    .a16
    .i16
    sta.b asked
    sep #$20
    sta $6004
    xba
    sta $6005
    rep #$20
    rts

our_part:                       ; it is the Game Boy's turn
    .a16
    .i16
    lda #WANT_SHELF
    sta.b asked
    lda #$ffff
    sta $6004
    rts

fetch:                          ; a, to 7f:0000, and wait for it: only while nothing else runs
    .a16
    .i16
    stz.b dest
    stz.b got
    jsr ask
    .a16
    sep #$20
fetching:
    lda $6000
    cmp $6000
    bne fetching
    cmp.b last
    beq fetching
    jsr row
    .a8
    lda.b got
    beq fetching
    rep #$20
    rts

next_frame:
    .a8
    lda $4212
    bmi next_frame
in_picture:
    lda $4212
    bpl in_picture
    rts

put_console:                    ; from 7f:0000: a = its tiles, x = where its colours are kept, in bank 7f
    .a16
    .i16
    clc
    adc #16                     ; tile 0 is clear
    sta $2116
    phx
    lda #128
    ldy #4992
    jsr to_tiles
    .a16
    ply
    ldx #16
    lda #31
    phb
    mvn $7f,$7f
    plb
    rts

to_tiles:                       ; y bytes from a in bank 7f to video memory
    .a16
    .i16
    sta $4302
    sty $4305
    lda #$1801
    sta $4300
    sep #$20
    lda #$7f
    sta $4304
    lda #$80
    sta $2115
    lda #1
    sta $420b
    rep #$20
    rts
to_colours:                     ; y bytes from x in bank 7f
    .a16
    .i16
    stx $4302
    sty $4305
    lda #$2200
    sta $4300
    sep #$20
    lda #$7f
    sta $4304
    lda #1
    sta $420b
    rep #$20
    rts

console_map:                    ; a = the map, x = the first tile
    .a16
    .i16
    clc
    adc #$02c3                  ; row 22, column 3
    sta.b n0
    ldy #6
console_row:
    lda.b n0
    sta $2116
    clc
    adc #32
    sta.b n0
    lda #26
    sta.b n1
console_cell:
    stx $2118
    inx
    dec.b n1
    bne console_cell
    dey
    bne console_row
    rts
new_shelf:                      ; its block is at 7f:0000
    .a16
    .i16
    lda.l $7f0006
    sta.b games
    lda.l $7f0008
    sta.b game
    sta.b told
    lda.l $7f000a
    and #$00ff
    stz.b opening
    stz SPLIT_SEND
    cmp.b in_versions
    beq same_kind
    sta.b in_versions
    inc.b panel_shut            ; the title's place in the map has other colours
    cmp #0
    beq same_kind
    jsr will_open
    .a16
    bcs opens
same_kind:
    jsr opens_not
    .a16
opens:
    stz.b alone
    stz.b names_at
    jsr lean_is
    .a16
    sta.b lean
    stz.b offset
    stz.b position
    stz.b velocity
    stz.b owed
    stz.b turn
    stz.b to_build
    lda #1
    sta.b name_state
    eor.b opening
    sta.b clear_all
    lda #-1
    sta.b title_for
    sta.b asking
    ldx #8
new_slot:
    lda #-1
    sta.b slot_clear,x
    txa                         ; from the picked one's slot
    sec
    sbc.b slot
    bpl step_from
    clc
    adc #10
step_from:
    phx
    tax
    lda.l steps,x
    plx
    jsr assign
    .a16
    dex
    dex
    bpl new_slot
    lda.b opening
    beq no_held
    ldx SPLIT_HELD              ; the big one is there yet
    jmp no_game
no_held:
    rts
steps:                          ; from the one picked, for slots 0 to 4
    dw 0,1,2,-2,-1

assign:                         ; slot x is for the game a from the one picked, which is at at_column
    .a16
    .i16
    sta.b n0
    stz.b slot_state,x
    stz.b built
    clc                         ; its place, of three
    adc.b turn
place_low:
    bpl place_high
    clc
    adc #3
    bra place_low
place_high:
    cmp #3
    bcc place_is
    sbc #3
    bra place_high
place_is:
    sta.b slot_turn,x
    lda.b n0
    asl                         ; 14 times
    sta.b n1
    asl
    asl
    ldy.b in_versions
    bne ten_times
    asl
    sec
    sbc.b n1
    bra columns_on
ten_times:
    clc
    adc.b n1
columns_on:
    clc
    adc.b at_column
    and #63
    sta.b slot_column,x
    lda.b games
    beq no_game
    cmp #2
    bcs two_games
    lda.b n0
    bne no_game
two_games:
    lda.b options               ; wrapping is off, or all are seen: nothing past the ends
    ora.b in_versions
    lsr
    lda.b game
    bcc wraps
    clc
    adc.b n0
    bmi no_game
    cmp.b games
    bcs no_game
    bra has_game
wraps:
    clc
    adc.b n0
game_low:
    bpl game_high
    clc
    adc.b games
    bra game_low
game_high:
    cmp.b games
    bcc has_game
    sbc.b games
    bra game_high
has_game:
    sta.b slot_want,x
    rts
no_game:
    lda #-1
    sta.b slot_want,x
    lda #5
    sta.b slot_state,x
    rts

; ---- the words, six pixels a letter, in the middle of 256
words:                          ; at 7f:source, to 7e:a, in the middle; back with a of 8 bits
    .a16
    .i16
    ldx #-1
    stx.b at_x
    sta.b strip
    tax
    ldy #512
    lda #0
wipe_words:
    sta.l $7e0000,x
    inx
    inx
    dey
    bne wipe_words
    lda.b strip
words_more:                     ; from at_x, with what is there
    .a16
    .i16
    sta.b strip
    phb
    pea $7f7f
    plb
    plb
    ldy #0
    sep #$20
how_long:
    lda (source),y
    beq end_of_words
    iny
    cpy.b letters_most
    bne how_long
end_of_words:
    rep #$20
    sty.b at_y
    lda.b at_x
    bpl has_x
    tya                         ; 128 less 3 for each
    asl
    clc
    adc.b at_y
    eor #$ffff
    adc #129
has_x:
    sta.b x_at
    ldy #0
letter:
    lda (source),y
    and #$00ff
    beq words_done
    cpy.b letters_most
    beq words_done
    phy
    sec
    sbc #32
    asl                         ; 12 bytes a letter
    asl
    sta.b t0
    asl
    adc.b t0
    adc #LETTERS
    tay
    lda.b x_at                  ; 16 bytes a tile
    and #$01f8
    asl
    adc.b strip
    tax
    lda.b x_at
    and #7
    sta.b t1
    lda.b x_at
    adc #6
    sta.b x_at
    phx
    ldx.b t1
    lda.l powers,x
    plx
    sep #$20
    sta.l $004202
    lda #2                      ; from the third line of the first row of tiles
    sta.b t0
    inx
    inx
    inx
    inx
    lda #12
    sta.b t2
letter_line:
    lda 0,y
    iny
    asl
    sta.l $004203
    inc.b t0
    nop
    nop
    lda.l $004217
    ora.l $7e0000,x
    sta.l $7e0000,x
    lda.l $004216
    ora.l $7e0010,x
    sta.l $7e0010,x
    inx
    inx
    lda.b t0
    cmp #8
    bne same_tiles
    rep #$20                    ; on to the row below
    txa
    clc
    adc #496
    tax
    sep #$20
same_tiles:
    dec.b t2
    bne letter_line
    rep #$20
    ply
    iny
    bra letter
words_done:
    plb
    sep #$20
    rts
powers:
    db 128,64,32,16,8,4,2,1

; ---- between frames
nmi:
    rep #$30
    .a16
    .i16
    pha
    phx
    phy
    phb
    phd
    lda #$1e00
    tcd
    sep #$20
    lda #0
    pha
    plb
    lda $4210
    lda.b viewing
    beq nmi_shelf
    jmp (view_nmi+$1e00)        ; pan.asm's, or box.asm's
nmi_shelf:
    rep #$20                    ; where the shelf is: the picked one is at column 10
    lda.b at_column
    asl
    asl
    asl
    clc
    adc.b offset
    clc
    adc.b lean
    sec
    sbc #80
    sep #$20
    sta $210f
    xba
    sta $210f
    rep #$20
    lda #0
    sec
    sbc.b sunk
    sep #$20
    sta $2110
    xba
    sta $2110
    ldx #$1700                  ; all is seen
    lda.b panel_up
    beq panel_whole
    lda.b blink
    beq panel_whole
    ldx #$1300
panel_whole:
    lda.b mode
    beq seen
    cmp #8
    bcs seen
    ldx #$1302                  ; but only the picked one while it goes in, and no title until it is in
    cmp #4
    bne seen
    ldx #$1702
seen:
    rep #$20
    txa
    sep #$20
    sta $212e
    xba
    sta $212c
    lda.b console
    asl
    asl
    adc #$64
    sta $2107
    lda.b bright
    sta $2100
    rep #$20
    jsr send_stars
    .a16
    jsr job
    .a16
    jsr answers
    .a16
    jsr think
    .a16
    jsr build
    .a16
    jsr stars
    .a16
    inc.b frames
nmi_over:
    rep #$30
    pld
    plb
    ply
    plx
    pla
    rti

job:                            ; one thing for video memory a frame, the most seen first
    .a16
    .i16
    lda.b recolour
    beq no_recolour
    stz.b recolour
    lda.b console
    beq first_colours
    lda #32
first_colours:
    clc
    adc #CONSOLES
    tax
    sep #$20
    lda #16
    sta $2121
    rep #$20
    ldy #32
    jmp to_colours
no_recolour:
    lda.b look
    beq no_look
    jmp send_look
no_look:
    lda.b panel_up
    beq no_panel_up
    jmp panel_job
no_panel_up:
    lda.b clear_all
    beq no_clear_all
    stz.b clear_all
    lda #$7000
    sta $2116
    lda #$1809
    sta $4300
    lda #zero-$7e0000
    sta $4302
    lda #4096
    sta $4305
    sep #$20
    lda #^zero
    sta $4304
    lda #$80
    sta $2115
    lda #1
    sta $420b
    rep #$20
    rts
no_clear_all:
    lda SPLIT_SEND
    beq no_split
    jmp split_job
no_split:
    lda.b alone                 ; the others are to go at once
    bne clear_now
    lda.b offset                ; one that leaves is still seen, and its colours are for the one that comes
    clc
    adc #48
    cmp #97
    bcs not_clear_yet
clear_now:
    ldx #8
any_clear:
    lda.b slot_clear,x
    bmi not_clear
    pha
    lda #-1
    sta.b slot_clear,x
    pla
    stz.b wide
    ldx #zero-$7e0000
    ldy #$1809                  ; the same word all the time
    jmp put_map
not_clear:
    dex
    dex
    bpl any_clear
not_clear_yet:
    lda.b title_state
    cmp #2
    bne no_title
    lda.b opening
    bne no_title
    stz.b title_state
    lda #TITLE
    ldx #$31c0
    bra send_words
no_title:
    lda.b name_state
    cmp #2
    bne no_name
    stz.b name_state
    lda #NAME
    ldx #$33c0
send_words:
    stx $2116
    sta $4302
    lda #1024
    sta $4305
    lda #$1801
    sta $4300
    sep #$20
    lda #$7e
    sta $4304
    lda #$80
    sta $2115
    lda #1
    sta $420b
    rep #$20
    rts
no_name:
    ldy #0                      ; the picked one first
any_slot:
    jsr slot_near
    .a16
    lda.b slot_state,x
    beq not_this
    cmp #4
    bcs not_this
    cmp #3
    bne half
    lda.b opening               ; split.asm has them
    bne not_this
    cpy #6                      ; only the three in the middle, on a shelf
    bcc in_middle
    lda.b in_versions
    beq not_this
in_middle:
    jsr is_seen
    .a16
    bcc not_this
    cpy #0
    beq place_it
    lda.b offset
    clc
    adc #48
    cmp #97
    bcs not_this
place_it:
    jmp to_shelf
half:
    pha                         ; half its tiles
    inc.b slot_state,x
    lda.l slot_tiles,x
    sta.b n0
    txa
    xba
    asl
    asl
    asl
    asl
    adc #STORE+128
    sta.b n1
    pla
    dec
    beq first_half
    lda.b n0
    clc
    adc #1248
    sta.b n0
    lda.b n1
    adc #2496
    sta.b n1
first_half:
    lda.b n0
    sta $2116
    lda.b n1
    ldy #2496
    jmp to_tiles
not_this:
    iny
    iny
    cpy #10
    bne any_slot
    rts
to_shelf:
    txa
    inc
    inc
    cmp.b built
    beq is_built
    sta.b to_build              ; `build` makes it once the picture is under way
    rts
is_built:
    stz.b built
    inc.b slot_state,x
    phx
    jsr slot_colours
    .a16
    plx
    lda.b alone
    sta.b wide
    lda.b slot_column,x
    ldx #MAP
    ldy #$1801
put_map:                        ; 12 columns from x in bank 7e, y how: at column a
    .a16
    .i16
    sta.b n0
    lda #26
    sta.b n1
    lda #$7080                  ; from row 4
    sta.b n2
    lda #12
    sta.b rows_left
    lda.b in_versions
    beq map_place
    lda #28                     ; a row more on top, for the chosen one
    sta.b n1
    lda #$7060
    sta.b n2
    lda.b wide
    bne map_place
    lda #10                     ; the first column and the last are empty, and others' are there
    sta.b rows_left
    inc.b n0
    cpy #$1801
    bne map_place
    txa
    clc
    adc #28
    tax
map_place:
    sty $4300
    stx $4302
    sep #$20
    lda #$7e
    sta $4304
    lda #$81                    ; down the columns
    sta $2115
    rep #$20
    ldx.b rows_left
map_column:
    lda.b n0
    and #31
    ora.b n2
    pha
    lda.b n0
    and #32
    beq near_half
    pla
    clc
    adc #$400
    bra far_half
near_half:
    pla
far_half:
    sta $2116
    inc.b n0
    lda.b n1
    sta $4305
    sep #$20
    lda #1
    sta $420b
    rep #$20
    dex
    bne map_column
    rts

slot_colours:                   ; of slot x
    .a16
    lda.b slot_turn,x
    asl
    asl
    asl
    asl
    asl
    adc #32
    sep #$20
    sta $2121
    rep #$20
    txa
    xba
    asl
    asl
    asl
    asl
    adc #STORE+16
    tax
    ldy #64
    jmp to_colours
build:                          ; out of the time between frames: the map's part for a slot
    .a16
    .i16
    ldx.b to_build
    beq nothing_to_build
    stz.b to_build
    stx.b built
    dex
    dex
    jsr raised
    .a16
    sta.b height
    lda #12
    sta.b rows_left
    lda.b slot_turn,x           ; palettes 2 and 3, 4 and 5 or 6 and 7
    asl
    xba
    asl
    asl
    adc #$0800
    adc.l slot_first,x
    sta.b n0
    txa
    xba
    asl
    asl
    asl
    asl
    adc #STORE+80
    sta.b n2                    ; the columns' words
    ldy #0
build_column:
    tyx
    phx
    ldx.b n2
    lda.l $7f0000,x
    inx
    inx
    stx.b n2
    plx
    sta.b n1
    lda.b height
    cmp #1
    bne no_row_above
    lda #0
    sta.l $7e0000+MAP,x
    inx
    inx
no_row_above:
    lda.b n0
    ldy #13
build_cell:
    lsr.b n1
    bcc first_palette
    ora #$0400
first_palette:
    sta.l $7e0000+MAP,x
    inx
    inx
    and #$fbff
    clc
    adc #12
    dey
    bne build_cell
    lda.b height
    cmp #2
    bne no_row_below
    lda #0
    sta.l $7e0000+MAP,x
    inx
    inx
no_row_below:
    txy
    inc.b n0
    dec.b rows_left
    bne build_column
nothing_to_build:
    rts

slot_near:                      ; x = the slot y/2 from the middle: here, right, left, 2 right, 2 left
    .a16
    .i16
    tyx
    lda.l nearest,x
    clc
    adc.b slot
    cmp #10
    bcc slot_in
    sbc #10
slot_in:
    tax
    rts
nearest:
    dw 0,2,8,4,6
slot_tiles:                     ; words of video memory: 16 tiles are left clear, then 156 each
    dw $0100,$0ac0,$1480,$1e40,$2800
slot_first:                     ; and as the map has them
    dw $0010,$00ac,$0148,$01e4,$0280

answers:                        ; what came, and what to ask for next
    .a16
    .i16
    ldx.b got
    beq ask_more
    dex                         ; what was asked for may have changed as it was being added up
    cpx.b dest
    bne taken
    lda.b asking
    cmp #-2
    bne not_shelf
    lda.l $7f0002,x
    cmp #WANT_SHELF
    beq is_shelf
    stz.b got
    cmp #WANT_LEAVE
    bne not_leave
    ldx #6
    stx.b mode
    rts
not_leave:
    cmp #WANT_VIEW
    bne not_view
    inc.b viewing               ; `take` goes there
    stz.b mode
    rts
not_view:
    cmp #WANT_GOING
    beq going
    cmp.b asked
    bne answers_done
    cmp #WANT_LETTERS
    bcc pick_known
    jmp our_part
pick_known:
    lda.b game
    sta.b told
    bra taken
going:
    lda.b mode                  ; the same block goes on coming
    beq goes
    cmp #8
    bne answers_done
    inc.b panel_shut
goes:
    lda #WANT_NOTHING-1
    sta $6004
    lda #12
    sta.b letting_go
    stz.b shelf_wanted
    ldx #2
    stx.b mode
    stz.b speed
answers_done:
    rts
is_shelf:
    jsr came_back
    .a16
    bcs same_shelf              ; but the picked one may be a favourite now
    jsr new_shelf
    .a16
same_shelf:
    stz.b shelf_wanted
    bra taken
not_shelf:
    tax
    bmi taken
    txy
    ldx.b dest
    lda.l $7f0002,x
    cmp.b asked
    bne taken
    tyx
    lda.b slot_state,x
    bne taken
    inc.b slot_state,x
    lda.b in_versions
    beq taken
    lda #1
    sta.b title_state
taken:
    lda #-1
    sta.b asking
    stz.b got
ask_more:
    lda.b mode                  ; a game starts: nothing more
    bne answers_done
    lda.b name_state            ; that is drawn from where the next shelf would come
    bne no_shelf
    lda.b shelf_wanted
    beq no_shelf
    ldx #-2
    cpx.b asking
    beq asked_already
    stx.b asking
    stz.b dest
    bit #$8000                  ; a start says which
    bne asks_shelf
    ldx.b game
    cpx.b told
    beq asks_shelf
    txa
    ora #WANT_PICK
    sta.b n0
    and #$00ff
    cmp #>WANT_PICK
    beq pick_again
    lda.b n0
    jmp ask
pick_again:
    lda.b n0
    ora #$0200
asks_shelf:
    jmp ask
no_shelf:
    lda.b asking
    bpl asked_already
    ldy #0
ask_slot:
    jsr slot_near
    .a16
    lda.b slot_state,x
    bne here_already
    stx.b asking
    txa
    xba
    asl
    asl
    asl
    asl
    adc #STORE
    sta.b dest
    lda.b slot_want,x
    ldy.b alone
    beq asks_it
    ora #WANT_BIG
    cmp #$4040                  ; the same on both pads would be buttons
    bne asks_it
    ora #$0200
asks_it:
    jmp ask
here_already:
    iny
    iny
    cpy #10
    bne ask_slot
asked_already:
    rts

think:                          ; the pad, and what moves
    .a16
    .i16
    sep #$20
pad_busy:
    lda $4212
    lsr
    bcs pad_busy
    rep #$20
    lda.b pad
    eor #$ffff
    and $4218
    sta.b pad_new
    lda $4218
    sta.b pad
    ldx.b slot                  ; the title, once its game is here
    lda.b slot_state,x
    beq no_new_title
    lda.b slot_want,x
    cmp.b title_for
    beq no_new_title
    sta.b title_for
    lda #1
    sta.b title_state
no_new_title:
    lda.b letting_go
    beq all_let_go
    dec.b letting_go
    bne all_let_go
    lda #$ffff
    sta $6004
all_let_go:
    ldx.b mode
    jmp (modes,x)
modes:
    dw shelf_mode,sink_mode,wait_mode,leave_mode,text_mode,letters_mode

shelf_mode:
    .a16
    .i16
    lda.b bright
    cmp #15
    bcs lit
    lda.b shelf_wanted          ; dark until there is something to see
    bne lit
    ldx.b slot
    ldy.b slot_state,x
    cpy #4
    bcc lit
    inc.b bright
lit:
    jsr glide
    .a16
    jsr names_tick
    .a16
    lda.b opening
    beq not_opening
    jmp split_step
not_opening:
    lda.b alone
    beq shelf_buttons
    jmp alone_step
shelf_buttons:
    lda.b pad_new
    bit #$1000                  ; Start: the menu
    beq not_start
    ldx #WANT_START
    bra shelf_turn
not_start:
    jsr holds                   ; Select, and either of the two held
    .a16
    lda.b pad_new
    bit #$0040                  ; X: the theme
    beq not_theme
    jsr next_theme
    .a16
not_theme:
    lda.b pad_new
    bit #$4000                  ; Y: the console
    beq not_console
    lda.b console
    eor #1
    sta.b console
    inc.b recolour
not_console:
    lda.b pad_new
    bit #$0820                  ; L and R, or up and down: the shelf
    beq not_before
    ldx #WANT_BEFORE
    bra shelf_turn
not_before:
    bit #$0410
    beq not_after
    ldx.b in_versions           ; down starts one of those
    bne press_a
    ldx #WANT_AFTER
shelf_turn:
    lda.b shelf_wanted
    bne not_after
    stx.b shelf_wanted
    stz.b owed
    rts
not_after:
    lda.b shelf_wanted
    bne nothing
    ldx.b slot
    lda.b pad_new
    bpl not_b
    lda.b in_versions           ; B
    beq not_in
    lda #WANT_BACK
    sta.b shelf_wanted
    jmp will_close
not_b:
    and #$0080                  ; A
    beq not_in
press_a:
    ldx.b slot
    lda.b offset                ; as good as there
    clc
    adc #8
    cmp #17
    bcs not_in
    lda.b slot_state,x
    cmp #4
    bne not_in
    lda.b in_versions
    beq start_it
    jmp start_one
start_it:
    lda.b game
    ora #$8000
    sta.b shelf_wanted
    stz.b owed
    stz.b position
    stz.b velocity
    stz.b offset
    rts
not_in:
    lda.b pad
    and #$0300
    beq let_go
    inc.b held_for
    lda.b pad_new
    and #$0300
    bne first_step
    lda.b held_for              ; held: after 24 frames, and every 12 from then on
    cmp #24
    bcc owed_step
    lda #12
    bra one_more
first_step:
    lda #0
one_more:
    sta.b held_for
    lda.b pad
    bit #$0100
    beq one_left
    inc.b owed
    bra owed_step
one_left:
    dec.b owed
    bra owed_step
let_go:
    stz.b held_for
owed_step:                      ; the steps that were asked for, as soon as the one that left last is gone
    lda.b owed
    beq nothing
    lda.b offset
    clc
    adc #40
    cmp #81
    bcs nothing
    lda.b games
    cmp #2
    bcs may_step
    stz.b owed
nothing:
    rts
may_step:
    lda.b owed
    bmi step_left
    dec.b owed
    lda #1
    ldx #4
    bra step
step_left:
    inc.b owed
    lda #-1
    ldx #6
step:                           ; a = 1 or -1, x = the slot that comes round, from the old middle
    sta.b n2
    lda.b options               ; to the other end, if it may
    ora.b in_versions
    lsr
    lda.b n2
    bcc step_free
    clc
    adc.b game
    bmi no_further
    cmp.b games
    bcc step_on
no_further:
    jmp past_end
step_on:
    lda.b n2
step_free:
    clc
    adc.b game
    bpl step_low
    lda.b games
    dec
step_low:
    cmp.b games
    bcc step_high
    lda #0
step_high:
    sta.b game
    ldy #112                    ; what is seen stays where it is for now
    lda #14
    ldx.b in_versions
    beq far_apart
    ldy #80
    lda #10
far_apart:
    bit.b n2
    bpl step_right
    eor #$ffff
    inc
    pha
    tya
    eor #$ffff
    inc
    tay
    pla
step_right:
    clc
    adc.b at_column
    and #63
    sta.b at_column
    lda.b n2                    ; 1 or -1
    clc
    adc.b turn
    bpl turn_low
    lda #2
turn_low:
    cmp #3
    bcc turn_high
    lda #0
turn_high:
    sta.b turn
    tya
    eor #$ffff
    sec
    adc.b offset
    sta.b offset
    tya                         ; and in 128ths
    asl
    asl
    asl
    asl
    asl
    asl
    asl
    eor #$ffff
    sec
    adc.b position
    sta.b position
    lda.b n2
    asl
    clc
    adc.b slot
    bpl slot_low
    lda #8
slot_low:
    cmp #10
    bcc slot_high
    lda #0
slot_high:
    sta.b slot
    lda.b n2                    ; the one two along from the new middle was the one behind
    asl
    pha
    asl
    clc
    adc.b slot
    bpl round_low
    clc
    adc #10
round_low:
    cmp #10
    bcc round_high
    sbc #10
round_high:
    tax
    lda.b slot_column,x
    sta.b slot_clear,x

    cpx.b asking
    bne not_asked
    lda #-1
    sta.b asking
not_asked:
    pla
    jsr assign
    .a16
    jsr stepped
    .a16
    lda.b n2                    ; the map is 64 across, which is room for four: the next one along is put there now
    asl
    clc
    adc.b slot
    bpl next_low
    lda #8
next_low:
    cmp #10
    bcc next_high
    lda #0
next_high:
    tax
    lda.b slot_state,x
    cmp #4
    bne nothing
    dec.b slot_state,x
    rts
    rts

sink_mode:
    .a16
    .i16
    jsr game_there
    .a16
    ldx.b speed
    lda.b options
    and #2
    beq goes_in
    ldx #26                     ; animation is off
goes_in:
    lda.l way_in,x
    and #$00ff
    sta.b sunk
    inx
    stx.b speed
    cpx #27
    bcc nothing
    ldx #4
    stx.b mode
    stz.b speed
    rts
wait_mode:                      ; for the game to be in place (panel.asm), or the Game Boy to start: the first of its six packets begins with f1
    .a16
    .i16
    inc.b speed
    jsr game_there
    .a16
    lda.b is_up
    bne game_is_up
    lda.b speed                 ; or it can't be started, and B goes back to the start
    cmp #300
    bcc still_waiting
    lda.b pad_new
    bpl still_waiting
game_is_up:
    ldx #6
    stx.b mode
still_waiting:
    rts
game_there:                     ; it can start before its cartridge is in
    .a16
    lda $6002
    lsr
    bcc no_packet
    lda $7000
    and #$00ff
    cmp #$00f1
    bne no_packet
    inc.b is_up
no_packet:
    rts
leave_mode:                     ; dark, then as if the SNES's Reset had been pressed
    .a16
    .i16
    dec.b bright
    bpl nothing
    sep #$20
    sei
    stz $4200
    stz $420c
    stz $420b
    lda #$80
    sta $2100
    lda #$ff                    ; the SGB's sound program goes back to the sound chip's own at this. Reset would
    sta $2140                   ; do that, but a jump can't, and the SGB waits for it for good
    ldx #0
no_sound_yet:
    dex
    beq sound_stopped           ; long enough
    lda #20
sound_wait:
    dec
    bne sound_wait
    lda $2140
    cmp #$aa
    bne no_sound_yet
    lda $2141
    cmp #$bb
    bne no_sound_yet
sound_stopped:
    ldx #6                      ; the jump is through the first bank, so it has to be from there
restart_byte:
    lda.l restart,x
    sta $1000,x
    dex
    bpl restart_byte
    lda #0
    pha
    plb
    rep #$20
    lda #0
    tcd
    jml $001000
restart:
    sep #$30
    sec
    xce
    jmp ($fffc)
    nop
zero:
    dw 0
settings:                       ; registers from 2100, and what is in them
    db $01,$02                  ; the stars' tiles: from 4000
    db $05,$09                  ; three layers, the letters on top
    db $08,$73                  ; the shelf's map, 64 by 64
    db $07,$64
    db $09,$6c                  ; the words'
    db $0b,$05                  ; tiles: the consoles at 5000, the shelf at 0, the words at 3000
    db $0c,$03
    db $23,$30                  ; only the middle of the shelf is seen while its window is used
    db $26,80,$27,175
    db $2c,$07
    db 0
