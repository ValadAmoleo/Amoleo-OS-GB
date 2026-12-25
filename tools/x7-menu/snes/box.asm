; A game's box in 3D, as the GBA menus' (common/slot_box.h): left and right turn it, up and down tilt it, R or A and L go
; nearer and away (box_zoom.asm) as far as the side in front by itself (pan.asm), B leaves. A block of its own (WANT_BOX), only sent for a box; its pictures are x7_snes_box.py's.
; It draws in work RAM. While it moves that is 88 dots by 88, shown by mode 7 as 192 by 192. At rest it is all 192 by 192, eight
; columns at a time, made into tiles for mode 3 in the other half of video memory; any button stops that.
; Both are drawn by `draw_slot`, column by column: a program of a load and a store for each row (`ROWCODE`) has where on the picture
; each row is, from the first; that is worked out anew for each few columns, right for the perspective every few rows.
; In work RAM the dots are as mode 7 wants its tiles, with the picture on its side, so that a column is in one piece.
WANT_BOX = $7004
BOX_PICTURE = $5030             ; its page 7
B_PAGE = $0900                  ; the direct page
RECIP = $0a00                   ; 2^23 over 160 to 640
TOPS = $0e00                    ; three times the top row of each of 192 columns, and then the rows past the bottom
CORNERS = $1280
RECORDS = $12a0                 ; three times what is known of a side: R_SIZE bytes from b_e on
R_SIZE = 52
COLOURS = $1380                 ; as they are to be
TINTS = $1580                   ; what a side's light makes of the 32 reds, greens and blues
ROWADDR = $1640                 ; where each row's part of ROWCODE is
POINTS = $17e0                  ; where on the picture some rows are, two words each
HALVES = $1820                  ; half the box each way, turned: nine words
SEEN = $1834                    ; the light each side has now, six words
INFO = $1840                    ; the first 16 bytes of the file
ROWCODE = $3400                 ; bank 7e
line_made = $3c00               ; eight dots, from g_c on, to a line of a tile: box_start.asm makes it
LINE = $7fe000                  ; the picture
SPREAD = $7f0000                ; bits spread over bytes, 2048 bytes
MADE = $7f0800                  ; tiles for mode 3
PLACES = $7f1000                ; and their map
SOURCES = $7f1800               ; the colours of the file
B_BLANK = 242                   ; mode 7's empty tile
; the direct page
b_angle = $00
b_pitch = $02
b_speed = $04
b_tilt = $06
b_frames = $08
b_held = $0a
b_new = $0c
b_was = $0e
m_a = $10
m_b = $12
m_0 = $14
m_1 = $16
v_0 = $18
v_2 = $1a
v_n = $1c
b_sharp = $1e                   ; 0 mode 7 is up, 1 mode 3
r_x = $20                       ; the box's three ways, b_across the screen, down it and into it
r_y = $26
r_z = $2c
s_a = $32
c_a = $34
s_p = $36
c_p = $38
b_columns = $3a
b_rows = $3c
b_step = $3e                    ; columns drawn with the same rows, less 1
b_e = $40                       ; at the first dot: how far in, and the two ways on the picture, high byte's last; 32 bits each
b_hx = $4c                      ; more of them for half a dot to the right
b_hy = $58                      ; and down
b_kp = $64
b_kq = $66
b_base = $68
b_bank = $6a
b_xl = $6c                      ; its columns
b_xr = $6e
b_slot = $70                    ; where in TOPS
b_face = $72
g_x = $74
g_n = $76
g_top = $78
g_end = $7a
g_log = $7c
g_segs = $7e
g_half = $80
g_c = $82                       ; as b_e: in the middle of these columns,
g_e = $8e                       ; at the left,
g_y = $9a                       ; more for the row,
g_d = $a6                       ; for some rows,
g_m = $b2                       ; and for the middle one
p_e = $be                       ; a place: those high words
p_p = $c4                       ; and where it is on the picture, in 256ths
p_q = $c6
g_pa = $c8
g_qa = $ca
g_sp = $cc
g_sq = $ce
g_dp = $d0
g_dq = $d2
c_p1 = $d4
c_q1 = $d6
c_base = $d8
c_to = $da
c_at = $dc
c_end = $de
c_go = $e0
c_stop = $e2
t_0 = $e4
t_1 = $e6
t_2 = $e8
t_3 = $ea
b_from = $ec                    ; for draw_slot: columns
b_to = $ee
b_slots = $f0
b_strip = $f2
b_tile = $f4
b_least = $f6
b_most = $f8
b_zero = $fa                    ; a 0 in the console's ROM
m_2 = $fc
m_3 = $fe
; more
MU = $1850                      ; how much smaller a side's nearness is than it could be, as shifts
NEAR = $1852
W_AXIS = $1854
W_SIGN = $1856
IS_REST = $1858
SHIFT_KC = $185a
SHIFT_KH = $185c
SHIFT_PH = $185e
SHIFT_PC = $1860
TIMES_F = $1862
FOCUS = $1864
STRIPE = $1866
E_XL = $1868
E_YL = $186a
E_XR = $186c
E_YR = $186e
E_WHERE = $1870
E_COUNT = $1872
DRAWN_A = $1874
DRAWN_P = $1876
I_0 = $1880                     ; eight dots of a row
MODE7 = $1890                   ; how much smaller the picture is than the screen
B_CLOSE = $1892
STARTED = $1894
ZERO_W = $1896
PRESSED = $1898                 ; what has been held at any time since the pads were last asked for
SINES = $1a00                   ; a quarter turn, and 1

org $7e2000
box_ready:                      ; box_start.asm goes on here, with everything in place but what the shelf's program is in the way of
    .a16
    .i16
    jsr exchange
    .a16
    stz RESETS
    lda STARTED
    bne box_back
    inc STARTED
    lda #24                     ; a little turned, so it reads as a box
    sta.b b_angle
    stz.b b_pitch
    bra box_whole
box_back:                       ; as it was, or square on to the side that came after
    lda $1e00+w_page
    cmp B_CLOSE
    beq box_starts
    asl
    tax
    lda.l angles,x
    sta.b b_angle
    lda.l pitches,x
    sta.b b_pitch
box_whole:
    jsr all_of_it
    .a16
box_starts:
    stz.b b_speed
    stz.b b_tilt
    stz.b b_sharp
    lda #117
    sta MODE7
    lda #-1
    sta.b b_was
    ldx #10                     ; no side has its light yet
no_light:
    sta SEEN,x
    dex
    dex
    bpl no_light
    jsr draw_moving
    .a16
    jsr show
    .a16

box_loop:
    .a16
    jsr box_pads
    .a16
    lda.b b_new
    bit #$8000
    beq not_leaving
    lda ZOOM
    cmp #256
    bne not_leaving
    jsr exchange
    .a16
    lda #$1e00
    tcd
    jmp view_over
not_leaving:
    lda.b b_frames
    beq some_frames
    cmp #7
    bcc frames_fit
    lda #6
    bra frames_fit
some_frames:
    inc
frames_fit:
    sta.b t_3
    stz.b b_frames
    jsr zooms
    .a16
    bcc not_closer
    jmp closer
not_closer:
    lda TURNS                   ; right and left; upside down the near side still goes the way of the button
    xba
    and #3
    asl
    tax
    lda.l turns,x
    ldy.b b_pitch
    cpy #129
    bcc not_over
    cpy #384
    bcs not_over
    eor #$ffff
    inc
not_over:
    ldx #b_speed
    jsr ease
    .a16
    lda TURNS
    xba
    lsr
    and #6
    tax
    lda.l tilts,x
    sta.b t_2
    ldx #b_tilt
    jsr ease
    .a16
    lda.b b_tilt
    jsr half_steps
    .a16
    clc
    adc.b b_pitch
    and #511
    sta.b b_pitch
    lda.b t_2
    ora.b b_tilt
    bne not_level
    lda.b b_pitch               ; let go nearly level and it settles level
    clc
    adc #10
    and #255
    cmp #21
    bcs not_level
    lda.b b_pitch
    clc
    adc #10
    and #256
    sta.b b_pitch
not_level:
    lda.b b_speed
    jsr half_steps
    .a16
    clc
    adc.b b_angle
    and #511
    sta.b b_angle
    cmp DRAWN_A
    bne moved
    lda.b b_pitch
    cmp DRAWN_P
    bne moved
    lda.b b_speed
    ora.b b_tilt
    ora MOVED
    bne moved
    lda.b b_sharp
    bne at_rest
    jsr draw_sharp
    .a16
    jmp box_loop
at_rest:
    jsr foot
    .a16
    jmp box_loop
moved:
    jsr draw_moving
    .a16
    jsr show
    .a16
    jmp box_loop

closer:                         ; x = twice the side: the picture of it
    .a16
    txa
    lsr
    sta B_CLOSE
    jsr exchange
    .a16
    lda B_CLOSE
    ldx #$1e00
    phx
    pld
    sta.b w_page
    jsr view_set
    .a16
    lda #1
    sta.b w_screen
    jmp view_load

angles:                         ; front, right, back, left, top, underside
    dw 0,384,256,128,0,0
pitches:
    dw 0,0,0,0,384,128
bits:
    dw 1,2,4,8,16,32
turns:                          ; none, right, left, both
    dw 0,6,-6,0
tilts:                          ; none, down, up, both
    dw 0,-6,6,0

ease:                           ; the word at x of this page goes to a, by t_3
    .a16
    sta.b t_0
    sec
    sbc.b 0,x
    beq eased
    bmi eases_down
    cmp.b t_3
    bcc ease_there
    lda.b 0,x
    clc
    adc.b t_3
    sta.b 0,x
    rts
eases_down:
    eor #$ffff
    inc
    cmp.b t_3
    bcc ease_there
    lda.b 0,x
    sec
    sbc.b t_3
    sta.b 0,x
    rts
ease_there:
    lda.b t_0
    sta.b 0,x
eased:
    rts
half_steps:                     ; a, -6 to 6, times t_3 over 2
    .a16
    sta.b t_0
    lda #0
    ldy.b t_3
half_step:
    clc
    adc.b t_0
    dey
    bne half_step
    cmp #$8000
    ror
    rts

facing:                         ; x = twice the side most toward us
    .a16
    ldx #0
    stz.b t_0
    ldy #0
facing_next:
    phx
    lda.l side_k,x
    tax
    lda.b r_z,x
    plx
    pha
    lda.l side_out,x
    asl                         ; a side that looks to more has it from the other end
    pla
    bcs faces_less
    eor #$ffff
    inc
faces_less:
    cmp #0
    bmi not_facing
    cmp.b t_0
    bcc not_facing
    sta.b t_0
    txy
not_facing:
    inx
    inx
    cpx #12
    bne facing_next
    tyx
    rts

box_pads:
    .a16
    lda $4212
    lsr
    bcs box_pads
    lda $4218
    sta.b b_held
    tsb PRESSED
    lda.b b_was
    eor #$ffff
    and PRESSED
    sta.b b_new
    stz PRESSED
    lda.b b_held
    sta.b b_was
    lda.b b_new                 ; let go again already: it counts once
    tsb.b b_held
    rts

exchange:                       ; the shelf's program, 8000 to bfff, and that part of the back's picture
    .a16
    ldx #$1ffe
exchange_on:
    lda.l $7e8000,x
    tay
    lda.l $7e4000,x
    sta.l $7e8000,x
    tya
    sta.l $7e4000,x
    lda.l $7ea000,x
    tay
    lda.l $7f2000,x
    sta.l $7ea000,x
    tya
    sta.l $7f2000,x
    dex
    dex
    bpl exchange_on
    rts

; ---- numbers
umul:                           ; m_a times m_b, to m_0 and m_1
    .a16
    sep #$20
    lda.b m_a
    sta $4202
    lda.b m_b
    sta $4203
    lda.b m_b+1
    nop
    ldx $4216
    sta $4203
    stx.b m_0
    lda.b m_a+1
    ldx $4216
    stx.b m_2
    sta $4202
    lda.b m_b
    sta $4203
    lda.b m_b+1
    nop
    ldx $4216
    sta $4203
    stx.b m_3
    rep #$20
    ldx $4216
    stx.b m_1
    lda.b m_0+1
    clc
    adc.b m_2
    sta.b m_0+1
    bcc umul_one
    lda.b m_1
    adc #$00ff
    sta.b m_1
    lda.b m_0+1
    clc
umul_one:
    adc.b m_3
    sta.b m_0+1
    bcc umul_two
    lda.b m_1
    adc #$00ff
    sta.b m_1
umul_two:
    rts
smul:                           ; both signed
    .a16
    jsr umul
    .a16
    lda.b m_1
    bit.b m_b
    bpl smul_on
    sec
    sbc.b m_a
    sta.b m_1
    bra smul_on
sumul:                          ; m_a signed, m_b not
    .a16
    jsr umul
    .a16
smul_on:
    lda.b m_1
    bit.b m_a
    bpl smul_done
    sec
    sbc.b m_b
    sta.b m_1
smul_done:
    rts
mul8:                           ; the 32 bits of v_0 times the byte v_n
    .a16
    sep #$20
    lda.b v_n
    sta $4202
    lda.b v_0
    sta $4203
    lda.b v_0+1
    nop
    ldx $4216
    sta $4203
    stx.b m_0
    lda.b v_2
    ldx $4216
    sta $4203
    stx.b m_a
    lda.b v_2+1
    ldx $4216
    sta $4203
    stx.b m_1
    rep #$20
    ldx $4216
    stx.b m_b
    lda.b m_0
    sta.b v_0
    lda.b m_1
    sta.b v_2
    lda.b v_0+1
    clc
    adc.b m_a
    sta.b v_0+1
    bcc mul8_on
    lda.b v_2
    adc #$00ff
    sta.b v_2
mul8_on:
    lda.b m_b
    xba
    and #$ff00
    clc
    adc.b v_2
    sta.b v_2
    rts
recip:                          ; 2^29 over a, which is 10240 to 40959
    .a16
    sta.b t_0
    lsr
    lsr
    lsr
    lsr
    lsr
    and #$fffe
    cmp #320
    bcc recip_most
    cmp #1280
    bcs recip_least
    tax
    lda RECIP-320,x
    sec
    sbc RECIP-318,x
    lsr
    sep #$20
    sta $4202
    lda.b t_0
    and #$3f
    asl
    asl
    sta $4203
    rep #$20
    nop
    nop
    lda $4216
    asl
    xba
    and #$00ff
    bcc recip_small
    ora #$0100
recip_small:
    sta.b t_0
    lda RECIP-320,x
    sec
    sbc.b t_0
    rts
recip_most:
    lda RECIP
    rts
recip_least:
    lda RECIP+960
    rts
divide:                         ; the 32 bits of v_0 over t_1
    .a16
    lda #0
    ldx #32
divide_on:
    asl.b v_0
    rol.b v_2
    rol
    cmp.b t_1
    bcc divide_less
    sbc.b t_1
    inc.b v_0
divide_less:
    dex
    bne divide_on
    rts
sine:                           ; of a, 512 a turn: 16384 is 1
    .a16
    and #511
    sta.b t_0
    and #255
    cmp #129
    bcc sine_first
    eor #$ffff
    sec
    adc #256
sine_first:
    asl
    tax
    lda SINES,x
    ldx.b t_0
    cpx #256
    bcc sine_more
    eor #$ffff
    inc
sine_more:
    rts
q14:                            ; m_a times m_b, both of them 16384ths
    .a16
    jsr smul
    .a16
    lda.b m_0
    asl
    rol.b m_1
    asl
    rol.b m_1
    lda.b m_1
    rts
negated:
    eor #$ffff
    inc
    rts

; ---- where the box is
turned:                         ; from the angles: the three ways, the corners, and what is to be seen of each side
    .a16
    lda.b b_angle
    sta DRAWN_A
    jsr sine
    .a16
    sta.b s_a
    lda.b b_angle
    clc
    adc #128
    jsr sine
    .a16
    sta.b c_a
    lda.b b_pitch
    sta DRAWN_P
    jsr sine
    .a16
    sta.b s_p
    lda.b b_pitch
    clc
    adc #128
    jsr sine
    .a16
    sta.b c_p
    lda.b c_a
    sta.b r_x
    stz.b r_x+2
    lda.b s_a
    jsr negated
    .a16
    sta.b r_x+4
    lda.b c_p
    sta.b r_y+2
    lda.b s_p
    jsr negated
    .a16
    sta.b r_z+2
    lda.b s_a
    sta.b m_a
    lda.b s_p
    sta.b m_b
    jsr q14
    .a16
    sta.b r_y
    lda.b c_a
    sta.b m_a
    lda.b s_p
    sta.b m_b
    jsr q14
    .a16
    sta.b r_y+4
    lda.b s_a
    sta.b m_a
    lda.b c_p
    sta.b m_b
    jsr q14
    .a16
    sta.b r_z
    lda.b c_a
    sta.b m_a
    lda.b c_p
    sta.b m_b
    jsr q14
    .a16
    sta.b r_z+4
    ldy #16                     ; half the box along each
halves_on:
    tyx
    lda.b r_x,x
    sta.b m_a
    lda.l halves_of,x
    tax
    lda INFO+1,x
    and #$00ff
    sta.b m_b
    phy
    jsr smul
    .a16
    ply
    lda.b m_0+1
    cmp #$8000
    ror
    sta HALVES,y
    dey
    dey
    bpl halves_on
    lda.b b_columns
    asl
    asl
    asl
    sta.b t_3                   ; the middle, in 16ths
    ldy #7
corner:
    sty.b t_2
    ldx #12
    jsr corner_sum
    .a16
    clc
    adc #$8000
    jsr recip
    .a16
    sta.b t_1
    ldx #0
    jsr corner_at
    .a16
    clc
    adc MIDDLE_8
    pha
    ldx #6
    jsr corner_at
    .a16
    clc
    adc MIDDLE_8+2
    pha
    lda.b t_2
    asl
    asl
    tax
    pla
    sta CORNERS+2,x
    pla
    sta CORNERS,x
    ldy.b t_2
    dey
    bpl corner
    rts
corner_at:                      ; the way at x of corner t_2 on the screen; t_1 is what its depth makes of it
    .a16
    jsr corner_sum
    .a16
    sta.b m_a
    lda.b t_1
    sta.b m_b
    jsr sumul
    .a16
    lda.b m_0
    asl
    rol.b m_1
    asl
    rol.b m_1
    lda.b m_1
    sta.b m_a
    lda FOCUS
    sta.b m_b
    jsr sumul
    .a16
    lda.b m_1
    clc
    adc.b t_3
    rts
corner_sum:
    .a16
    stz.b t_0
    lda.b t_2
    ldy #3
corner_part:
    lsr
    pha
    lda HALVES,x
    bcs corner_more
    eor #$ffff
    inc
corner_more:
    clc
    adc.b t_0
    sta.b t_0
    pla
    inx
    inx
    dey
    bne corner_part
    lda.b t_0
    rts
halves_of:                      ; which of width, height and depth
    dw 0,1,2,0,1,2,0,1,2

; a side: which way it looks, and the ways of its two on the picture: the low byte's and the high byte's
side_k:
    dw 4,0,4,0,2,2
side_out:                       ; 1 to more of it
    dw -1,1,1,-1,-1,1
side_p:
    dw 2,4,2,4,4,4
side_p_way:
    dw 1,1,1,-1,-1,1
side_q:
    dw 0,2,0,2,0,0
side_q_way:
    dw 1,1,-1,1,1,1
side_base:
    dw $4000,$40a0,$6000,$60a0,$40c0,$60c0
side_bank:
    dw $7f,$7f,$7e,$7e,$7f,$7e
side_colours:                   ; the first, how many, and where in the file's
    dw 2,222,2,222,350,350
side_many:
    dw 110,64,110,64,64,64
side_source:
    dw 0,440,220,568,696,824
side_corners:                   ; clockwise
    db 0,1,3,2, 1,5,7,3, 5,4,6,7, 4,0,2,6, 4,5,1,0, 2,3,7,6

sides:                          ; those that are to be seen, to RECORDS
    .a16
    stz.b b_slots
    stz.b b_slot
    stz.b b_face
side:
    jsr ticks
    .a16
    ldx.b b_face
    lda.l side_out,x
    sta W_SIGN
    lda.l side_k,x
    tay
    lsr
    tax
    lda INFO+1,x                ; its half of the box, from how far along that way we are
    and #$00ff
    asl
    asl
    asl
    asl
    sta.b t_0
    tyx
    lda.b r_z,x
    bit W_SIGN
    bmi side_near
    eor #$ffff
    inc
side_near:
    sec
    sbc.b t_0
    bmi side_away
    cmp #128
    bcs side_seen
side_away:
    jmp side_next
side_seen:
    ldx #0
side_nearer:
    cmp #8192
    bcs side_scaled
    asl
    inx
    bra side_nearer
side_scaled:
    sta NEAR
    stx MU
    lda W_SIGN                  ; how far in: all of it times 2^mu
    eor #$ffff
    inc
    sta W_SIGN
    sty W_AXIS
    ldx #r_z
    lda SHIFT_KC
    jsr shifted
    .a16
    jsr times_focus
    .a16
    ldx #0
    jsr put_e
    .a16
    ldx #r_x
    lda SHIFT_KH
    jsr shifted
    .a16
    ldx #b_hx-b_e
    jsr put_e
    .a16
    ldx #r_y
    lda SHIFT_KH
    jsr shifted
    .a16
    ldx #b_hy-b_e
    jsr put_e
    .a16
    ldx.b b_face
    lda.l side_p_way,x
    sta W_SIGN
    lda.l side_p,x
    sta W_AXIS
    ldy #4
    jsr side_way
    .a16
    sta.b b_kp
    ldx.b b_face
    lda.l side_q_way,x
    sta W_SIGN
    lda.l side_q,x
    sta W_AXIS
    ldy #8
    jsr side_way
    .a16
    sta.b b_kq
    jsr shrinks
    .a16
    ldx #0                      ; from the middle of the screen to its first dot
to_corner:
    phx
    lda.b b_columns
    clc
    adc MIDDLE
    ldy #b_hx-b_e
    jsr less_e
    .a16
    plx
    phx
    lda.b b_rows
    clc
    adc MIDDLE+2
    ldy #b_hy-b_e
    jsr less_e
    .a16
    plx
    inx
    inx
    inx
    inx
    cpx #12
    bne to_corner
    ldx.b b_face
    lda.l side_base,x
    sta.b b_base
    lda.l side_bank,x
    sta.b b_bank
    jsr edges
    .a16
    lda.b b_xl
    cmp.b b_xr
    bcs side_next
    jsr b_lit
    .a16
    lda.b b_slots               ; and it is kept
    jsr record_at
    .a16
    ldx #b_e
side_kept:
    lda.b 0,x
    sta 0,y
    iny
    iny
    inx
    inx
    cpx #b_e+R_SIZE
    bne side_kept
    inc.b b_slots
    lda.b b_slot
    clc
    adc #384
    sta.b b_slot
side_next:
    lda.b b_face
    inc
    inc
    sta.b b_face
    cmp #12
    bcs sides_done
    jmp side
sides_done:
    rts
record_at:                      ; y = that of a
    .a16
    asl
    tax
    lda.l records_at,x
    tay
    rts
records_at:
    dw RECORDS,RECORDS+R_SIZE,RECORDS+R_SIZE+R_SIZE
put_e:                          ; the 32 bits of v_0 to x of b_e
    .a16
    lda.b v_0
    sta.b b_e,x
    lda.b v_2
    sta.b b_e+2,x
    rts
less_e:                         ; a less 1 of what is at y more, off the one at x
    .a16
    dec
    pha
    stx.b t_1
    sty.b t_0
    txa
    clc
    adc.b t_0
    tax
    lda.b b_e,x
    sta.b v_0
    lda.b b_e+2,x
    sta.b v_2
    pla
    jsr times
    .a16
    ldx.b t_1
    lda.b b_e,x
    sec
    sbc.b v_0
    sta.b b_e,x
    lda.b b_e+2,x
    sbc.b v_2
    sta.b b_e+2,x
    rts
shifted:                        ; the way at x and W_AXIS, with its sign, shifted left by a and MU, to v_0
    .a16
    clc
    adc MU
    tay
    txa
    clc
    adc W_AXIS
    tax
    lda.b 0,x
    bit W_SIGN
    bpl shift_same
    eor #$ffff
    inc
shift_same:
    stz.b v_2
    cmp #0
    bpl shift_on
    dec.b v_2
shift_on:
    asl
    rol.b v_2
    dey
    bne shift_on
    sta.b v_0
    rts
near_times:                     ; the way at x and W_AXIS, with its sign, times NEAR, to v_0
    .a16
    txa
    clc
    adc W_AXIS
    tax
    lda.b 0,x
    bit W_SIGN
    bpl near_same
    eor #$ffff
    inc
near_same:
    sta.b m_a
    lda NEAR
    sta.b m_b
    jsr sumul
    .a16
    lda.b m_0
    sta.b v_0
    lda.b m_1
    sta.b v_2
    rts
times_focus:
    lda TIMES_F
    sta.b v_n
    jmp mul8
side_way:                       ; one of the two ways on the picture, for y of b_e; and a = what is added
    .a16
    phy
    ldx #r_z
    jsr near_times
    .a16
    ldy SHIFT_PC
way_less:
    lda.b v_2
    cmp #$8000
    ror.b v_2
    ror.b v_0
    dey
    bne way_less
    jsr times_focus
    .a16
    plx
    phx
    jsr put_e
    .a16
    ldx #r_x
    jsr way_half
    .a16
    plx
    phx
    lda.b v_0
    sta.b b_hx,x
    lda.b v_2
    sta.b b_hx+2,x
    ldx #r_y
    jsr way_half
    .a16
    plx
    lda.b v_0
    sta.b b_hy,x
    lda.b v_2
    sta.b b_hy+2,x
    ldx W_AXIS                  ; where the line through the middle of the box starts, and 2 texels of edge
    lda.b r_z,x
    asl
    asl
    asl
    bit W_SIGN
    bmi way_back
    eor #$ffff
    inc
way_back:
    sta.b t_0
    txa
    lsr
    tax
    lda INFO+1,x
    and #$00ff
    xba
    lsr
    clc
    adc #512
    adc.b t_0
    rts
way_half:                       ; for half a dot: to v_0, 256 times smaller after some shifts
    .a16
    jsr near_times
    .a16
    ldy SHIFT_PH
way_more:
    asl.b v_0
    rol.b v_2
    dey
    bne way_more
    lda.b v_0+1
    sta.b v_0
    lda.b v_2
    xba
    and #$00ff
    cmp #$0080
    bcc way_plus
    ora #$ff00
way_plus:
    sta.b v_2
    rts

edges:                          ; the rows of each column, to TOPS
    .a16
    lda #$7fff
    sta.b b_xl
    stz.b b_xr
    lda #0
    sta E_COUNT
edge:
    lda.b b_face                ; four corners for each
    asl
    clc
    adc E_COUNT
    tax
    jsr edge_end
    .a16
    lda CORNERS,y
    sta E_XL
    lda CORNERS+2,y
    sta E_YL
    lda.b b_face
    asl
    sta.b t_0
    lda E_COUNT
    inc
    and #3
    clc
    adc.b t_0
    tax
    jsr edge_end
    .a16
    lda CORNERS,y
    sta E_XR
    lda CORNERS+2,y
    sta E_YR
    lda.b b_slot
    sta E_WHERE
    lda E_XR
    sec
    sbc E_XL
    beq edge_next
    bpl edge_top
    lda.b b_slot                ; to the left: it is one below
    clc
    adc #192
    sta E_WHERE
    lda E_XL
    ldx E_XR
    sta E_XR
    stx E_XL
    lda E_YL
    ldx E_YR
    sta E_YR
    stx E_YL
edge_top:
    jsr edge_line
    .a16
edge_next:
    inc E_COUNT
    lda E_COUNT
    cmp #4
    bne edge
    rts
edge_end:                       ; y = that corner's place
    lda.l side_corners,x
    and #$00ff
    asl
    asl
    tay
    rts
edge_line:
    .a16
    lda E_XL                    ; the first column with its middle in it
    clc
    adc #7
    jsr sixteenth
    .a16
    cmp #0
    bpl edge_first
    lda #0
edge_first:
    sta.b t_2
    lda E_XR
    clc
    adc #7
    jsr sixteenth
    .a16
    cmp #0                      ; it is all to the left
    bmi edge_none
    cmp.b b_columns
    bcc edge_last
    beq edge_last
    lda.b b_columns
edge_last:
    sta.b t_3
    lda.b t_2
    cmp.b t_3
    bcc edge_some
edge_none:
    rts
edge_some:
    cmp.b b_xl
    bcs not_leftmost
    sta.b b_xl
not_leftmost:
    lda.b t_3
    cmp.b b_xr
    bcc not_rightmost
    sta.b b_xr
not_rightmost:
    lda E_XR
    sec
    sbc E_XL
    sta.b t_1
    stz.b v_0
    lda E_YR
    sec
    sbc E_YL
    php
    bpl edge_down
    eor #$ffff
    inc
edge_down:
    sta.b v_2
    jsr divide
    .a16
    plp
    bpl edge_falls
    lda #0
    sec
    sbc.b v_0
    sta.b v_0
    lda #0
    sbc.b v_2
    sta.b v_2
edge_falls:
    lda.b v_0                   ; for each column
    sta E_XR
    lda.b v_2
    sta E_YR
    ldy #4
edge_sixteenth:
    cmp #$8000
    ror
    ror.b v_0
    dey
    bne edge_sixteenth
    sta.b v_2
    lda.b t_2
    asl
    asl
    asl
    asl
    clc
    adc #8
    sec
    sbc E_XL
    jsr times
    .a16
    lda E_YL                    ; the row there, and just under a half
    stz.b t_0
    ldy #4
edge_row:
    cmp #$8000
    ror
    ror.b t_0
    dey
    bne edge_row
    tay
    lda.b t_0
    clc
    adc.b v_0
    sta.b v_0
    tya
    adc.b v_2
    sta.b v_2
    lda.b v_0
    clc
    adc #$7fff
    sta.b v_0
    lda.b v_2
    adc #0
    sta.b v_2
    lda.b t_3
    sec
    sbc.b t_2
    tay
    lda.b t_2
    clc
    adc E_WHERE
    tax
edge_column:
    lda.b v_2
    bpl edge_under
    lda #0
edge_under:
    cmp.b b_rows
    bcc edge_over
    lda.b b_rows
edge_over:
    sep #$20
    sta TOPS,x
    rep #$20
    lda.b v_0
    clc
    adc E_XR
    sta.b v_0
    lda.b v_2
    adc E_YR
    sta.b v_2
    inx
    dey
    bne edge_column
    rts
sixteenth:
    .a16
    ldy #4
sixteenth_on:
    cmp #$8000
    ror
    dey
    bne sixteenth_on
    rts

b_lit:                            ; the side's colours in its light, if that has changed
    .a16
    ldx.b b_face
    lda.l side_k,x
    tax
    lda.b r_z,x
    bpl lit_facing
    eor #$ffff
    inc
lit_facing:
    xba                         ; 0 to 16
    and #$00ff
    lsr
    lsr
    ldx.b b_face
    cmp SEEN,x
    bne lit_new
    rts
lit_new:
    sta SEEN,x
    pha
    txa                         ; the one behind it has the same colours
    clc
    adc #4
    cpx #4
    bcc lit_other
    sbc #8
    cpx #8
    bcc lit_other
    txa
    eor #2
lit_other:
    tax
    lda #-1
    sta SEEN,x
    pla
    sta.b t_0                   ; 112 and 9 for each
    asl
    asl
    asl
    adc.b t_0
    adc #112
    ldx #0
    stz.b t_0
lit_tint:                       ; 32 of each
    pha
    lda.b t_0
    xba
    and #$00ff
    sta TINTS,x
    asl
    asl
    asl
    asl
    asl
    sta TINTS+64,x
    asl
    asl
    asl
    asl
    asl
    sta TINTS+128,x
    pla
    pha
    clc
    adc.b t_0
    sta.b t_0
    pla
    inx
    inx
    cpx #64
    bne lit_tint
    ldx.b b_face
    lda.l side_many,x
    sta.b t_1
    lda.l side_colours,x
    tay
    lda.l side_source,x
    tax
lit_colour:
    lda.l SOURCES,x
    phx
    sta.b t_0
    and #$001f
    asl
    tax
    lda TINTS,x
    sta.b t_2
    lda.b t_0
    lsr
    lsr
    lsr
    lsr
    and #$003e
    tax
    lda TINTS+64,x
    ora.b t_2
    sta.b t_2
    lda.b t_0+1
    lsr
    and #$003e
    tax
    lda TINTS+128,x
    ora.b t_2
    sta COLOURS,y
    iny
    iny
    plx
    inx
    inx
    dec.b t_1
    bne lit_colour
    rts

; ---- drawing
place:                          ; p_e: where it is on the picture, to p_p and p_q
    .a16
    lda.b p_e
    jsr recip
    .a16
    sta.b m_b
    lda.b p_e+2
    sta.b m_a
    jsr place_way
    .a16
    clc
    adc.b b_kp
    sta.b p_p
    lda.b p_e+4
    sta.b m_a
    jsr place_way
    .a16
    clc
    adc.b b_kq
    sta.b p_q
    rts
place_way:
    .a16
    jsr sumul
    .a16
    lda.b m_0
    asl
    rol.b m_1
    asl
    rol.b m_1
    asl
    rol.b m_1
    asl
    rol.b m_1
    lda.b m_1
    rts
place_at:                       ; the one at y of this page and the one at x together
    .a16
    lda.b 0,x
    clc
    adc 0+B_PAGE,y
    lda.b 2,x
    adc 2+B_PAGE,y
    sta.b p_e
    lda.b 4,x
    clc
    adc 4+B_PAGE,y
    lda.b 6,x
    adc 6+B_PAGE,y
    sta.b p_e+2
    lda.b 8,x
    clc
    adc 8+B_PAGE,y
    lda.b 10,x
    adc 10+B_PAGE,y
    sta.b p_e+4
    jmp place
scaled:                         ; the three at x times 2a, to y: a is under 256
    .a16
    sta.b v_n
    lda #3
    sta.b t_2
scaled_on:
    phx
    lda.b 0,x
    asl
    sta.b v_0
    lda.b 2,x
    rol
    sta.b v_2
    jsr mul8
    .a16
    plx
    lda.b v_0
    sta 0+B_PAGE,y
    lda.b v_2
    sta 2+B_PAGE,y
    inx
    inx
    inx
    inx
    iny
    iny
    iny
    iny
    dec.b t_2
    bne scaled_on
    rts
add_three:                      ; the three at x to those at y
    .a16
    lda 0+B_PAGE,y
    clc
    adc.b 0,x
    sta 0+B_PAGE,y
    lda 2+B_PAGE,y
    adc.b 2,x
    sta 2+B_PAGE,y
    lda 4+B_PAGE,y
    clc
    adc.b 4,x
    sta 4+B_PAGE,y
    lda 6+B_PAGE,y
    adc.b 6,x
    sta 6+B_PAGE,y
    lda 8+B_PAGE,y
    clc
    adc.b 8,x
    sta 8+B_PAGE,y
    lda 10+B_PAGE,y
    adc.b 10,x
    sta 10+B_PAGE,y
    rts

draw_slot:                      ; a = which of RECORDS, its columns from b_from up to b_to
    .a16
    jsr record_at
    .a16
    ldx #b_e
slot_back:
    lda 0,y
    sta.b 0,x
    iny
    iny
    inx
    inx
    cpx #b_e+R_SIZE
    bne slot_back
    lda.b b_from
    cmp.b b_xl
    bcs from_there
    lda.b b_xl
from_there:
    sta.b g_x
    lda.b b_to
    cmp.b b_xr
    bcs to_there
    sta.b b_xr
to_there:
    lda.b g_x
    cmp.b b_xr
    bcc slot_some
    rts
slot_some:
    ldx #b_hx
    ldy #g_e
    jsr scaled
    .a16
    ldx #b_e
    ldy #g_e
    jsr add_three
    .a16
group:
    jsr ticks
    .a16
    lda $4212
    lsr
    bcs group_pads
    lda $4218
    tsb PRESSED
group_pads:
    lda.b g_x
    ora.b b_step
    inc
    cmp.b b_xr
    bcc group_whole
    lda.b b_xr
group_whole:
    sec
    sbc.b g_x
    sta.b g_n
    lda.b g_x                   ; the rows they have
    clc
    adc.b b_slot
    sta.b c_at
    tax
    ldy.b g_n
    lda #0
    sta.b g_end
    dec
    sta.b g_top
    sep #$20
rows_of:
    lda TOPS,x
    cmp TOPS+192,x
    bcs rows_none
    cmp.b g_top
    bcs rows_top
    sta.b g_top
rows_top:
    lda TOPS+192,x
    cmp.b g_end
    bcc rows_none
    sta.b g_end
rows_none:
    inx
    dey
    bne rows_of
    rep #$20
    ldx #b_hx                   ; the middle of them, for now only how much more that is
    ldy #g_c
    lda.b g_n
    lsr
    bcs group_odd
    beq group_odd
    jsr scaled                  ; n halves are n/2 of two
    .a16
    bra group_middle
group_odd:                      ; n of a half
    lda.b g_n
    jsr scaled
    .a16
    ldx #8
group_halve:
    lda.b g_c+2,x
    cmp #$8000
    ror.b g_c+2,x
    ror.b g_c,x
    dex
    dex
    dex
    dex
    bpl group_halve
group_middle:
    lda.b g_top
    and #$00ff
    sta.b g_top
    lda.b g_end
    sec
    sbc.b g_top
    beq group_empty
    bcs group_some
group_empty:
    ldx #g_c
    ldy #g_e
    jsr add_three
    .a16
    jmp group_right
group_some:
    ldx.b s_p
    bne group_tilted
    jmp upright
group_tilted:
    pha
    ldx #10
more_to_c:                      ; g_m keeps it, and g_c gets where they are
    lda.b g_c,x
    sta.b g_m,x
    dex
    dex
    bpl more_to_c
    ldx #g_e
    ldy #g_c
    jsr add_three
    .a16
    ldx #10
more_kept:
    lda.b g_m,x
    pha
    dex
    dex
    bpl more_kept
    ldx #b_hy
    ldy #g_y
    lda.b g_top
    jsr scaled
    .a16
    lda 13,s                    ; how many rows, and with that how far apart they are right
    ldx #2
    cmp #17
    bcc rows_log
    inx
    cmp #33
    bcc rows_log
    inx
    cmp #65
    bcc rows_log
    inx
rows_log:
    stx.b g_log
    dec
rows_segs:
    lsr
    dex
    bne rows_segs
    inc
    sta.b g_segs
    lsr
    sta.b g_half
    ldx #8                      ; for that many rows
rows_more:
    lda.b b_hy,x
    sta.b g_d,x
    lda.b b_hy+2,x
    ldy.b g_log
    iny
rows_shift:
    asl.b g_d,x
    rol
    dey
    bne rows_shift
    sta.b g_d+2,x
    dex
    dex
    dex
    dex
    bpl rows_more
    stz.b t_3
points:
    lda.b t_3
    cmp.b g_half
    bne point
    ldx #10
point_middle:
    lda.b g_y,x
    sta.b g_m,x
    dex
    dex
    bpl point_middle
point:
    ldx #g_c
    ldy #g_y
    jsr place_at
    .a16
    lda.b t_3
    asl
    asl
    tax
    lda.b p_p
    sta POINTS,x
    lda.b p_q
    sta POINTS+2,x
    lda.b t_3
    cmp.b g_segs
    bcs points_done
    inc.b t_3
    ldx #g_d
    ldy #g_y
    jsr add_three
    .a16
    bra points
points_done:
    ldx #g_e                    ; the left and the right of the middle row
    ldy #g_m
    jsr place_at
    .a16
    lda.b p_p
    sta.b g_pa
    lda.b p_q
    sta.b g_qa
    ldx #0
    ldy #6
more_back:
    pla
    sta.b g_d,x
    inx
    inx
    dey
    bne more_back
    pla
    ldx #g_d                    ; twice from the left to the middle
    ldy #g_e
    jsr add_three
    .a16
    ldx #g_d
    ldy #g_e
    jsr add_three
    .a16
    ldx #g_e
    ldy #g_m
    jsr place_at
    .a16
    lda.b p_p
    sec
    sbc.b g_pa
    jsr over_n
    .a16
    sta.b g_sp
    lda.b p_q
    sec
    sbc.b g_qa
    jsr over_n
    .a16
    sta.b g_sq
    lda.b g_half                ; the column in the middle has the rows as they are; from there to the first's
    asl
    asl
    tax
    lda POINTS,x
    xba
    and #$00ff
    sta.b t_0
    lda POINTS+2,x
    and #$ff00
    ora.b t_0
    sta.b t_0
    lda.b b_base
    sec
    sbc.b t_0
    sta.b c_base
    lda POINTS,x
    sta.b c_p1
    lda POINTS+2,x
    sta.b c_q1
    lda.b g_sp
    jsr times_half
    .a16
    lda.b c_p1
    sec
    sbc.b t_0
    sta.b c_p1
    lda.b g_sq
    jsr times_half
    .a16
    lda.b c_q1
    sec
    sbc.b t_0
    sta.b c_q1

    lda.b g_top                 ; the rows' part of the program
    asl
    tax
    lda ROWADDR,x
    sta.b t_1
    stz.b t_3
row_seg:
    lda.b t_3
    asl
    asl
    tay
    lda POINTS+4,y
    sec
    sbc POINTS,y
    ldx.b g_log
row_dp:
    cmp #$8000
    ror
    dex
    bne row_dp
    sta.b g_dp
    lda POINTS+6,y
    sec
    sbc POINTS+2,y
    ldx.b g_log
row_dq:
    cmp #$8000
    ror
    dex
    bne row_dq
    sta.b g_dq
    ldx.b g_log
    lda.l twos,x
    and #$00ff
    sta.b t_2
    ldx.b t_1
    lda POINTS+2,y
    sta.b g_qa
    lda POINTS,y
    tay
row_two:
    tya
    xba
    and #$00ff
    sta.b t_0
    lda.b g_qa
    and #$ff00
    ora.b t_0
    sta.l $7e0001,x
    tya
    adc.b g_dp
    tay
    lda.b g_qa
    adc.b g_dq
    sta.b g_qa
    tya
    xba
    and #$00ff
    sta.b t_0
    lda.b g_qa
    and #$ff00
    ora.b t_0
    sta.l $7e0008,x
    tya
    adc.b g_dp
    tay
    lda.b g_qa
    adc.b g_dq
    sta.b g_qa
    txa
    clc
    adc #14
    tax
    dec.b t_2
    bne row_two
    stx.b t_1
    inc.b t_3
    lda.b t_3
    cmp.b g_segs
    bcs rows_ready
    jmp row_seg
rows_ready:

    lda.b g_top                 ; for draw_sharp: what of the strip there is
    cmp.b b_least
    bcs not_least
    sta.b b_least
not_least:
    lda.b g_end
    cmp.b b_most
    bcc not_most
    sta.b b_most
not_most:
    lda.b g_x                   ; the column's place in the picture
    and #7
    asl
    asl
    asl
    sta.b c_to
    lda STRIPE
    beq to_strip
    lda.b g_x
    lsr
    lsr
    lsr
    sta.b t_0
    asl
    asl
    adc.b t_0
    asl
    adc.b t_0                   ; 11
    xba
    lsr
    lsr
    adc.b c_to
    sta.b c_to
to_strip:
    phb
    lda.b b_bank
    sep #$20
    pha
    plb
    rep #$20
one_column:
    ldx.b c_at
    lda.l TOPS+192,x
    and #$00ff
    sta.b c_end
    lda.l TOPS,x
    and #$00ff
    cmp.b c_end
    bcs column_none
    asl
    tax
    lda.l ROWADDR,x
    sta.b c_go
    lda.b c_end
    asl
    tax
    lda.l ROWADDR,x
    sta.b c_stop
    tax
    sep #$20
    lda #$60                    ; it stops there
    sta.l $7e0000,x
    rep #$20
    lda.b c_p1
    xba
    and #$00ff
    sta.b t_0
    lda.b c_q1
    and #$ff00
    ora.b t_0
    clc
    adc.b c_base
    tay
    ldx.b c_to
    sep #$20
    jsr column_go
    .a8
    ldx.b c_stop
    lda #$b9
    sta.l $7e0000,x
    rep #$20
column_none:
    lda.b c_p1
    clc
    adc.b g_sp
    sta.b c_p1
    lda.b c_q1
    clc
    adc.b g_sq
    sta.b c_q1
    lda.b c_to
    clc
    adc #8
    sta.b c_to
    inc.b c_at
    dec.b g_n
    bne one_column
    plb
group_next:
    lda.b g_x
    ora.b b_step
    inc
    sta.b g_x
    cmp.b b_xr
    bcs slot_done
    jmp group
slot_done:
    rts
group_right:                    ; nothing in these: on to the next
    .a16
    ldx #g_c
    ldy #g_e
    jsr add_three
    .a16
    bra group_next
column_go:
    jmp (B_PAGE+c_go)
twos:                           ; rows in twos, by g_log
    db 0,0,2,4,8,16

upright:                        ; not tilted, as mostly: a column has one place b_across the picture, and the row in the middle is the picture's
    .a16
    jsr b_across                  ; at the left of them
    .a16
    sta.b g_pa
    ldx #g_c
    ldy #g_e
    jsr add_three
    .a16
    lda.b g_e+2                 ; how much of the picture a row is, in the middle of them
    jsr recip
    .a16
    sta.b m_b
    lda.b b_face                ; the sides lie on their side
    and #2
    beq up_is_front
    lda.b b_hy+9
    bra up_rows
up_is_front:
    lda.b b_hy+5
up_rows:
    sta.b m_a
    jsr sumul
    .a16
    lda.b m_1
    clc
    adc #4
    ldx #3
up_shift:
    cmp #$8000
    ror
    dex
    bne up_shift
    sta.b g_dp
    ldx #g_c
    ldy #g_e
    jsr add_three
    .a16
    jsr b_across
    .a16
    sec
    sbc.b g_pa
    jsr over_n
    .a16
    sta.b g_sq
    cmp #$8000
    ror
    clc
    adc.b g_pa
    sta.b c_q1
    lda.b g_dp                  ; where the first row is
    sta.b m_a
    lda.b g_top
    asl
    sec
    adc #0
    sec
    sbc.b b_rows
    sec
    sbc MIDDLE+2
    sta.b m_b
    jsr smul
    .a16
    lda.b m_1
    lsr
    lda.b m_0
    ror
    sta.b t_1
    lda.b g_end
    sec
    sbc.b g_top
    inc
    lsr
    sta.b t_2                   ; rows in twos
    lda.b b_base
    sta.b c_base
    lda.b b_face
    and #2
    beq up_front
    lda.b c_q1                  ; b_across is the low byte
    sta.b c_p1
    lda.b g_sq
    sta.b g_sp
    stz.b c_q1
    stz.b g_sq
    lda.b b_kq
    jsr up_first
    .a16
up_side_two:
    tya
    and #$ff00
    sta.l $7e0001,x
    tya
    adc.b g_dp
    tay
    and #$ff00
    sta.l $7e0008,x
    tya
    adc.b g_dp
    tay
    txa
    clc
    adc #14
    tax
    dec.b t_2
    bne up_side_two
    jmp rows_ready
up_front:
    stz.b c_p1
    stz.b g_sp
    lda.b b_kp
    jsr up_first
    .a16
up_front_two:
    tya
    xba
    and #$00ff
    sta.l $7e0001,x
    tya
    adc.b g_dp
    tay
    xba
    and #$00ff
    sta.l $7e0008,x
    tya
    adc.b g_dp
    tay
    txa
    clc
    adc #14
    tax
    dec.b t_2
    bne up_front_two
    jmp rows_ready
up_first:
    .a16
    clc
    adc.b t_1
    tay
    lda.b g_top
    asl
    tax
    lda ROWADDR,x
    tax
    rts
b_across:                         ; the place b_across the picture at g_e
    .a16
    lda.b g_e+2
    jsr recip
    .a16
    sta.b m_b
    lda.b b_face
    and #2
    bne across_side
    lda.b g_e+10
    sta.b m_a
    jsr place_way
    .a16
    clc
    adc.b b_kq
    rts
across_side:
    lda.b g_e+6
    sta.b m_a
    jsr place_way
    .a16
    clc
    adc.b b_kp
    rts

over_n:                         ; a over g_n, which is 1 to 8
    .a16
    ldx.b g_n
    dex
    beq over_done
    cpx #7
    beq over_8
    cpx #3
    beq over_4
    cpx #1
    beq over_2
    sta.b m_a
    txa
    asl
    tax
    lda.l parts,x
    sta.b m_b
    jsr sumul
    .a16
    lda.b m_1
over_done:
    rts
over_8:
    cmp #$8000
    ror
over_4:
    cmp #$8000
    ror
over_2:
    cmp #$8000
    ror
    rts
parts:                          ; 65536 over 1 to 8
    dw 0,32768,21845,16384,13107,10923,9362,8192
times_half:                     ; a times half of g_n less 1, to t_0
    .a16
    sta.b t_1
    lda #0
    ldy.b g_n
half_on:
    dey
    beq half_done
    clc
    adc.b t_1
    bra half_on
half_done:
    cmp #$8000
    ror
    sta.b t_0
    rts

; ---- while it moves
draw_moving:
    .a16
    lda #88
    ldx #0
    jsr of_size
    .a16
    jsr turned
    .a16
    jsr sides
    .a16
    jsr ticks
    .a16
    lda #7744
    jsr clear
    .a16
    stz.b b_from
    lda.b b_columns
    sta.b b_to
    lda #0
moving_slot:
    pha
    cmp.b b_slots
    bcs moving_done
    jsr draw_slot
    .a16
    pla
    inc
    bra moving_slot
moving_done:
    pla
    rts
of_size:                        ; a dots each way; x = 0 moving, 2 at rest
    .a16
    sta.b b_columns
    sta.b b_rows
    stx IS_REST
    lda.l sizes,x
    sta SHIFT_KC
    lda.l sizes+4,x
    sta SHIFT_KH
    lda.l sizes+8,x
    sta SHIFT_PH
    lda.l sizes+12,x
    sta SHIFT_PC
    lda.l sizes+16,x
    sta TIMES_F
    lda.l sizes+20,x
    sta FOCUS
    lda.l sizes+24,x
    sta STRIPE
    lda.l sizes+28,x
    sta.b b_step
    jmp of_zoom
sizes:                          ; how far the screen is, 220 dots or 480, in several ways
    dw 11,13,8,7,2,1,3,1,55,15,7040,15360,1,0,7,3

clear:                          ; a bytes of the picture
    .a16
    sta $4305
    lda #$e000
    sta $2181
    sep #$20
    lda #1
    sta $2183
    ldx #$8008
    stx $4300
    ldx.b b_zero
    stx $4302
    stz $4304
    lda #1
    sta $420b
    rep #$20
    rts

foot:                           ; until the picture has nothing more to show
    .a16
    sep #$20
    ldx #217
    stx $4209
    lda #$21
    sta $4200
    lda $4211
foot_wait:
    lda $4211
    bpl foot_wait
    lda #1
    sta $4200
    rep #$20
    jmp ticks

show:                           ; what draw_moving made, and its colours
    .a16
    jsr foot
    .a16
    sep #$20
    lda #$80
    sta $2100
    sta $2115
    ldx #0
    stx $2116
    ldx #$1900
    stx $4300
    ldx #$e000
    stx $4302
    lda #$7f
    sta $4304
    ldx #7744
    stx $4305
    lda #1
    sta $420b
    jsr send_colours
    .a8
    rep #$20
    jsr matrix7
    .a16
    stz.b b_sharp
    sep #$20
    lda #7
    sta $2105
    lda #$0f
    sta $2100
    rep #$20
    rts
send_colours:
    .a8
    stz $2121
    ldx #$2202
    stx $4300
    ldx #COLOURS
    stx $4302
    stz $4304
    ldx #480
    stx $4305
    lda #1
    sta $420b
    rts
matrix7:                        ; with the picture on its side, and its middle in the middle of the box's place
    .a16
    lda MODE7
    sep #$20
    stz $211b
    stz $211b
    sta $211c
    stz $211c
    sta $211d
    stz $211d
    stz $211e
    stz $211e
    lda #44
    sta $211f
    stz $211f
    sta $2120
    stz $2120
    lda #-84
    sta $210d
    lda #$ff
    sta $210d
    lda #-57
    sta $210e
    lda #$ff
    sta $210e
    rep #$20
    rts

; ---- at rest
draw_sharp:
    .a16
    lda #192
    ldx #2
    jsr of_size
    .a16
    jsr turned
    .a16
    jsr sides
    .a16
    ldx #2046
    lda #0
no_places:
    sta.l PLACES,x
    dex
    dex
    bpl no_places
    inc
    sta.b b_tile                ; the first is empty
    stz.b b_strip
sharp_strip:
    lda PRESSED                 ; a button, and it is off again
    and #$8fb0
    beq sharp_goes_on
    rts
sharp_goes_on:
    lda #1536
    jsr clear
    .a16
    lda #$00ff
    sta.b b_least
    stz.b b_most
    lda.b b_strip
    asl
    asl
    asl
    sta.b b_from
    clc
    adc #8
    sta.b b_to
    lda #0
sharp_slot:
    pha
    cmp.b b_slots
    bcs sharp_drawn
    jsr draw_slot
    .a16
    pla
    inc
    bra sharp_slot
sharp_drawn:
    pla
    lda.b b_least
    cmp.b b_most
    bcs strip_next
    jsr to_tiles_8
    .a16
strip_next:
    inc.b b_strip
    lda.b b_strip
    cmp #24
    bne sharp_strip
    jsr foot
    .a16
    sep #$20
    lda #$80
    sta $2100
    sta $2115
    ldx #$7c00
    stx $2116
    ldx #$1801
    stx $4300
    ldx #PLACES-$7f0000
    stx $4302
    lda #$7f
    sta $4304
    ldx #2048
    stx $4305
    lda #1
    sta $420b
    jsr send_colours
    .a8
    lda #3
    sta $2105
    stz $210d
    stz $210d
    lda #-5
    sta $210e
    lda #$ff
    sta $210e
    lda #$0f
    sta $2100
    rep #$20
    inc.b b_sharp
    rts

to_tiles_8:                     ; the strip's tiles, b_least to b_most, to video memory
    .a16
    lda.b b_least
    lsr
    lsr
    lsr
    sta.b t_1
    dec.b b_most
    lda.b b_most
    lsr
    lsr
    lsr
    sec
    sbc.b t_1
    inc
    sta.b t_3                   ; how many
    clc
    adc.b b_tile
    cmp #481                    ; the map is there, and there is more room behind the moving one's picture
    bcc tiles_fit
    lda.b b_tile
    cmp #768
    bcs tiles_fit
    lda #768
    sta.b b_tile
tiles_fit:
    lda.b b_tile
    sta.b t_2
    lda.b t_1
    xba
    lsr
    lsr
    sta.b c_at                  ; 64 a tile
    lsr                         ; and 64 a row of the map
    lda.b b_strip
    asl
    adc.b c_at
    adc #8
    tax
    ldy.b t_3
places:
    lda.b b_tile
    sta.l PLACES,x
    inc.b b_tile
    txa
    clc
    adc #64
    tax
    dey
    bne places
    lda.b t_3
    sta.b g_n
    stz.b c_to
    phb
    pea $7f7f
    plb
    plb
tile_8:
    lda #8
    sta.b g_end
line_8:
    ldx.b c_at
    lda $e000,x
    and #$00ff
    asl
    sta.b g_c
    lda $e008,x
    and #$00ff
    asl
    sta.b g_c+2
    lda $e010,x
    and #$00ff
    asl
    sta.b g_c+4
    lda $e018,x
    and #$00ff
    asl
    sta.b g_c+6
    lda $e020,x
    and #$00ff
    asl
    sta.b g_c+8
    lda $e028,x
    and #$00ff
    asl
    sta.b g_c+10
    lda $e030,x
    and #$00ff
    asl
    sta.b g_c+12
    lda $e038,x
    and #$00ff
    asl
    sta.b g_c+14
    ldy.b c_to
    jsr line_made
    inc.b c_at
    iny
    iny
    sty.b c_to
    dec.b g_end
    beq tile_done
    jmp line_8
tile_done:
    lda.b c_at
    clc
    adc #56
    sta.b c_at
    lda.b c_to
    clc
    adc #48
    sta.b c_to
    dec.b g_n
    beq tiles_done
    jmp tile_8
tiles_done:
    plb
    jsr foot
    .a16
    lda.b t_2
    asl                         ; 32 words each
    asl
    asl
    asl
    asl
    clc
    adc #$4000
    sta $2116
    lda.b t_3
    xba
    lsr
    lsr
    sta $4305
    lda #MADE-$7f0000
    sta $4302
    lda #$1801
    sta $4300
    sep #$20
    lda #$80
    sta $2100
    sta $2115
    lda #$7f
    sta $4304
    lda #1
    sta $420b
    lda #$0f
    sta $2100
    rep #$20
    rts
