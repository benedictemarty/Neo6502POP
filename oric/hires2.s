; Essai 3 (US-084) : dessin hires avec images PRÉDÉCALÉES (une version par décalage de 0 à 5 pixels, déjà
; alignée sur les octets) : plus aucun décalage à l'exécution. MASQUE = 0 : OU seul ; MASQUE = 1 : ET puis OU.
        .cpu "6502"
src   = $F0
dst   = $F2
msk   = $F4
n     = $F6                 ; octets par ligne - 1
h     = $F7
tache = $F8
ECRAN = $A000
LARG  = 10                  ; octets par ligne de l'image prédécalée
HAUT  = 41
TAILLE = LARG*HAUT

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
        lda im_lo,x
        sta src
        lda im_hi,x
        sta src+1
        lda mk_lo,x
        sta msk
        lda mk_hi,x
        sta msk+1
        lda #LARG-1
        sta n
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
row:    ldy n
.if MASQUE
-       lda (dst),y
        and (msk),y
        ora (src),y
        sta (dst),y
        dey
        bpl -
        clc
        lda msk
        adc #LARG
        sta msk
        bcc +
        inc msk+1
+
.else
-       lda (src),y
        ora (dst),y
        sta (dst),y
        dey
        bpl -
.endif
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
im_lo:   .for k = 0, k < 6, k += 1
         .byte <(images+k*TAILLE)
         .next
im_hi:   .for k = 0, k < 6, k += 1
         .byte >(images+k*TAILLE)
         .next
mk_lo:   .for k = 0, k < 6, k += 1
         .byte <(masques+k*TAILLE)
         .next
mk_hi:   .for k = 0, k < 6, k += 1
         .byte >(masques+k*TAILLE)
         .next
images:  .binary "prince6.bin"
masques: .binary "masque6.bin"
