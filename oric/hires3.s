; Essai 4 (US-084) : décalage PAR TABLES, comme sur l'Apple II (HIRES.S : SHIFTL / SHIFTH). Une seule image
; (prince.bin, non décalée) ; pour chaque octet source, une table donne la partie haute (même octet de l'écran)
; et une autre la partie basse (octet suivant). Les tables sont choisies en modifiant l'opérande du code.
; Sortie : OU seul, comme hires2.s sans masque.
        .cpu "6502"
src   = $F0
dst   = $F2
n     = $F6                 ; nombre d'octets de l'image par ligne
h     = $F7
tache = $F8
ret   = $F9                 ; partie basse de l'octet précédent
ECRAN = $A000
LARG  = 9                   ; octets par ligne de l'image source
HAUT  = 41
TAB   = $0800               ; 6 décalages x (page haute + page basse)

        * = $0500
debut:  sei
        cld
        ldx #$FF
        txs
        lda #$1E
        sta $BB80
        lda #<ECRAN
        sta dst
        lda #>ECRAN
        sta dst+1
        ldx #$20
        ldy #0
-       lda #$40
        sta (dst),y
        iny
        bne -
        inc dst+1
        dex
        bne -
        lda #0
        sta tache
suite:  ldx tache
        lda jobs_lo,x
        sta dst
        lda jobs_hi,x
        sta dst+1
        lda #<(image+2)
        sta src
        lda #>(image+2)
        sta src+1
        txa                 ; pages des tables du décalage X : TAB + 2*X (haute), TAB + 2*X + 1 (basse)
        asl
        adc #>TAB
        sta hi_op+2
        adc #1
        sta lo_op+2
        lda #HAUT
        sta h
        jsr blit
apres_blit:
        inc tache
        lda tache
        cmp #6
        bne suite
fin:    jmp fin

blit:
row:    lda #$40
        sta ret
        ldy #0
-       lda (src),y
        tax
hi_op:  lda $FF00,x         ; partie haute (opérande modifié)
        ora ret
        ora (dst),y
        sta (dst),y
lo_op:  lda $FF00,x         ; partie basse (opérande modifié)
        sta ret
        iny
        cpy #LARG
        bne -
        lda ret
        ora (dst),y
        sta (dst),y
        clc
        lda src
        adc #LARG
        sta src
        bcc +
        inc src+1
+       clc
        lda dst
        adc #40
        sta dst
        bcc +
        inc dst+1
+       dec h
        bne row
        rts

jobs_lo: .byte <(ECRAN+10*40+1),  <(ECRAN+10*40+14),  <(ECRAN+10*40+27), <(ECRAN+100*40+1), <(ECRAN+100*40+14), <(ECRAN+100*40+27)
jobs_hi: .byte >(ECRAN+10*40+1),  >(ECRAN+10*40+14),  >(ECRAN+10*40+27), >(ECRAN+100*40+1), >(ECRAN+100*40+14), >(ECRAN+100*40+27)
image:   .binary "prince.bin"

        * = TAB
        .for s = 0, s < 6, s += 1
        .for b = 0, b < 256, b += 1
        .byte ((b & $3F) >> s) | $40
        .next
        .for b = 0, b < 256, b += 1
        .byte (((b & $3F) << (6 - s)) & $3F) | $40
        .next
        .next
