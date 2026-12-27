; scene.asm — textes de l'histoire et scènes de la princesse (US-034)
;
; Programme à part (SCENE.NEO, lancé en $0800) entre l'écran titre et le jeu, puis entre deux niveaux.
; L'appelant a rempli XFER : étape, sablier (chiffre), réglages du joueur (6 octets), état du jeu
; (6 octets). Chaque étape lit un fichier au fil de l'eau (tools/scenes_build.py) ; la dernière lance
; JEU.NEO, qui retrouve réglages et état en HAL_CFG, ou revient au titre (POP.NEO).
; Fichier : palette (48 octets), puis des images : longueur du reste (0 : fin), durée en trames,
; éclair, nombre de tons, nombre de rectangles, tons (canal, fréquence, durée, genre, volume),
; rectangles (descripteur du blitter, x, y), pixels à 4 bits.

NEO = 0

API_COMMAND    = $FF00
API_FUNCTION   = $FF01
API_ERROR      = $FF02
P              = $FF04
API_EXEC       = $FF08
STUB           = $0300
CHANNEL        = 1

ptr     = $F0

        .include "scenedata.inc"      ; XFER, HAL_CFG, HAL_XFER, BUFFER, N_STEPS, GAME, TITLE

        * = $0800
start:
        cld
        tsx
        stx savesp
        stz errors
        lda #$FF                      ; 3,5 : le jeu laisse sa banque ouverte
        sta P
        lda #5
        ldx #3
        jsr api
        stz P                         ; 5,9 : mode 0
        lda #9
        ldx #5
        jsr api
        ldx #0                        ; volume du joueur, de 0 à 10
        lda XFER+2
-       cmp #10
        bcc +
        sbc #10
        inx
        bra -
+       stx level
        lda XFER
play_step:
        sta step
        cmp #GAME
        bcs leave
        jsr play_file                 ; C = 1 : une touche l'a interrompue
        ldx step
        lda step_next,x
        bcc play_step
        lda step_skip,x
        bra play_step

; ------------------------------------------------------------------
; leave : charge le programme suivant et y saute
leave:
        jsr sound_off
        jsr clear
        lda #34                       ; 5,34 : palette d'origine
        ldx #5
        jsr api
        ldx #stub_end-stub_code-1
-       lda stub_code,x
        sta STUB,x
        dex
        bpl -
        lda step
        cmp #GAME
        beq +
        lda #<st_title
        sta st_name+1
        stz st_copy+1                 ; pas d'état à rendre au titre
+       ldx savesp
        txs
        jsr STUB                      ; ne revient qu'en cas d'erreur
.if NEO
        jmp $FFFF
.else
        rts                           ; NeoDOS
.endif

stub_code:
        .logical STUB
st_name:
        lda #<st_game
        sta P
        lda #>st_game
        sta P+1
        stz P+2
        stz P+3
        lda #2                        ; 3,2
        sta API_FUNCTION
        lda #3
        sta API_COMMAND
-       lda API_COMMAND
        bne -
        lda API_ERROR
        bne st_error
st_copy:
        ldx #HAL_XFER
        beq +
-       lda XFER+1,x                  ; de XFER+2 vers HAL_CFG
        sta HAL_CFG-1,x
        dex
        bne -
+       ply                           ; oublie le retour vers les scènes
        ply
        jmp API_EXEC
st_error:
        rts
st_game  .ptext "JEU.NEO"
st_title .ptext "POP.NEO"
        .here
stub_end:
        .cerror stub_end - stub_code > $80, "chargeur : recouvre XFER"

; ------------------------------------------------------------------
; play_file : joue le fichier de l'étape. C = 1 : interrompu. Fichier absent : rien.
play_file:
        lda step
        asl a
        asl a
        tax
        ldy #1
-       lda step_name,x
        cmp #'?'                      ; place du chiffre du sablier
        bne +
        lda XFER+1
+       sta file_name,y
        inx
        iny
        cpy #5
        bne -
        lda #CHANNEL                  ; 3,4 : lecture
        sta P
        lda #<file_name
        sta P+1
        lda #>file_name
        sta P+2
        stz P+3
        lda #4
        ldx #3
        jsr api
        lda API_ERROR
        beq +
        inc errors
        clc
        rts
+       jsr clear
        ldx #48
        ldy #0
        jsr read                      ; palette
        jsr set_palette
        lda #1                        ; la touche déjà enfoncée ne compte pas
        sta held
        jsr clock
        sta due
pf_frame:
        ldx #2
        ldy #0
        jsr read
        lda BUFFER
        ora BUFFER+1
        beq pf_end
        ldx BUFFER
        ldy BUFFER+1
        jsr read
pf_wait:                              ; l'image précédente a fini son temps
        jsr clock
        sec
        sbc due
        bmi pf_wait
        jsr show
        clc
        lda due
        adc BUFFER
        sta due
-       jsr pressed
        bcs pf_cut
        jsr clock                     ; les touches sont lues pendant toute l'image
        sec
        sbc due
        clc
        adc #2                        ; deux trames avant la fin : lire la suivante
        bmi -
        bra pf_frame
pf_end: jsr clock                     ; dernière image : jusqu'au bout
        sec
        sbc due
        bmi pf_end
        jsr close
        clc
        rts
pf_cut: jsr close
        jsr sound_off
        sec
        rts

; read : Y:X octets du fichier vers BUFFER (3,8)
read:
        lda #CHANNEL
        sta P
        lda #<BUFFER
        sta P+1
        lda #>BUFFER
        sta P+2
        stx P+3
        sty P+4
        lda #8
        ldx #3
        jsr api
        lda API_ERROR
        beq +
        inc errors
+       rts
close:
        lda #CHANNEL
        sta P
        lda #5                        ; 3,5
        ldx #3
        jmp api

; show : tons, éclair et rectangles de l'image lue en BUFFER
show:
        lda BUFFER+1                  ; éclair : la couleur 0 devient blanche, puis noire
        beq +
        stz P
        and #$80                      ; $80 : retour au noir, sinon blanc
        eor #$80
        beq sh_dark
        lda #255
        inc flashes
sh_dark:
        sta P+1
        sta P+2
        sta P+3
        lda #32                       ; 5,32
        ldx #5
        jsr api
+       lda #<(BUFFER+4)
        sta ptr
        lda #>(BUFFER+4)
        sta ptr+1
        lda BUFFER+2
        sta count
sh_tone:
        lda count
        beq sh_rects
        dec count
        ldy #3                        ; canal, fréquence, durée
-       lda (ptr),y
        sta P,y
        dey
        bpl -
        stz P+4
        stz P+5                       ; pas de glissement
        stz P+6
        ldy #4
        lda (ptr),y
        sta P+7                       ; genre
        iny
        lda (ptr),y
        tax
        lda #0
        ldy level                     ; volume du ton (0 à 10) x volume réglé (0 à 10)
        beq +
-       clc
        adc times,x
        dey
        bne -
+       sta P+8
        lda #7                        ; 8,7
        ldx #8
        jsr checked
        inc tones
        lda #6
        jsr advance
        bra sh_tone
sh_rects:
        lda BUFFER+3
        sta count
sh_rect:
        lda count
        beq sh_done
        dec count
        stz P                         ; 12,4 : copie, octets
        lda ptr
        sta P+1
        lda ptr+1
        sta P+2
        ldy #12
        lda (ptr),y
        sta P+3
        iny
        lda (ptr),y
        sta P+4
        iny
        lda (ptr),y
        sta P+5
        stz P+6
        stz P+7
        lda #4
        ldx #12
        jsr checked
        lda #15
        jsr advance
        bra sh_rect
sh_done:
        inc frames
        bne +
        inc frames+1
+       rts
times   .byte 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10

advance:                              ; ptr += A
        clc
        adc ptr
        sta ptr
        bcc +
        inc ptr+1
+       rts

checked:                              ; api, erreurs comptées
        jsr api
        lda API_ERROR
        beq +
        inc errors
+       rts

set_palette:                          ; 5,32 : 16 couleurs lues en BUFFER
        ldy #0
        ldx #0
-       stx P
        lda BUFFER,y
        sta P+1
        lda BUFFER+1,y
        sta P+2
        lda BUFFER+2,y
        sta P+3
        iny
        iny
        iny
        phx
        phy
        lda #32
        ldx #5
        jsr api
        ply
        plx
        inx
        cpx #16
        bne -
        rts

clear:                                ; 2,12
        lda #12
        ldx #2
        jmp api
sound_off:                            ; 8,1
        lda #1
        ldx #8
        jmp api
clock:                                ; 5,37 : trames, à 60 par seconde
        lda #37
        ldx #5
        jsr api
        lda P
        rts

; pressed : C = 1 si une touche ou un bouton vient d'être enfoncé. L'état des commandes est lu aussi :
; une touche du jeu encore tenue se répète, avec des temps morts, et passerait la scène à elle seule
pressed:
        lda #1                        ; 2,1 : caractère frappé
        ldx #2
        jsr api
        lda P
        sta now
        lda #1                        ; 7,1 : directions et boutons
        ldx #7
        jsr api
        lda P
        tsb now
        ldy #5                        ; les cinq touches choisies par le joueur
-       lda XFER+2,y
        beq +
        sta P
        lda #2                        ; 1,2
        ldx #1
        jsr api
        lda P
        tsb now
+       dey
        bne -
        lda now
        bne +
        stz held                      ; tout est relâché
        clc
        rts
+       lda held
        cmp #1                        ; encore la touche d'avant : C = 1, à inverser
        lda #0
        rol a
        eor #1
        lsr a
        rts

api:
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts

savesp   .byte 0
step     .byte 0
level    .byte 0
due      .byte 0
count    .byte 0
held     .byte 0
now      .byte 0
errors   .byte 0                      ; essais
flashes  .byte 0
tones    .byte 0
frames   .word 0
file_name .text 8, "0000.BIN"
        .include "steps.inc"          ; step_name, step_next, step_skip
        .cerror * > BUFFER, "programme des scènes : recouvre BUFFER"
