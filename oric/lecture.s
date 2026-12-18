; Essai 1 (US-084) : lire un fichier de 32 Ko de la clé USB par l'API de la LOCI, puis le copier de la XRAM
; vers la RAM de l'Oric. Étapes repérées par des étiquettes (points d'arrêt de oric/mesure.py) :
; debut, apres_ouverture, apres_lecture, apres_copie. En cas d'erreur, le programme s'arrête en `erreur`.
        .cpu "6502"
MIA_RW0    = $03A4
MIA_STEP0  = $03A5
MIA_ADDR0  = $03A6
MIA_XSTACK = $03AC
MIA_ERRNO  = $03AD
MIA_OP     = $03AF
MIA_SPIN   = $03B0
MIA_A      = $03B4
OP_OPEN      = $14
OP_CLOSE     = $15
OP_READ_XRAM = $17
O_RDONLY     = $01
TAILLE     = $8000          ; octets lus
DEST       = $2000          ; destination en RAM (jusqu'à $9FFF)
ptr        = $F0

        * = $0500
debut:  sei
        cld
        ldx #$FF
        txs
        ldx #nom_fin-nom-1  ; la pile de la LOCI reçoit le nom à l'envers
-       lda nom,x
        sta MIA_XSTACK
        dex
        bpl -
        lda #O_RDONLY
        sta MIA_A
        lda #OP_OPEN
        jsr op
        cpx #$FF
        beq erreur
        sta fd
apres_ouverture:
        lda #>0             ; adresse XRAM 0
        sta MIA_XSTACK
        lda #<0
        sta MIA_XSTACK
        lda #>TAILLE
        sta MIA_XSTACK
        lda #<TAILLE
        sta MIA_XSTACK
        lda fd
        sta MIA_A
        lda #OP_READ_XRAM
        jsr op
        cpx #$FF
        beq erreur
        lda fd
        sta MIA_A
        lda #OP_CLOSE
        jsr op
apres_lecture:
        lda #1
        sta MIA_STEP0
        lda #0
        sta MIA_ADDR0
        sta MIA_ADDR0+1
        sta ptr
        lda #>DEST
        sta ptr+1
        ldx #>TAILLE        ; pages à copier
        ldy #0
-       lda MIA_RW0
        sta (ptr),y
        iny
        bne -
        inc ptr+1
        dex
        bne -
apres_copie:
        jmp apres_copie
erreur: jmp erreur

op:     sta MIA_OP
        jmp MIA_SPIN        ; retour : A, X
fd:     .byte 0
nom:    .text "1:/DONNEES.BIN"
nom_fin:
