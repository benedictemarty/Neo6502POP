; Essai 2 (US-084) : dessiner une image du prince en hires Oric, avec décalage au pixel près, au processeur.
; Six copies de la même image (décalages 0 à 5) ; `apres_blit` est un point d'arrêt (oric/mesure_hires.py).
        .cpu "6502"
src   = $F0
dst   = $F2
w     = $F4
h     = $F5
shift = $F6
t     = $F7
r     = $F8
spill = $F9
tache = $FA
ECRAN = $A000

        * = $0500
debut:  sei
        cld
        ldx #$FF
        txs
        lda #$1E            ; attribut HIRES 50 Hz lu en première cellule du texte
        sta $BB80
        lda #<ECRAN         ; écran vide : octets $40
        sta dst
        lda #>ECRAN
        sta dst+1
        ldx #$20            ; $2000 octets couvrent les 200 lignes de 40 octets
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
        lda jobs_s,x
        sta shift
        lda #<(image+2)
        sta src
        lda #>(image+2)
        sta src+1
        lda image
        sta w
        lda image+1
        sta h
        jsr blit
apres_blit:
        inc tache
        lda tache
        cmp #6
        bne suite
fin:    jmp fin

blit:   lda #0
        sta spill
        ldy #0
col:    cpy w
        bcs dernier
        lda (src),y
        and #$3F            ; le bit 6 de l'image est un marqueur, pas un pixel
        sta t
        lda #0
        sta r
        ldx shift
        beq sans
-       lsr t
        ror r
        dex
        bne -
        lsr r
        lsr r
sans:   lda t
        ora spill
        ora #$40
        ora (dst),y
        sta (dst),y
        lda r
        sta spill
        iny
        jmp col
dernier:
        lda spill
        ora #$40
        ora (dst),y
        sta (dst),y
        clc
        lda src
        adc w
        sta src
        bcc +
        inc src+1
+       clc
        lda dst
        adc #40
        sta dst
        bcc +
        inc dst+1
+       lda #0
        sta spill
        ldy #0
        dec h
        bne col
        rts

jobs_lo: .byte <(ECRAN+10*40+1),  <(ECRAN+10*40+14),  <(ECRAN+10*40+27), <(ECRAN+100*40+1), <(ECRAN+100*40+14), <(ECRAN+100*40+27)
jobs_hi: .byte >(ECRAN+10*40+1),  >(ECRAN+10*40+14),  >(ECRAN+10*40+27), >(ECRAN+100*40+1), >(ECRAN+100*40+14), >(ECRAN+100*40+27)
jobs_s:  .byte 0, 1, 2, 3, 4, 5
image:   .binary "prince.bin"
