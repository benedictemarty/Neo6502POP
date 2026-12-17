; misc.asm — remplacement réduit du module MISC d'origine (US-042)
;
; MISC ($F900-$FE2B) chevauche le noyau Neo6502 ($FC00) et n'est pas chargé. Sa table de
; sauts (GAMEEQ « dum misc ») est reconstruite ici : « rts » partout, sauf DECSTR, sans
; lequel ni les chutes ni les pics ne retirent de vie, et les trois routines qui marquent
; les jauges de vie à redessiner. DECSTR, killkid et killopp suivent MISC.S (lignes
; 691-735) ; MarkMeters, MarkKidMeter et MarkOppMeter, les lignes 225-250 ; les routines
; de combat et des potions (VanishChar, firstguard, stabchar, unholy, checkalert,
; potioneffect) sont celles du MISC
; traduit, assemblées à part en $EA10 (tools/roomtest_build.py, build_combat).

        .include "miscdata.inc"       ; symboles d'origine (générés)

ENTRIES = 19
; rangs dans la table de sauts
VANISH  = 0
GUARD1  = 3
MARKALL = 4
POTION  = 5
MARKKID = 10
STAB    = 7
UNHOLY  = 8
MARKOPP = 11
SLOT    = 13                          ; DECSTR
ALERT   = 16
BONES   = 12
REFLECT = 9
MOUSE   = 6

        * = $F900

        .for i := 0, i < ENTRIES, i += 1
        .if i == SLOT
        jmp decstr
        .elsif i == MARKALL
        jmp markmeters
        .elsif i == VANISH
        jmp CMB_VANISHCHAR
        .elsif i == GUARD1
        jmp CMB_FIRSTGUARD
        .elsif i == STAB
        jmp CMB_STABCHAR
        .elsif i == UNHOLY
        jmp CMB_UNHOLY
        .elsif i == ALERT
        jmp CMB_CHECKALERT
        .elsif i == BONES
        jmp CMB_BONESRISE
        .elsif i == REFLECT
        jmp CMB_REFLECTION
        .elsif i == MOUSE
        jmp CMB_MOUSERESCUE
        .elsif i == POTION
        jmp CMB_POTIONEFFECT
        .elsif i == MARKKID
        jmp markkidmeter
        .elsif i == MARKOPP
        jmp markoppmeter
        .else
        rts
        nop
        nop
        .endif
        .endfor

; In: A = points retirés au personnage courant. Out: A = 0 (Z) si le coup est mortel.
decstr:
        ldx POP_CharID
        bne enemy
        cmp POP_KidStrength
        bcs killkid
        eor #$ff
        clc
        adc #1
        sta POP_ChgKidStr
        rts
enemy:
        cmp POP_OppStrength
        bcs killopp
        eor #$ff
        clc
        adc #1
        sta POP_ChgOppStr
        rts
killkid:
        lda #0
        sec
        sbc POP_KidStrength
        sta POP_ChgKidStr
        lda #0
        rts
killopp:
        lda #0
        sec
        sbc POP_OppStrength
        sta POP_ChgOppStr
        lda #0
        rts

; blocs sous les jauges à redessiner (rangée du bas : 20-22 le prince, 28-29 l'adversaire)
markmeters:
        jsr markkidmeter
markoppmeter:
        ldy #28
        bne mark2
markkidmeter:
        ldy #20
        jsr mark1
        iny
mark2:
        jsr mark1
        iny
mark1:
        lda #4
        sta POP_height
        clc
        lda #2                        ; deux trames
        jsr POP_markwipe
        jmp POP_markred
