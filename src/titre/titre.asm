; titre.asm — écran titre, coureur, menu, réglages et musique (US-095 à US-100)
;
; Programme à part (POP.NEO, lancé en $0800) : il affiche TITRE.BIN, joue la musique, règle les
; touches et le volume (POP.CFG sur la clé), puis charge le début de l'histoire (SCENE.NEO) par 3,2
; et y saute. Le bout de code qui charge est en $0300, hors des programmes ; il pose les réglages en
; XFER, d'où les scènes les donnent au jeu (JEU.NEO). Dans le jeu, Q pendant la pause recharge ce programme.
; Données générées par tools/titre_build.py : titredata.inc.

NEO = 0

API_COMMAND    = $FF00
API_FUNCTION   = $FF01
API_ERROR      = $FF02
P              = $FF04
API_EXEC       = $FF08
STUB           = $0300

ptr     = $F0
mptr    = $F2                         ; 4 pointeurs : la musique, un par canal
PANEL_Y = 158                         ; panneau du menu : lignes 158 à 232
PANEL_H = 75
DARK = 0
INK  = 10
GOLD = 14
N_KEYS = 5

        .include "titredata.inc"      ; XFER, musique, volumes

        * = $0800
start:
        cld
        tsx
        stx savesp
        lda #0                        ; 5,9 : mode 0
        sta P
        lda #9
        ldx #5
        jsr api
        jsr load_config
        jsr load_picture
        jsr set_volume
        jsr music_start
        jsr run_start
        stz sel
main_menu:
        lda #<main_items
        ldx #>main_items
        ldy #3
        jsr set_menu
mm_draw:
        jsr draw_menu
mm_wait:
        jsr get_input
        jsr move_sel
        bcs mm_draw
        and #$10
        beq mm_wait
        lda sel
        beq play
        cmp #1
        bne +
        jmp settings
+       cmp #2
        bne +
        jmp about
+       ; ---- quitter
        jsr sound_off
        lda #34                       ; 5,34 : palette d'origine
        ldx #5
        jsr api
        lda #12                       ; 2,12 : écran effacé
        ldx #2
        jsr api
.if NEO
        jmp $FFFF
.else
        ldx savesp
        txs
        rts                           ; NeoDOS
.endif

; ------------------------------------------------------------------
; play : charge le début de l'histoire (SCENE.NEO), qui mène au jeu ; les réglages passent par XFER
play:
        jsr sound_off
        ldx level
        lda game_volume,x
        sta stub_cfg
        jsr is_custom                 ; touches d'usine : zéro, le jeu lit la manette du firmware
        ldx #N_KEYS-1
-       lda #0
        bcc +
        lda keys,x
+       sta stub_cfg+1,x
        dex
        bpl -
        ldx #stub_end-stub_code-1
-       lda stub_code,x
        sta STUB,x
        dex
        bpl -
        ldx savesp                    ; la pile rendue comme à l'arrivée
        txs
        jsr STUB                      ; ne revient qu'en cas d'erreur
        jsr music_start
        lda #<err_game
        ldx #>err_game
        jsr message
        jmp main_menu

stub_code:
        .logical STUB
        lda #<game_name
        sta P
        lda #>game_name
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
        bne +
        ldx #N_KEYS
-       lda cfg,x
        sta XFER+2,x
        stz XFER+8,x                  ; pas d'état : une partie neuve
        dex
        bpl -
        stz XFER                      ; première étape
        ply                           ; oublie le retour vers le titre
        ply
        jmp API_EXEC
+       rts
game_name .ptext "SCENE.NEO"
cfg     .fill N_KEYS+1, 0
        .here
stub_end:
stub_cfg = stub_end-N_KEYS-1

; ------------------------------------------------------------------
; À propos : une page de texte, jusqu'à la prochaine commande
about:
        jsr restore_panel
        lda #162
        sta ty
        lda #GOLD                     ; première ligne dorée
        sta color
        stz line
ab_loop:
        lda #48
        sta tx
        ldy line
        ldx about_lines+1,y
        lda about_lines,y
        jsr draw_text
        lda #INK
        sta color
        clc
        lda ty
        adc #11
        sta ty
        inc line
        inc line
        lda line
        cmp #about_end-about_lines
        bne ab_loop
        jsr get_input
        lda #2                        ; retour sur « ABOUT »
        sta sel
        jmp main_menu

; ------------------------------------------------------------------
; Réglages : deux sous-menus, volume et touches ; « BACK » d'un sous-menu enregistre
settings:
        stz sel
se_menu:
        lda #<set_items
        ldx #>set_items
        ldy #0
        jsr set_menu
se_draw:
        jsr draw_menu
se_wait:
        jsr get_input
        jsr move_sel
        bcs se_draw
        and #$10
        beq se_wait
        lda sel
        beq volume_menu
        cmp #1
        beq keys_menu
        lda #1                        ; retour au menu principal, sur « SETTINGS »
        sta sel
        jmp main_menu

volume_menu:                          ; gauche et droite règlent le volume, sur toute ligne
        stz sel
        lda #<volume_items
        ldx #>volume_items
        ldy #1
        jsr set_menu
vo_draw:
        jsr draw_menu
vo_wait:
        jsr get_input
        jsr move_sel
        bcs vo_draw
        lsr a                         ; gauche
        bcc +
        lda level
        beq vo_wait
        dec level
        bra vo_set
+       lsr a                         ; droite
        bcc +
        lda level
        cmp #10
        bcs vo_wait
        inc level
vo_set: jsr set_volume
        bra vo_draw
+       and #$04                      ; bit 4, décalé deux fois : choisir
        beq vo_wait
        lda sel
        beq vo_wait
        jsr save_config
        stz sel
        jmp se_menu

keys_menu:                            ; cinq touches, touches d'usine, retour
        stz sel
        lda #<key_items
        ldx #>key_items
        ldy #2
        jsr set_menu
ke_draw:
        jsr draw_menu
ke_wait:
        jsr get_input
        jsr move_sel
        bcs ke_draw
        and #$10
        beq ke_wait
        lda sel
        cmp #N_KEYS
        bcc ke_key
        beq ke_default
        jsr save_config
        lda #1
        sta sel
        jmp se_menu
ke_key: jsr capture
        bra ke_draw
ke_default:
        ldx #2*N_KEYS-1
-       lda def_keys,x
        sta keys,x
        dex
        bpl -
        bra ke_draw

; capture : la prochaine touche frappée devient celle de l'action sel ; si une autre action
; l'avait, les deux touches s'échangent. Entrée ou Échap : abandon.
capture:
        lda #<press_key
        ldx #>press_key
        jsr show_value
-       jsr tick                      ; la touche qui a choisi la ligne est relâchée
        jsr scan_keys
        bcs -
        jsr drain
-       jsr tick
        jsr scan_keys
        bcc -
        sta newkey
        jsr tick
        jsr drain                     ; son caractère, pour l'afficher
        sta newchar
        lda newkey
        cmp #$28
        beq cp_end
        cmp #$29
        beq cp_end
        ldy sel
        ldx #N_KEYS-1                 ; déjà prise : échange
-       cmp keys,x
        bne +
        pha
        lda keys,y
        sta keys,x
        lda chars,y
        sta chars,x
        pla
+       dex
        bpl -
        sta keys,y
        lda newchar
        sta chars,y
cp_end:
-       jsr tick
        jsr scan_keys
        bcs -
        jsr drain
        lda #$ff
        sta prev
        rts

; scan_keys : C = 1 et A = code de la première touche enfoncée (1,2)
scan_keys:
        ldy #4
sk_loop:
        cpy #$39                      ; verrouillages : ignorés
        beq sk_next
        cpy #$47
        beq sk_next
        cpy #$53
        beq sk_next
        sty P
        lda #2
        ldx #1
        jsr api
        lda P
        bne sk_found
sk_next:
        iny
        cpy #$65
        bne sk_loop
        clc
        rts
sk_found:
        tya
        sec
        rts

; is_custom : C = 1 si une touche diffère de celles d'usine
is_custom:
        ldx #N_KEYS-1
-       lda keys,x
        cmp def_keys,x
        bne +
        dex
        bpl -
        clc
        rts
+       sec
        rts

; ------------------------------------------------------------------
; Entrées : get_input attend une nouvelle commande. Bits 0 gauche, 1 droite, 2 haut, 3 bas,
; 4 choisir (bouton, Entrée ou Espace).
get_input:
        jsr tick
        lda #1                        ; 7,1
        ldx #7
        jsr api
        lda P
        tay
        and #$F0
        beq +
        tya
        and #$0F
        ora #$10
        tay
+       sty cur
        lda prev
        eor #$FF
        and cur
        sta input
        sty prev
        jsr drain
        cmp #13
        beq +
        cmp #' '
        bne gi_test
+       lda #$10
        tsb input
gi_test:
        lda input
        beq get_input
        rts

; drain : vide la file du clavier ; A = dernier caractère, 0 si elle était vide
drain:
        stz lastchar
-       lda #1                        ; 2,1
        ldx #2
        jsr api
        lda P
        beq +
        sta lastchar
        bra -
+       lda lastchar
        rts

; tick : attend la trame suivante, et entretient la musique
tick:
        lda #37                       ; 5,37
        ldx #5
        jsr api
        lda P
        cmp lastframe
        beq tick
        sta lastframe
        jsr run_play
        jmp music_play

; move_sel : haut ou bas change de ligne (C = 1) ; sinon A = commande
move_sel:
        lda input
        and #$04
        beq +
        lda sel
        bne ms_up
        lda count
ms_up:  dec a
        bra ms_set
+       lda input
        and #$08
        beq ms_none
        lda sel
        ina
        cmp count
        bne ms_set
        lda #0
ms_set: sta sel
        sec
        rts
ms_none:
        lda input
        clc
        rts

; ------------------------------------------------------------------
; Affichage
set_menu:                             ; X:A = lignes (adresse des textes), Y = genre de menu
        sta items
        stx items+1
        sty kind
        lda kind_count,y
        sta count
        lda kind_y,y
        sta first_y
        lda kind_step,y
        sta step_y
        rts
;                 réglages, volume, touches, menu principal
kind_count  .byte 3, 2, N_KEYS+2, 4
kind_y      .byte 171, 180, 161, 166
kind_step   .byte 18, 18, 10, 16

draw_menu:
        jsr restore_panel
        stz line
dm_loop:
        lda line
        asl a
        tay
        lda items
        sta ptr
        lda items+1
        sta ptr+1
        lda (ptr),y
        pha
        iny
        lda (ptr),y
        tax
        jsr line_color
        lda #80                       ; avec valeurs : à gauche ; menu simple : centré à l'œil
        ldy kind
        beq dm_plain
        cpy #3
        bne +
dm_plain:
        lda #136
+       sta tx
        pla
        jsr draw_text
        lda line
        cmp sel
        bne +
        lda tx                        ; repère de la ligne choisie
        sec
        sbc #14
        sta tx
        lda #<marker
        ldx #>marker
        jsr draw_text
+       jsr draw_value
        inc line
        lda line
        cmp count
        bne dm_loop
        rts

line_color:                           ; ligne -> ty et couleur ; X gardé
        phx
        lda first_y
        ldy line
        beq +
-       clc
        adc step_y
        dey
        bne -
+       sta ty
        ldy #INK
        lda line
        cmp sel
        bne +
        ldy #GOLD
+       sty color
        plx
        rts

draw_value:                           ; valeur de la ligne, si elle en a une
        lda #180
        sta tx
        ldx line
        lda kind
        beq dv_none
        cmp #2
        beq dv_keys
        bcs dv_none
        txa
        bne dv_none
        jmp draw_volume
dv_none:
        rts
dv_keys:
        cpx #N_KEYS
        bcs dv_none
        lda chars,x
        cmp #'a'
        bcc +
        cmp #'z'+1
        bcs +
        and #$DF
+       cmp #33
        bcc dv_name
        cmp #127
        bcs dv_name
        sta buffer+1
        lda #1
        sta buffer
dv_buffer:
        lda #<buffer
        ldx #>buffer
        jmp draw_text
dv_name:
        lda keys,x
        ldy #0
-       cmp key_names,y
        beq dv_found
        pha
        tya
        clc
        adc #key_name2-key_names
        tay
        pla
        cpy #key_names_end-key_names
        bne -
        pha                           ; sans nom : son code
        lsr a
        lsr a
        lsr a
        lsr a
        jsr nibble
        sta key_code+6
        pla
        and #$0F
        jsr nibble
        sta key_code+7
        lda #<key_code
        ldx #>key_code
        jmp draw_text
dv_found:
        tya
        sec                           ; + 1 : le nom suit le code
        adc #<key_names
        ldx #>key_names
        bcc +
        inx
+       jmp draw_text

; volume : dix barres de hauteur croissante, dorées jusqu'au niveau choisi
draw_volume:
        stz bar
        lda #BAR_X
        sta bar_params+3
        lda #4                        ; hauteur de la première
        sta bar_rect+9
dv_bar: sec                           ; toutes posées sur la même ligne
        lda #BAR_BASE
        sbc bar_rect+9
        sta bar_params+5
        ldy #0                        ; éteinte
        lda bar
        cmp level
        bcs +
        ldy #2                        ; allumée
+       lda bar_colors,y              ; ombre, sur toute la largeur
        ldx #BAR_W
        jsr draw_bar
        lda bar_colors+1,y            ; face, plus étroite
        ldx #BAR_W-2
        jsr draw_bar
        clc
        lda bar_params+3
        adc #BAR_W+3
        sta bar_params+3
        inc bar_rect+9
        inc bar_rect+9
        inc bar
        lda bar
        cmp #10
        bne dv_bar
        rts
draw_bar:                             ; couleur A, largeur X ; Y gardé
        sta bar_rect+8
        stx bar_rect+10
        phy
        ldx #7
-       lda bar_params,x
        sta P,x
        dex
        bpl -
        lda #4                        ; 12,4
        ldx #12
        jsr api
        ply
        rts
BAR_X = 144
BAR_W = 8
        .cerror BAR_X+9*(BAR_W+3) > 255, "barres du volume : position sur 8 bits"
BAR_BASE = 190
bar_colors  .byte 1, 8, 13, 14        ; ombre et face, éteinte puis allumée
bar_params  .byte 2, <bar_rect, >bar_rect, 0, 0, 0, 0, 0     ; 2 : couleur pleine
bar_rect    .byte <blank, >blank, 0, 0, 0, 0, 0, 1, 0, 0, BAR_W, 0
bar         .byte 0

nibble: cmp #10
        bcc +
        adc #6
+       adc #'0'
        rts

show_value:                           ; X:A à la place de la valeur de la ligne choisie
        pha
        phx
        jsr restore_panel             ; et rien d'autre : la question est seule à l'écran
        lda sel
        sta line
        jsr line_color
        lda #80
        sta tx
        lda sel
        asl a
        tay
        ldx key_items+1,y
        lda key_items,y
        jsr draw_text
        lda #180
        sta tx
        plx
        pla
        jmp draw_text

message:                              ; X:A seul au milieu du panneau, jusqu'à une commande
        pha
        phx
        jsr restore_panel
        lda #60
        sta tx
        lda #190
        sta ty
        lda #GOLD
        sta color
        plx
        pla
        jsr draw_text
        jmp get_input

; draw_text : chaîne X:A en (tx, ty), ombre comprise
draw_text:
        sta P+4
        stx P+5
        sta text
        stx text+1
        lda tx
        ina
        sta P
        stz P+1
        lda ty
        ina
        sta P+2
        stz P+3
        lda #1                        ; ombre : bleu nuit
        jsr put_text
        lda tx
        sta P
        stz P+1
        lda ty
        sta P+2
        stz P+3
        lda text
        sta P+4
        lda text+1
        sta P+5
        lda color
put_text:                             ; couleur A ; P : position et chaîne
        sta tcolor
        ldx #5
-       lda P,x
        sta saved,x
        dex
        bpl -
        lda tcolor
        sta P
        lda #64                       ; 5,64
        ldx #5
        jsr api
        stz P
        lda #65                       ; 5,65 : fond transparent
        ldx #5
        jsr api
        ldx #5
-       lda saved,x
        sta P,x
        dex
        bpl -
        lda #6                        ; 5,6
        ldx #5
        jmp api

; restore_panel : efface le texte du panneau, dont l'intérieur est noir (12,4)
restore_panel:
        ldx #7
-       lda clear_params,x
        sta P,x
        dex
        bpl -
        lda #4
        ldx #12
        jmp api
clear_params .byte 0, <clear_rect, >clear_rect, 40, 0, PANEL_Y, 0, 0
clear_rect  .byte <blank, >blank, 0, 0, 0, 0, 2, 0, 0, PANEL_H, 0, 1    ; 256 points par ligne
blank       .fill 32, 0

; ------------------------------------------------------------------
; load_picture : TITRE.BIN = 16 couleurs (48 octets), puis 320x240 octets. L'écran reste noir
; pendant la lecture. Sans le fichier, le menu s'affiche sur fond noir.
load_picture:
        lda #<pic_name
        ldx #>pic_name
        ldy #0
        jsr open_file
        bne lp_done
        ldx #<palette
        ldy #>palette
        lda #48
        jsr read_ram
        lda #0
        jsr set_palette               ; tout en noir
        ldy #0
lp_part:
        lda #1                        ; 3,27 vers l'écran
        sta P
        ldx #0
-       lda pic_parts,y
        sta P+1,x
        iny
        inx
        cpx #5
        bne -
        phy
        lda #27
        ldx #3
        jsr api
        ply
        cpy #20
        bne lp_part
        lda API_ERROR                 ; décor et images du coureur lus
        bne +
        inc runner
+       jsr close_file
lp_done:
        lda #$FF
        ; set_palette : A = $FF les couleurs lues, 0 tout en noir
set_palette:
        sta mask
        ldx #0
        ldy #0
-       stx P
        lda palette,y
        and mask
        sta P+1
        lda palette+1,y
        and mask
        sta P+2
        lda palette+2,y
        and mask
        sta P+3
        iny
        iny
        iny
        phx
        phy
        lda #32                       ; 5,32
        ldx #5
        jsr api
        ply
        plx
        inx
        cpx #16
        bne -
        rts
pic_parts   .byte $80, 0, 0, 0, $80
            .byte $80, 0, $80, 0, $80
            .byte $81, 0, 0, <11264, >11264
            .byte $90, <RUN_DATA, >RUN_DATA, <RUN_SIZE, >RUN_SIZE

; ------------------------------------------------------------------
; Réglages sur la clé : « POP1 », volume, 5 touches, 5 caractères, somme
CFG_SIZE = 16
load_config:
        lda #<cfg_name
        ldx #>cfg_name
        ldy #0
        jsr open_file
        bne lc_default
        ldx #<config
        ldy #>config
        lda #CFG_SIZE
        jsr read_ram
        jsr close_file
        ldx #3
-       lda config,x
        cmp signature,x
        bne lc_default
        dex
        bpl -
        jsr checksum
        cmp config+CFG_SIZE-1
        bne lc_default
        lda level
        cmp #11
        bcs lc_default
        rts
lc_default:
        ldx #CFG_SIZE-1
-       lda signature,x
        sta config,x
        dex
        bpl -
        rts

save_config:
        jsr checksum
        sta config+CFG_SIZE-1
        lda #<cfg_name
        ldx #>cfg_name
        ldy #3                        ; créé ou remplacé
        jsr open_file
        bne sc_error
        ldx #<config
        ldy #>config
        lda #CFG_SIZE
        jsr file_params
        lda #9                        ; 3,9
        ldx #3
        jsr api
        lda API_ERROR
        pha
        jsr close_file
        pla
        bne sc_error
        rts
sc_error:
        lda #<err_save
        ldx #>err_save
        jmp message

checksum:
        ldx #CFG_SIZE-2
        lda #$5A
-       clc
        adc config,x
        dex
        bpl -
        rts

open_file:                            ; X:A = nom, Y = mode ; Z = 1 : ouvert (canal 1)
        pha
        phx
        phy
        jsr close_file
        ply
        plx
        pla
        sta P+1
        stx P+2
        sty P+3
        lda #1
        sta P
        lda #4                        ; 3,4
        ldx #3
        jsr api
        lda API_ERROR
        rts
close_file:
        lda #1
        sta P
        lda #5                        ; 3,5
        ldx #3
        jmp api
file_params:                          ; Y:X = adresse, A = longueur
        stx P+1
        sty P+2
        sta P+3
        stz P+4
        lda #1
        sta P
        rts
read_ram:
        jsr file_params
        lda #8                        ; 3,8
        ldx #3
        jmp api

; ------------------------------------------------------------------
; Le prince court d'un bord à l'autre, puis reparaît à gauche. En mémoire graphique : la bande de
; décor (RUN_STRIP, prolongée d'une case de chaque côté), 8 images, et une case où décor et prince
; sont composés avant d'être copiés à l'écran : pas de clignotement. La case déborde assez à gauche
; pour effacer la position précédente. run_x : bord droit du prince.
run_start:
        stz run_x
        stz run_x+1
        stz run_frame
        lda #RUN_PERIOD
        sta run_ticks
        rts
run_play:
        lda runner
        beq +
        dec run_ticks
        beq rp_draw
+       rts
rp_draw:
        lda #RUN_PERIOD
        sta run_ticks
        clc                           ; décor sous la case : bande + run_x + 4
        lda run_x
        adc #<(RUN_STRIP+RUN_W-RUN_BACK)
        sta strip_rect
        lda run_x+1
        adc #>(RUN_STRIP+RUN_W-RUN_BACK)
        sta strip_rect+1
        lda #0
        ldx #<strip_rect
        ldy #>strip_rect
        jsr run_compose
        ldx run_frame
        lda run_lo,x
        sta image_rect
        lda run_hi,x
        sta image_rect+1
        lda #1                        ; prince, sauf la valeur transparente
        ldx #<image_rect
        ldy #>image_rect
        jsr run_compose
        stz P                         ; 12,4 : case -> écran, coupée aux bords
        lda #<tile_rect
        sta P+1
        lda #>tile_rect
        sta P+2
        sec
        lda run_x
        sbc #RUN_BACK
        sta P+3
        lda run_x+1
        sbc #0
        sta P+4
        lda #RUN_Y
        sta P+5
        stz P+6
        stz P+7
        lda #4
        ldx #12
        jsr run_api
        ldx run_frame                 ; avance de cette image, puis image suivante
        clc
        lda run_x
        adc run_step,x
        sta run_x
        bcc +
        inc run_x+1
+       inx
        cpx #8
        bcc +
        ldx #0
+       stx run_frame
        lda run_x+1
        beq rp_none
        lda run_x
        cmp #<RUN_END
        bcc rp_none
        jsr run_start                 ; sorti à droite : une courte absence, puis à gauche
        lda #90
        sta run_ticks
        inc run_laps
rp_none:
        rts

run_compose:                          ; 12,3 : action A, source Y:X, vers la case
        sta P
        stx P+1
        sty P+2
        lda #<tile_rect
        sta P+3
        lda #>tile_rect
        sta P+4
        lda #3
        ldx #12
run_api:
        jsr api
        lda API_ERROR
        beq +
        inc run_errors
+       rts
;           adresse, page, 0, pas (16 bits), format, transparent, plein, lignes, largeur (16 bits)
strip_rect  .byte 0, 0, $90, 0, <RUN_STRIDE, >RUN_STRIDE, 0, 0, 0, RUN_H, RUN_W, 0
image_rect  .byte 0, 0, $90, 0, RUN_W/2, 0, 1, RUN_CLEAR, 0, RUN_H, RUN_W, 0
tile_rect   .byte <RUN_TILE, >RUN_TILE, $90, 0, RUN_W, 0, 0, 0, 0, RUN_H, RUN_W, 0

; ------------------------------------------------------------------
; Musique : quatre canaux (mélodie, basse, percussion, écho). Un ton : fréquence, durée en
; centièmes, genre (0 carré, 1 bruit, 2 silence) ; durée nulle : reprendre au début.
music_start:
        jsr sound_off
        ldx #7
-       lda music_table,x
        sta mptr,x
        dex
        bpl -
        rts
sound_off:
        lda #1                        ; 8,1
        ldx #8
        jmp api

set_volume:                           ; volumes des canaux pour le niveau choisi
        lda level
        asl a
        asl a
        tax
        ldy #0
-       lda music_volume,x
        sta chvol,y
        inx
        iny
        cpy #4
        bne -
        rts

music_play:                           ; par trame : un ton de plus aux files courtes
        lda #3
        sta chan
mp_loop:
        lda chan
        sta P
        lda #6                        ; 8,6
        ldx #8
        jsr api
        lda P
        cmp #4
        bcs mp_next
        lda chan
        asl a
        tax
        lda mptr,x
        sta ptr
        lda mptr+1,x
        sta ptr+1
        ldy #2
        lda (ptr),y
        bne +
        lda music_table,x             ; fin : reprise
        sta ptr
        lda music_table+1,x
        sta ptr+1
+       clc
        lda ptr
        adc #4
        sta mptr,x
        lda ptr+1
        adc #0
        sta mptr+1,x
        lda chan
        sta P
        lda (ptr)
        sta P+1
        ldy #1
        lda (ptr),y
        sta P+2
        iny
        lda (ptr),y
        sta P+3
        stz P+4
        stz P+5
        stz P+6
        iny
        lda (ptr),y
        ldx chan
        ldy chvol,x
        cmp #2
        bne +
        lda #0                        ; silence : un ton de volume nul
        tay
+       sta P+7
        sty P+8
        lda #7                        ; 8,7
        ldx #8
        jsr api
        lda API_ERROR
        beq mp_next
        inc music_errors
mp_next:
        dec chan
        bmi +
        jmp mp_loop
+       rts

; ------------------------------------------------------------------
api:
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts

; ---- textes -------------------------------------------------------
main_items  .word t_play, t_settings, t_about, t_quit
set_items   .word t_volumes, t_keys, t_back
volume_items .word t_volume, t_back
key_items   .word t_left, t_right, t_up, t_down, t_action, t_default, t_back
t_play      .ptext "PLAY"
t_settings  .ptext "SETTINGS"
t_quit      .ptext "QUIT"
t_about     .ptext "ABOUT"
about_lines .word t_version, t_author, t_port, t_board, t_owner, t_study
about_end
t_author    .ptext "Apple II original: Jordan Mechner"
t_port      .ptext "Neo6502 port: bmarty, 2026"
t_board     .ptext "Runs on the Trinity firmware"
t_owner     .ptext "Prince of Persia franchise: Ubisoft"
t_study     .ptext "Non-commercial project, for study"
t_volumes   .ptext "VOLUME"
t_keys      .ptext "KEYS"
t_left      .ptext "Left"
t_right     .ptext "Right"
t_up        .ptext "Up / jump"
t_down      .ptext "Down / crouch"
t_action    .ptext "Action"
t_volume    .ptext "Volume"
t_default   .ptext "Default keys"
t_back      .ptext "BACK"
marker      .ptext ">"
press_key   .ptext "press a key"
err_save    .ptext "Settings could not be saved"
err_game    .ptext "JEU.NEO could not be loaded"
key_code    .ptext "Key $00"
pic_name    .ptext "TITRE.BIN"
cfg_name    .ptext "POP.CFG"
key_names                             ; code, puis nom ; entrées de même taille
        .byte $50
        .ptext "Left     "
key_name2
        .byte $4F
        .ptext "Right    "
        .byte $52
        .ptext "Up       "
        .byte $51
        .ptext "Down     "
        .byte $2C
        .ptext "Space    "
        .byte $2B
        .ptext "Tab      "
        .byte $2A
        .ptext "Backspace"
        .byte $49
        .ptext "Insert   "
        .byte $4C
        .ptext "Delete   "
        .byte $4A
        .ptext "Home     "
        .byte $4D
        .ptext "End      "
        .byte $4B
        .ptext "Page up  "
        .byte $4E
        .ptext "Page down"
key_names_end

; ---- réglages d'usine, dans l'ordre du fichier ----------------------
signature   .text "POP1"
            .byte 5                   ; volume
def_keys    .byte $50, $4F, $52, $51, $1D       ; flèches et Z (QWERTY)
            .byte 0, 0, 0, 0, 'Z'
            .byte 0
; ---- variables ------------------------------------------------------
config      .fill 4, 0
level       .byte 0
keys        .fill N_KEYS, 0
chars       .fill N_KEYS, 0
            .byte 0
savesp      .byte 0
sel         .byte 0
count       .byte 0
kind        .byte 0
items       .word 0
first_y     .byte 0
step_y      .byte 0
line        .byte 0
input       .byte 0
cur         .byte 0
prev        .byte $FF
lastchar    .byte 0
lastframe   .byte 0
newkey      .byte 0
newchar     .byte 0
tx          .byte 0
ty          .byte 0
color       .byte 0
tcolor      .byte 0
text        .word 0
saved       .fill 6, 0
mask        .byte 0
chan        .byte 0
chvol       .fill 4, 0
music_errors .byte 0
runner      .byte 0                   ; 1 : images du coureur chargées
run_x       .word 0
run_frame   .byte 0
run_ticks   .byte 0
run_laps    .byte 0
run_errors  .byte 0
buffer      .fill 12, 0
palette     .fill 48, 0
