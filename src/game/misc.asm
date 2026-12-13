; misc.asm — remplacement réduit du module MISC d'origine (US-042)
;
; MISC ($F900-$FE2B) chevauche le noyau Neo6502 ($FC00) et n'est pas chargé. Sa table de
; sauts (GAMEEQ « dum misc ») est reconstruite ici : « rts » partout, sauf DECSTR, sans
; lequel ni les chutes ni les pics ne retirent de vie. DECSTR, killkid et killopp suivent
; MISC.S (lignes 691-735).

        .include "miscdata.inc"       ; symboles d'origine (générés)

ENTRIES = 19
SLOT    = 13                          ; rang de DECSTR dans la table de sauts

        * = $F900

        .for i := 0, i < ENTRIES, i += 1
        .if i == SLOT
        jmp decstr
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
