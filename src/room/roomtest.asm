; roomtest.asm — rendu d'une salle sur Neo6502 avec le code d'origine et la HAL (US-030, US-040)
;
; Le .NEO charge les modules d'origine traduits à leurs adresses (GRAFIX $400 corrigé :
; « drawall » saute dans la HAL, TABLES $E00, FRAMEADV $1290, GAMEBG $4C00,
; CTRLSUBS $D000, niveau $B700), la HAL (src/hal/hal.asm) et ce banc de test en $6000.
; Déroulement :
;   1. HAL : mode 0 et images du décor depuis la clé en mémoire graphique (ADR-004) ;
;   2. VisScrn/SCRNUM/level/BGset1, puis GETSCRNS, ZEROLSTS et SURE d'origine ;
;   3. ajoute une entrée retournée synthétique à la liste mid (test du miroir) ;
;   4. « jsr drawall » par la table de sauts de GRAFIX -> HAL ;
;   5. relit la zone de jeu (280x192) et la compacte en 1 bit/pixel en $9000.
; Mode KID=1 : startkid, décor (DoSure), puis prince (addchars, fast, drawall), puis
; les trames suivantes avec les commandes du joueur (ctrlplayer d'origine) :
;   PLAY=0 : FRAMES-1 trames, commandes prises dans « inputs » (inputs.inc) ;
;   PLAY=1 : boucle sans fin à 12 images/s, clavier ou manette (7,1).
; Bancs d'essai (PLAY=0) : journal en JOURNAL ($2000 ; ailleurs en mode KID car TOPCTRL occupe
; $2000), longueur en $1FFE. Le jeu (PLAY=1) n'écrit ni journal ni enregistrements.
; Données générées : roomdata.inc, inputs.inc.

NEO = 0

API_COMMAND    = $FF00
API_FUNCTION   = $FF01
API_ERROR      = $FF02
P              = $FF04

logLen  = $1FFE
; PACKED (roomdata.inc) : 192 lignes x 35 octets. En mode KID, $C100 recouvre le
; tampon peel et du code d'origine : sans effet, la relecture suit la dernière trame.
; LINEBUF (roomdata.inc) : une ligne relue (280 octets), après PACKED en mode KID

ptr     = $F0
ptr2    = $F2
tptr    = $F4
pptr    = $F6
jptr    = $F8

        .include "roomdata.inc"

        * = HARNESS

start:
        jmp boot
.if KID
        jmp restart           ; $6003 : cible du RESTART d'origine (mort du prince)
.endif
boot:
        tsx
        stx savesp
        sei
        cld                   ; pile conservée : retour à NeoDOS ou au chargeur
        ldx #0                ; le code d'origine suppose à zéro la page zéro et ses
-       stz $00,x             ; variables de $200-$3FF, qu'aucun bloc ne charge
        stz $0200,x
        stz $0300,x
        inx
        bne -
.if !PLAY
        lda #<JOURNAL
        sta logLen
        lda #>JOURNAL
        sta logLen+1
        ldx #<s_title
        ldy #>s_title
        jsr println
.endif

        jsr HAL_INIT          ; mode 0 + images -> mémoire graphique
.if !PLAY
        pha
        lda #'G'
        jsr wchar
        pla
        jsr hex8
        jsr cr
.endif

.if KID
        lda #KIDSTR           ; initmaxstr : 3 points de vie (autre valeur : tests)
        sta POP_origstrength
        lda #KIDMILE          ; initgame : point de reprise non atteint (1 : essais)
        sta POP_milestone
.if PLAY
        jsr HAL_RESUME        ; au retour d'une scène : niveau, force et temps
        beq +
        sta curlevel
+
.endif
        jsr level_start
.if !PLAY
        lda #'S'
        jsr wchar
        lda POP_KidScrn
        jsr hex8
        jsr cr
        lda #'L'
        jsr wchar
        lda POP_bgX
        jsr hex8sp
        lda POP_midX
        jsr hex8sp
        lda POP_fgX
        jsr hex8
        jsr cr
.endif

.if PLAY || FRAMES > 1
        ; ---- trames suivantes : NextFrame d'origine sans gardes, sons ni messages
.if PLAY
        jsr frame_count
        sta lasttick
.else
        stz frameno
        jsr rec_open
.endif
anim_loop:
        jsr read_input
        jsr check_win         ; princesse rejointe : plus rien ne bouge
        bcc +
        jmp frame_done
+
        jsr POP_rnd           ; MainLoop d'origine : le hasard avance à chaque trame
        stz POP_ChgKidStr
        stz POP_ChgOppStr
        stz POP_SongCue       ; pas de son : la musique de mort est déjà « finie »
        jsr POP_misctimers    ; MainLoop d'origine, avant NextFrame
        jsr POP_animmobs
        jsr POP_animtrans
        jsr POP_bonesrise     ; niveau 3 : le squelette se relève
        jsr POP_checkalert
        ; DoKid
        jsr POP_LoadKidwOp
        jsr POP_rereadblocks
        jsr POP_unholy
        jsr POP_ctrlplayer
        lda POP_invert        ; DoKid : mort, l'écran revient à l'endroit
        beq +
        lda POP_CharLife
        bmi +
        lda #2
        sta POP_redrawflg
        stz POP_invert
+
        jsr POP_wtlessflash   ; DoKid : l'apesanteur d'une fiole prend fin
        lda POP_CharScrn
        beq kid_skip
        jsr POP_animchar
        jsr POP_gravity
        jsr POP_addfall
        jsr POP_setupchar
        jsr POP_rereadblocks
        jsr POP_getedges
        jsr POP_firstguard
        jsr POP_checkbarr
        jsr POP_collisions
        jsr POP_checkgate
        jsr POP_checkfloor
        jsr POP_checkpress
        jsr POP_checkspikes
        jsr POP_checkimpale
        jsr POP_checkslice
        jsr POP_shakeloose
kid_skip:
        jsr POP_SaveKid
        jsr do_shad
        jsr POP_checkstrike
        jsr POP_checkstab     ; coups d'épée
        jsr POP_addsfx        ; choc des lames quand un coup est paré
        jsr POP_chgmeters     ; applique les pertes de vie
        jsr POP_cutcheck      ; le prince a-t-il quitté la salle ?
        jsr win_room          ; « PrepCut » d'origine : salle 5 du niveau 14, victoire
        bcc +
        jmp frame_done
+       jsr POP_PrepCut       ; appelle addguard
        jsr POP_cutguard      ; un garde tombé hors de l'écran disparaît
        lda POP_level         ; NextFrame d'origine : au niveau 12, sortir par la salle 23
        cmp #12               ; mène au niveau suivant
        bne +
        lda POP_KidScrn
        cmp #23
        bne +
        inc POP_NextLevel
+
        lda POP_level         ; NextFrame d'origine : au niveau 6, tomber de la salle 1
        cmp #6                ; mène au niveau suivant
        bne +
        lda POP_KidScrn
        cmp #1
        bne +
        lda POP_KidY
        cmp #20
        bcs +
        lda #$ff
        sta POP_KidY
        inc POP_NextLevel
+
        lda POP_cutplan
        beq +
        stz POP_cutplan       ; drawbg : décor de la nouvelle salle
        lda #2
        sta POP_CUTTIMER
        bra bg_draw
+       lda POP_redrawflg     ; « develpatch » d'origine : redessin forcé (écran retourné)
        beq do_fast
        dec POP_redrawflg
bg_draw:
        lda POP_VisScrn
        sta POP_SCRNUM
        jsr POP_ZEROLSTS
        jsr POP_SURE
        jsr POP_zeropeels
        jsr POP_zerored
        jsr POP_drawall
        jsr POP_markmeters    ; drawbg : jauges à dessiner sur le nouveau décor
do_fast:
        lda POP_PAGE          ; un seul point de vie : la jauge clignote. L'original le
        eor #$20              ; doit à ses deux pages écran ; on alterne PAGE ici
        sta POP_PAGE
        lda POP_KidStrength
        cmp #1
        bne +
        jsr POP_markkidmeter
+       lda POP_OppStrength
        cmp #1
        bne +
        jsr POP_markoppmeter
+       jsr POP_ZEROLSTS
        lda POP_VisScrn
        sta POP_SCRNUM
        jsr POP_addchars
        jsr POP_fast
        jsr POP_drawall
        jsr flash
        jsr death_prompt
.if KIDTIME               ; bancs d'essai : sans message de temps, sauf essai demandé
        jsr time_prompt
        jsr timekeep          ; fin de NextFrame d'origine : le temps passe, ou est écoulé
        bcs frame_done
.endif
        jsr check_level       ; escaliers gravis : niveau suivant
frame_done:
.if KID
        jsr POP_playback      ; MainLoop d'origine : jouer les sons de la trame, puis vider la table
        jsr POP_zerosound
.endif
.if PLAY
        jsr HAL_PAUSE         ; Entrée : pause ; puis Q : quitter
        bcs quit
-       jsr frame_count       ; 12 images/s : 5 retours de trame à 60 Hz
        sec
        sbc lasttick
        cmp #5
        bcc -
        jsr frame_count
        sta lasttick
        jmp anim_loop
quit:                         ; retour au titre ; jeu lancé seul : à NeoDOS
        lda #12               ; 2,12 : efface l'écran
        ldx #2
        jsr api
        lda #5                ; 3,5 : ferme POP.BNK
        jsr bank_api
        ldx savesp
        txs
        jsr HAL_TITLE
.if NEO
        jmp $FFFF             ; émulateur : fin
.else
        rts                   ; NeoDOS se recharge depuis la clé
.endif
.else
        jsr rec_write         ; essais : 6 octets par trame dans RECORDS.BIN
        inc frameno
        lda frameno
        cmp #FRAMES-1
        beq +
        jmp anim_loop
+
        jsr rec_close
.if REDRAW                    ; redessin complet (contrôle : même écran qu'en incrémental)
        jsr redraw_all
.endif
.endif
.endif
.else
        lda #SCRN
        sta POP_VisScrn
        sta POP_SCRNUM
        lda #LEVELNO
        sta POP_level
        lda #BGSET
        sta POP_BGset1
        stz POP_KidScrn
        jsr POP_GETSCRNS
        jsr POP_ZEROLSTS
        jsr POP_SURE

        ; entrée retournée synthétique (miroir à la volée)
        ldx POP_midX
        inx
        stx POP_midX
        lda #MIR_X
        sta POP_midX,x
        lda #MIR_OFF
        sta POP_midOFF,x
        lda #MIR_Y
        sta POP_midY,x
        lda #MIR_IMG
        sta POP_midIMG,x
        lda #MIR_OP
        sta POP_midOP,x
        lda #1                ; type 1 = lay (décalage), comme addmidezo d'origine
        sta POP_midTYP,x
        stz POP_midTAB,x
        stz POP_midCU,x       ; fenêtre plein écran
        stz POP_midCL,x
        lda #192
        sta POP_midCD,x
        lda #40
        sta POP_midCR,x

        lda #'L'
        jsr wchar
        lda POP_bgX
        jsr hex8sp
        lda POP_midX
        jsr hex8sp
        lda POP_fgX
        jsr hex8
        jsr cr

        jsr POP_drawall       ; table de sauts d'origine de GRAFIX -> HAL
.endif

.if !PLAY                    ; la boucle de jeu ne finit pas : ni bilan ni relecture
        lda #'E'
        jsr wchar
        lda HAL_ERRORS
        jsr hex8sp
        lda HAL_UNSUP
        jsr hex8
        jsr cr

        jsr readback
        ldx #<s_end
        ldy #>s_end
        jsr println
.if NEO
        jmp $FFFF
.endif
        rts
.endif


; ------------------------------------------------------------------
; do_shad : DoShad d'origine (TOPCTRL.S) — le garde
.if KID && (PLAY || FRAMES > 1)
do_shad:
        lda POP_ShadFace
        cmp #86               ; pas d'adversaire
        beq sh_done
        jsr POP_LoadShadwOp
        jsr POP_rereadblocks
        jsr POP_unholy
        jsr POP_ShadCtrl
        lda POP_CharScrn
        cmp POP_VisScrn
        bne sh_save
        jsr POP_animchar
        lda POP_CharX
        cmp #58-14            ; ScrnLeft - 14
        bcc sh_save
        cmp #197+14           ; ScrnRight + 14
        bcs sh_save
        jsr POP_gravity
        jsr POP_addfall
        jsr POP_setupchar
        jsr POP_rereadblocks
        jsr POP_getedges
        jsr POP_enemycoll
        jsr POP_checkfloor
        jsr POP_checkpress
        jsr POP_checkspikes
        jsr POP_checkimpale
        jsr POP_checkslice2
sh_save:
        jsr POP_SaveShad
sh_done:
        rts
.endif

; ------------------------------------------------------------------
; read_input : manette (bits 0 gauche, 1 droite, 2 haut, 3 bas, 4-7 boutons)
; -> kbdX (-1 gauche, 1 droite), kbdY (-1 haut, 1 bas), BTN0 (bit 7 = enfoncé)
.if KID && (PLAY || FRAMES > 1)
read_input:
.if PLAY
        jsr HAL_INPUT         ; clavier réglé ou manette
.else
        ldx frameno
        lda inputs,x
.endif
        sta buttons
        stz POP_kbdX
        stz POP_kbdY
        stz POP_BTN0
        lsr buttons
        bcc +
        dec POP_kbdX
+       lsr buttons
        bcc +
        inc POP_kbdX
+       lsr buttons
        bcc +
        dec POP_kbdY
+       lsr buttons
        bcc +
        inc POP_kbdY
+       lda buttons
        beq +
        lda #$80
        sta POP_BTN0
+       rts

frame_count:                  ; 5,37
        lda #37
        ldx #5
        jsr api
        lda P
        rts
.endif

.if PLAY || FRAMES > 1
; Limite de temps : fin de NextFrame d'origine (TOPCTRL.S:575). C = 1 : temps écoulé, partie perdue
; (« YouLose » d'origine : scène de la princesse, puis le titre ; sans SCENE.NEO, un message).
timekeep:
        lda POP_level
        cmp #14
        bcs tk_show           ; niveau 14 : le temps ne compte plus
        cmp #13
        bcc tk_tick
        lda POP_exitopen
        bne tk_show           ; niveau 13 : il s'arrête à la mort du vizir
tk_tick:
        jsr POP_KEEPTIME
tk_show:
        jsr POP_SHOWTIME
        lda POP_level
        cmp #13
        bcs tk_safe           ; une dernière chance aux niveaux 13 et 14
        lda POP_MinLeft
        ora POP_SecLeft
        bne tk_safe
.if PLAY
        lda #16               ; YouLose : la chambre vide, puis le titre
        jsr scene
.endif
        lda #1
        sta won
        lda #<HAL_TUP
        ldx #>HAL_TUP
        ldy #PROMPT_Y
        jsr say
        lda #<prompt
        ldx #>prompt
        ldy #PROMPT_Y+12
        jsr say
        sec
        rts
tk_safe:
        clc
        rts

; « XX Minutes Left » (TIMELEFTMSG d'origine) : minutes, ou secondes pendant la dernière minute
time_prompt:
        lda POP_msgtimer
        beq tp_done
        lda POP_message
        cmp #3                ; TimeMsg
        bne tp_done
        jsr POP_getminleft
        lda POP_MinLeft
        cmp #2
        bcs +
        lda POP_SecLeft
+       pha                   ; compte à rebours en BCD : chiffres écrits dans les deux modèles
        lsr
        lsr
        lsr
        lsr
        beq tp_blank          ; zéro de tête effacé
        ora #'0'
        bra tp_hi
tp_blank:
        lda #' '
tp_hi:  sta HAL_TMIN+1
        sta HAL_TSEC+1
        pla
        and #$0f
        ora #'0'
        sta HAL_TMIN+2
        sta HAL_TSEC+2
        lda #<HAL_TMIN
        ldx #>HAL_TMIN
        ldy POP_MinLeft
        cpy #2
        bcs +
        lda #<HAL_TSEC
        ldx #>HAL_TSEC
+       ldy #PROMPT_Y
        jmp say
tp_done:
        rts
.endif

; ------------------------------------------------------------------
api:
        sta API_FUNCTION
        stx API_COMMAND
-       lda API_COMMAND
        bne -
        rts

frameno  .byte 0
lasttick .byte 0
won      .byte 0              ; 1 : princesse rejointe, 2 : bouton relâché depuis
textptr  .word 0
texty    .byte 0
clockset .byte 0              ; essais : l'horloge de départ est chargée
buttons  .byte 0
savesp   .byte 0
        .include "inputs.inc"
py       .byte 0
acc      .byte 0
addr     .fill 3, 0

.if KID
; Banques sur la clé (US-069) : POP.BNK, ouvert au premier chargement et laissé ouvert.
; En tête, une table de décalages sur 4 octets ; un groupe est une suite d'enregistrements
; « adresse, longueur, données » (les 4 octets de tête sont les paramètres de la lecture par
; 3,8 ; adresse $FFFF : mémoire graphique), close par une adresse nulle. Groupes 1 à 14 : les
; niveaux (données et code propre au niveau) ; à partir de BNK_SETS : les images d'adversaire
; (LOADLEVELX d'origine, « rdch4 » : mémoire graphique, zones de RAM et index de la HAL).
BANK_CHANNEL = 2              ; le canal 1 sert aux essais

; load_level : niveau neuf (portes, dalles, sol) et son code, puis les images de l'adversaire
; si le niveau en change
load_level:
        lda curlevel
        jsr bank_load
        ldx curlevel
        lda level_sets-1,x
        cmp loadedset
        beq bk_done
        sta loadedset
        clc
        adc #BNK_SETS         ; et tombe dans bank_load

; bank_load : charge le groupe A
bank_load:
        asl a
        asl a
        sta bnk_head          ; place de son décalage dans la table
        stz bnk_head+1
        stz bnk_head+2
        stz bnk_head+3
        lda bnk_open
        bne +
        lda #5                ; 3,5 : le canal peut venir d'un programme précédent
        jsr bank_api
        lda #<bnk_name
        sta P+1
        lda #>bnk_name
        sta P+2
        stz P+3               ; lecture
        lda #4                ; 3,4
        jsr bank_api
        lda API_ERROR
        bne bk_error
        inc bnk_open
+       jsr bank_seek
        jsr bank_head         ; le décalage du groupe
        bne bk_error
        jsr bank_seek
bk_part:
        jsr bank_head
        bne bk_error
        jsr bank_params
        lda P+1
        ora P+2
        beq bk_done           ; adresse nulle : fin du groupe
        lda P+3
        ora P+4
        beq bk_part
        jsr bank_read
        beq bk_part
bk_error:
        inc HAL_ERRORS
        lda #$ff              ; images à retenter au prochain début de niveau
        sta loadedset
bk_done:
        rts

; bank_head : lit 4 octets dans bnk_head ; bank_read : 3,8, destination et longueur posées.
; Z = 1 si tout a été lu.
bank_head:
        lda #<bnk_head
        sta P+1
        lda #>bnk_head
        sta P+2
        lda #4
        sta P+3
        stz P+4
bank_read:
        lda P+3
        sta bnk_len
        lda P+4
        sta bnk_len+1
        lda #8
        jsr bank_api
        lda API_ERROR
        bne +
        lda P+3               ; longueur lue
        eor bnk_len
        bne +
        lda P+4
        eor bnk_len+1
+       rts

bank_seek:
        jsr bank_params
        lda #6                ; 3,6
bank_api:
        ldx #BANK_CHANNEL
        stx P
        ldx #3
        jmp api

bank_params:                  ; P+1..P+4 = bnk_head
        ldx #3
-       lda bnk_head,x
        sta P+1,x
        dex
        bpl -
        rts

bnk_name  .ptext "POP.BNK"
bnk_head  .fill 4, 0
bnk_len   .fill 2, 0
bnk_open  .byte 0
loadedset .byte BOOTSET
.endif
; ------------------------------------------------------------------
; Code réservé aux essais. Dans le jeu d'essai (KID && !PLAY), il est chargé à part en
; TESTCODE, entre la couche matérielle et les images, pour laisser le programme principal
; dans le même état que dans le jeu jouable. Ailleurs, il reste à la suite.
test_begin
test_org = (KID && !PLAY) ? TESTCODE : test_begin
.if !PLAY
        .logical test_org
wchar:
        phy
        ldy logLen
        sty jptr
        ldy logLen+1
        sty jptr+1
        sta (jptr)
        inc logLen
        bne +
        inc logLen+1
+       ply
        rts

print:
        stx pptr
        sty pptr+1
        ldy #0
-       lda (pptr),y
        beq +
        jsr wchar
        iny
        bra -
+       rts
println:
        jsr print
cr:
        lda #13
        jmp wchar
hex8:
        pha
        lsr a
        lsr a
        lsr a
        lsr a
        jsr nib
        pla
        and #$0F
nib:
        cmp #10
        bcc +
        adc #6
+       adc #'0'
        jmp wchar
hex8sp:
        jsr hex8
        lda #' '
        jmp wchar

s_title .null "ROOMTEST 2"
s_end   .null "FIN"

; ------------------------------------------------------------------
; readback : zone de jeu -> PACKED (bit 7 = pixel de gauche, 35 octets par ligne)
.if !PLAY
readback:
        stz py
        lda #<PACKED
        sta ptr2
        lda #>PACKED
        sta ptr2+1
rb_line:
        clc
        lda py
        adc #SY0
        sta tptr
        sta addr+1            ; y*256
        stz addr
        stz addr+2
        lda tptr              ; + y*64
        sta ptr
        stz ptr+1
        ldx #6
-       asl ptr
        rol ptr+1
        dex
        bne -
        clc
        lda addr
        adc ptr
        sta addr
        lda addr+1
        adc ptr+1
        sta addr+1
        bcc +
        inc addr+2
+       clc
        lda addr
        adc #SX0
        sta addr
        bcc +
        inc addr+1
        bne +
        inc addr+2
+       clc
        lda addr+2
        adc #$80
        sta P
        lda addr
        sta P+1
        lda addr+1
        sta P+2
        stz P+3
        lda #<LINEBUF
        sta P+4
        lda #>LINEBUF
        sta P+5
        lda #<280
        sta P+6
        lda #>280
        sta P+7
        lda #2
        ldx #12
        jsr api
        lda #<LINEBUF
        sta ptr
        lda #>LINEBUF
        sta ptr+1
        ldy #0
pk_byte:
        stz acc
        ldx #8
pk_bit:
        lda (ptr)
        cmp #1
        rol acc
        inc ptr
        bne +
        inc ptr+1
+       dex
        bne pk_bit
        lda acc
        sta (ptr2),y
        iny
        cpy #35
        bne pk_byte
        clc
        lda ptr2
        adc #35
        sta ptr2
        bcc +
        inc ptr2+1
+       inc py
        lda py
        cmp #192
        beq +
        jmp rb_line
+       rts
.endif

; ------------------------------------------------------------------
; rec_open, rec_write, rec_close : essais, une ligne par trame dans un fichier de la clé
; (canal 1) plutôt qu'en mémoire.
.if KID && !PLAY && FRAMES > 1
rec_open:
        lda #<rec_name
        sta P+1
        lda #>rec_name
        sta P+2
        lda #3                ; création
        sta P+3
        lda #4                ; 3,4
        bra rec_api
rec_write:
        lda POP_CharPosn
        sta recbuf
        lda POP_CharY
        sta recbuf+1
        lda POP_CharX
        sta recbuf+2
        lda POP_VisScrn
        sta recbuf+3
        lda HAL_ERRORS
        sta recbuf+4
        lda HAL_UNSUP
        sta recbuf+5
        lda #<recbuf
        sta P+1
        lda #>recbuf
        sta P+2
        lda #6
        sta P+3
        stz P+4
        lda #9                ; 3,9
        bra rec_api
.if KIDCLOCK
clock_init:                   ; le temps écoulé au départ, en trames, chargé une seule fois
        lda clockset
        bne +
        inc clockset
        lda #<KIDCLOCK
        sta POP_FrameCount
        lda #>KIDCLOCK
        sta POP_FrameCount+1
+       rts
.endif
rec_close:
        lda #5                ; 3,5
rec_api:
        ldx #1                ; canal
        stx P
        ldx #3
        jmp api
recbuf    .fill 6, 0
rec_name  .ptext "RECORDS.BIN"
.endif

.if KID && REDRAW
redraw_all:
        lda POP_VisScrn
        sta POP_SCRNUM
        jsr POP_ZEROLSTS
        jsr POP_SURE
        jsr POP_zeropeels
        jsr POP_zerored
        jsr POP_drawall
        jsr POP_markmeters
        jsr POP_ZEROLSTS
        lda POP_VisScrn
        sta POP_SCRNUM
        jsr POP_addchars
        jsr POP_fast
        jsr POP_drawall
        rts
.endif
        .here
.endif

; ------------------------------------------------------------------
; Début de niveau, redémarrage et invite, chargés en $F990 (après le MISC réduit, sous le noyau) :
; assemblés à la suite du banc de test, puis séparés par tools/roomtest_run.py.
extra_start
        .cerror ((KID && !PLAY) ? test_begin : extra_start) > HAL_INIT, "banc de test trop grand"
        .cerror (KID && !PLAY) && TESTCODE + (extra_start - test_begin) > TESTEND, "code d'essai trop grand"
.if KID
        .logical HIGH
; ------------------------------------------------------------------
; level_start : début du niveau (premier lancement et redémarrage après la mort)
level_start:
        ; ---- prince : sous-ensemble de RESTART (TOPCTRL.S:256) sans matériel Apple
        jsr load_level
        lda curlevel
        sta POP_level
        sta POP_NextLevel
        ldx curlevel
        lda level_bgset-1,x   ; donjon ou palais
        sta POP_BGset1
        stz POP_timebomb      ; decodeim fait « ora timebomb »
        lda #$80              ; protection contre la copie passée : sinon STARTKID, au
        sta POP_yellowflag    ; niveau 7, arme « timebomb »
        lda #86               ; pas d'adversaire
        sta POP_ShadFace
        stz POP_nummob
        stz POP_createshad
        stz POP_mergetimer
        stz POP_backtolife
        stz POP_ChgKidStr
        lda #1                ; niveau 1 : sans épée (KIDSWORD = 1 : essais)
        ldx curlevel
        cpx #1
        bne +
        lda #KIDSWORD
+       sta POP_gotsword
        lda #2                ; adversaire par défaut : un garde
        sta POP_ShadID
        jsr POP_initialguards
        ; variables remises à zéro par RESTART, et commandes au repos
        stz POP_numtrans
        lda #KIDEXIT          ; sortie pas encore ouverte (1 : essais)
        sta POP_exitopen
        stz POP_lightning
        stz POP_EnemyAlert
        stz POP_stunned
        stz POP_heroic
        stz POP_OppStrength
        stz POP_msgtimer
        stz POP_message
        stz POP_vibes
        stz POP_redrawflg
        stz POP_invert        ; MASTER d'origine : écran à l'endroit au chargement
        stz POP_cutplan
        stz POP_joyon         ; clavier
        stz POP_ManCtrl
        stz POP_kbdX
        stz POP_kbdY
        stz POP_BTN0
        stz POP_BTN1
        ldx #4
-       stz POP_clrSEL,x
        dex
        bpl -
        stz POP_SongCue
        lda #1                ; MASTER d'origine : son en marche
        sta POP_soundon
        lda #$ff              ; initgame : le temps est compté par KEEPTIME (timekeep)
        sta POP_MinLeft
        sta POP_SecLeft
.if KIDCLOCK && !PLAY
        jsr clock_init        ; essais : le temps écoulé au départ
.endif
        stz POP_PreRecPtr     ; séquence enregistrée de l'ombre (niveau 5) : à rejouer
        stz POP_PlayCount
        lda #$ff
        sta POP_cutorder
        jsr POP_initCDbuf     ; tampons de collision : ceux de la salle précédente, ou
        jsr POP_startkid      ; vierges au premier lancement, repoussaient le prince
.if KIDHURT > 0
        lda POP_KidStrength   ; essais : points de vie déjà perdus
        sec
        sbc #KIDHURT
        sta POP_KidStrength
.endif
.if ENTRANCE
        jsr POP_entrance      ; la porte d'entrée du niveau se referme
.endif
        lda POP_KidScrn       ; FirstFrame : cutscrn <- KidScrn, puis PrepCut, qui allume
        sta POP_cutscrn       ; les torches, active les pics et lames de la salle
        stz POP_VisScrn       ; (PrepCut ne fait rien si VisScrn = cutscrn)
        jsr POP_PrepCut
.if KIDFOE > 0
        lda #KIDFOE           ; essais : points de vie de l'adversaire
        sta POP_OppStrength
.endif
        stz POP_cutplan       ; le décor est dessiné ci-dessous
        lda POP_VisScrn
        sta POP_SCRNUM
        ; DoSure : décor
        lda #2                ; drawbg : pas de changement de salle avant 2 trames (au
        sta POP_CUTTIMER      ; niveau 7, le prince entre en tombant, encore hors écran)
        jsr POP_ZEROLSTS
        jsr POP_SURE
        jsr POP_zeropeels
        jsr POP_zerored
        jsr POP_drawall
        jsr POP_markmeters    ; comme drawbg : les jauges de vie
        ; DoFast : personnages
        jsr POP_ZEROLSTS
        lda POP_VisScrn
        sta POP_SCRNUM
        jsr POP_addchars
        jsr POP_fast
        jsr POP_drawall
        rts

        .include "chsets.inc"         ; level_sets, level_bgset (générés)

; ------------------------------------------------------------------
; restart : remplace RESTART d'origine (ctrlplayer y saute quand le prince est mort et
; qu'un bouton est enfoncé). level_start recharge le niveau depuis la clé, comme l'original
; depuis la disquette, puis reprend la boucle.
restart:
.if PLAY || FRAMES > 1
        ldx savesp            ; on sort de ctrlplayer sans y revenir
        txs
        lda #12               ; 2,12 : efface l'écran
        ldx #2
        jsr api
        stz HAL_PEELN         ; fonds sauvegardés périmés
        jsr level_start
        jmp frame_done

; fin de niveau (MainLoop d'origine) : la séquence d'escalier incrémente NextLevel. Au-delà
; de LASTLEVEL (images non chargées), le niveau courant recommence. LoadNextLevel : la force
; maximale est gardée et le point de reprise oublié.
check_level:
        lda POP_NextLevel
        cmp POP_level
        beq cl_done
        cmp #LASTLEVEL+1
        bcs cl_load
        sta curlevel
        lda POP_MaxKidStr
        sta POP_origstrength
        stz POP_milestone
.if PLAY
        lda curlevel          ; LoadNextLevel d'origine : une scène avant certains niveaux
        jsr scene
.endif
cl_load:
        jmp restart           ; rétablit la pile
cl_done:
        rts
.if PLAY
scene:                        ; A : niveau, 15 victoire, 16 temps écoulé ; revient si aucune scène
        ldx savesp
        jmp HAL_SCENE
.endif

; éclairs de l'original (flashon, TOPCTRL.S) : blanc au ramassage de l'épée, orange après une
; potion, rouge quand le prince est blessé. L'original montre une page basse résolution unie ; ici la couleur 0
; (le noir du fond) change de teinte pendant la trame.
flash:
        ldy #0                ; rang de la teinte : 0 noir, 1 blanc, 2 rouge
        lda POP_lightning
        beq fl_hurt
        dec POP_lightning
        iny                   ; blanc
        lda POP_lightcolor
        cmp #$99              ; orange des potions
        bne fl_set
        ldy #3
        bra fl_set
fl_hurt:
        lda POP_ChgKidStr
        bpl fl_set
        ldy #2
fl_set:
        cpy flashcol
        beq fl_done
        sty flashcol
        stz P                 ; 5,32 : couleur 0
        lda fl_red,y
        sta P+1
        lda fl_green,y
        sta P+2
        lda fl_blue,y
        sta P+3
        lda #32
        ldx #5
        jsr api
fl_done:
        rts
fl_red    .byte 0, 255, 255, 255
fl_green  .byte 0, 255, 0, 160
fl_blue   .byte 0, 255, 0, 0
flashcol .byte 0

; invite de l'original, en bas de la zone de jeu (les messages en images : à faire)
death_prompt:
        lda POP_KidLife
        bmi dp_done           ; vivant
        lda POP_msgtimer
        beq dp_done
        lda POP_message
        cmp #2                ; ContMsg
        bne dp_done
        lda #<prompt
        ldx #>prompt
        ldy #PROMPT_Y
; say : texte (A-X, préfixé par sa longueur) à la ligne Y
say:
        sta textptr
        stx textptr+1
        sty texty
        lda #15               ; 5,64 couleur ; 5,65 fond opaque
        sta P
        lda #64
        ldx #5
        jsr api
        lda #1
        sta P
        lda #65
        ldx #5
        jsr api
        lda #PROMPT_X
        sta P
        stz P+1
        lda texty
        sta P+2
        stz P+3
        lda textptr
        sta P+4
        lda textptr+1
        sta P+5
        lda #6                ; 5,6 texte
        ldx #5
        jsr api
dp_done:
        rts

.if PLAY || FRAMES > 1
; « YouWin » d'origine : les scènes, dans un programme à part. Sans lui (niveau lancé seul, essais), un
; message, puis un appui (après relâchement) recommence au niveau 1.
win_room:                     ; C = 1 : le prince vient d'entrer chez la princesse
        lda POP_level
        cmp #14
        bne wr_no
        lda POP_cutscrn
        cmp #5
        bne wr_no
.if PLAY
        lda #15               ; YouWin : retrouvailles, texte final, puis le titre
        jsr scene
.endif
        lda #1
        sta won
        lda #<victory
        ldx #>victory
        ldy #PROMPT_Y
        jsr say
        lda #<prompt
        ldx #>prompt
        ldy #PROMPT_Y+12
        jsr say
        sec
        rts
wr_no:
        clc
        rts

check_win:                    ; C = 1 : partie gagnée
        lda won
        beq wr_no
        lda POP_BTN0
        bmi cw_down
        lda #2                ; bouton relâché : le prochain appui compte
        sta won
        sec
        rts
cw_down:
        lda won
        cmp #2
        bne cw_held           ; encore le bouton de l'arrivée
        stz won
        lda #1
        sta curlevel
        lda #KIDSTR           ; initgame : force et point de reprise d'une partie neuve
        sta POP_origstrength
        stz POP_milestone
        stz POP_FrameCount    ; initgame : le temps repart de zéro
        stz POP_FrameCount+1
        stz POP_NextTimeMsg
        stz POP_timerequest
        lda #$ff
        sta POP_MinLeft
        sta POP_SecLeft
        jmp restart
cw_held:
        sec
        rts
victory   .ptext "You saved the princess!"
.endif

.endif
curlevel  .byte LEVELNO             ; aussi en mode une trame (level_start)
.if PLAY || FRAMES > 1
prompt      .ptext "Press button to continue"   ; chaîne préfixée par sa longueur
.endif
        .cerror * > KERNEL, "bloc haut trop grand"
        .here
.endif
