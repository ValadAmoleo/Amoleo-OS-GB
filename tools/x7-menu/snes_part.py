"""What the menu does differently while the SNES version runs (snes/part_start.asm), like sgb_screen.py's list."""
from asm import assemble

# (routine, what is there, once, what goes there)
CHANGES = (
    ('normal', 'xor a\n call attr\n ld hl,$1114', 'ld bc,$0200\n jp $a871'),                 # it draws nothing
    ('keyhook', 'push hl\n ld c,15\n call far\n pop hl', 'ld c,19\n call far6\n ret'),       # the wait for a button
    ('waited', 'push de\n ld c,6\n call far9\n pop de', 'ld c,19\n call far6\n ret'),        # and an A of its own
    ('about_game', 'ld b,12', 'ld b,PART_SECTORS'),
    ('help_placed', 'ld de,$c299\n ld a,20', 'jp tilt_show'),
    ('to_view', 'call hash_game', 'jp snes_view'),                 # snes/view_part.asm has the box and manual
    ('view_run', 'ld c,19\n jp far6', 'jp snes_about\n nop\n nop'),
    ('wait_frame', 'ld a,[$c135]', 'jp $09c1'),                   # no colours, title or dot to keep up
    ('way', 'db "X7  "', 'db "SNES"'),
    ('way_here', 'call dir_look', 'call dir_look'),                # sgb_screen.py has it look elsewhere too
    ('on_way', 'db 0,2,0,0,0', 'db 0,2,0,0,0'),                    # so it finds the folder again
)

# A screen of text goes to the SNES in place of the Game Boy's own: 512 bytes at 8000, which shelf.asm takes as long as they are
# there: "AO", 7015, 4 the sum of the bytes from 6 on that this sends, 6 a number that changes, 7 the letters of the help line, 8 c135 to c137, 16 the
# text as the OS has it at c145, 384 the help line. The buttons come as ever: the SNES lets go of what was asked for and has
# them on both pads. The first is where sgb_screen.py has its own, so it puts it back; its first byte tells the menu's parts that this is on.
FLUSH = """
snes_flush:
    push de
    ld a,$e4                    ; a theme may have set it
    ldh [$47],a
    ld de,$c145
    ld hl,$8010
    ld bc,0
snes_text:
    ld a,[de]
    inc de
    call snes_put
    ld a,e
    cp $ad
    jr nz,snes_text
    ld a,d
    cp $c2
    jr nz,snes_text
    ld hl,$8006
    ldh a,[$c0]
    inc a
    ldh [$c0],a
    call snes_put
    ldh a,[$c1]
    call snes_put
    xor a
    ldh [$c1],a
    ld de,$c135
snes_settings:
    ld a,[de]
    inc de
    call snes_put
    bit 3,e
    jr z,snes_settings
    jp snes_head
snes_loading:                   ; sgb_screen.py's `sgb_loading`, which was here
    ld a,[$bd08]
    push af
    ld a,6
    ld [$bd08],a
    ld b,30
    call load_menu
    pop af
    ld [$bd08],a
    jp $0ebb
"""
HELP = """
snes_help:                      ; the c letters at hl, before the text they go with
    ld a,c
    ldh [$c1],a
    ld de,$8180
snes_letter:
    ld a,[hl+]
    push hl
    ld h,d
    ld l,e
    call snes_put
    pop hl
    inc de
    ldh a,[$c1]
    add $80
    cp e
    jr nz,snes_letter
    jp $09cc
snes_go:                        ; the game is in place: 255 letters of help stand for that
    ld a,$ff
    ldh [$c1],a
    ld a,[$ce04]
    cp $53
    jp z,$ce08                  ; sgb_game.asm's `snes_waits`. If it isn't there, the game starts first, and then the SGB
    call $09cc
    ld b,12
snes_seen:
    call $09c1
    dec b
    jr nz,snes_seen
    ret
snes_head:
    ld l,4
    ld d,b
    ld a,c
    call snes_put
    ld a,d
    call snes_put
    ld l,0
    ld a,$41
    call snes_put
    ld a,$4f
    call snes_put
    ld a,$15
    call snes_put
    ld a,$70
    call snes_put
    pop de
    ret
snes_put:                       ; a at hl, and to the sum bc
    push af
    call vwait
    pop af
    ld [hl+],a
    add c
    ld c,a
    ret nc
    inc b
    ret
snes_view:                      ; `about_game` runs snes/part.asm now, which goes on to the one that is in f3
    call hash_game
    ret nz
    ld a,$58
    jr snes_on
snes_about:
    ld a,$0c
snes_on:
    ldh [$f3],a
    ld c,19
    jp far6
"""


def changes(patched, symbols, at_of, sectors):
    """(what to write, what puts it back), each [(part, address, bytes)]."""
    there, back = [], []
    part, at = at_of('tilt_show')               # a box that is turned, which this has no use for
    code, found = assemble(HELP, symbols['tilt_show'], symbols)
    assert len(code) <= symbols['set_up'] - symbols['tilt_show'], f'{len(code)} bytes'
    there.append((part, symbols['tilt_show'], code))
    back.append((part, symbols['tilt_show'], patched[at:at + len(code)]))
    for label, old, new in CHANGES:
        part, at = at_of(label)
        was, code = (assemble(text, symbols[label], {**symbols, **found, 'PART_SECTORS': sectors})[0] for text in (old, new))
        place = patched.find(was, at, at + 100)
        assert place >= 0, f'{label}: {old} is not there'
        assert len(code) <= len(was), label
        address = symbols[label] + place - at
        there.append((part, address, code))
        back.append((part, address, patched[place:place + len(code)]))
    code, flush = assemble(FLUSH, symbols['store_first'], {**symbols, **found})
    assert len(code) <= 97 and code[0] == 0xd5, f'{len(code)} bytes'
    there.append((4, symbols['store_first'], code))
    there.append((4, 0x1a89, assemble('call snes_go\n nop\n nop\n nop\n nop\n nop\n nop', 0x1a89, found)[0]))      # as sgb_screen.py's
    there.append((4, 0x197d, assemble('call snes_loading', 0x197d, flush)[0]))
    return there, back
