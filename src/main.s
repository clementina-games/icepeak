; ===========================================================================
; ICE PEAK: climb the mountain, break the ice overhead, hammer the marmots and
; birds, and take the prize at the summit.
;
; Everything you see comes from the project's assets, made in Clementina
; Studio: the mountain map (with its collision boxes, objects and regions),
; the shapes and animations, the overlays, songs and sounds. The library
; draws it: the camera scrolls the map, the sprite stream draws actors, and
; the map routines answer what the hero stands on or bumps into.
; ===========================================================================
.setcpu "65C02"
.include "assets.inc"
.macpack longbranch

SFX         = 3                     ; the voice sound effects borrow
GRAVITY     = 56                    ; 1/256 px per frame per frame
JUMP_SPEED  = 1320                  ; 1/256 px per frame, upward
MAX_FALL    = 1280
MAX_ENEMIES = 6
GROUND_Y    = 608                   ; the ground's top, map pixels
FLOOR_H     = 48                    ; floor to floor
START_X     = 160
START_Y     = GROUND_Y
CAM_BOTTOM  = 136                   ; where the floor you stand on sits on screen: the one below shows too
SOLIDS      = HIT_SOLID | HIT_ICE   ; what stops the hero
HUD_ATTR    = 5                     ; the HUD palette bank

ST_TITLE    = 0
ST_PLAY     = 1
ST_MISS     = 2
ST_WON      = 3
ST_OVER     = 4

E_FREE      = 0
E_WALK      = 1                     ; a marmot on its floor
E_FLY       = 2                     ; a bird
E_KNOCKED   = 3                     ; falling off the screen
E_PRIZE     = 4
E_FORM      = 5                     ; an ice spike growing from a drop
E_SPIKE     = 6                     ; a grown spike, waiting for the hero to pass under
E_SHAKE     = 7                     ; about to drop
E_DROP      = 8                     ; falling

SPIKE_RANGE = 14                    ; how near the hero's middle must pass, in pixels
SHAKE_TIME  = 24                    ; frames it shakes before it drops
SPIKE_TIP   = 13                    ; its tip, below its origin (the ceiling)

.segment "ZEROPAGE"
tmp:        .res 2

.segment "BSS"
state:      .res 1
timer:      .res 2
pad:        .res 1
pressed:    .res 1
frames:     .res 1
; the hero, in map pixels: x of its middle, y of its feet
hero:       .res CL_ACTOR_SIZE
hx:         .res 2
hy:         .res 2
hy_sub:     .res 1
vy:         .res 2                  ; signed, 1/256 px per frame
on_ground:  .res 1
facing:     .res 1                  ; 0 right, 1 left
moving:     .res 1
swing:      .res 1                  ; frames left of a swing
invuln:     .res 1
safe_x:     .res 2                  ; where to come back after a miss
safe_y:     .res 2
cam_y:      .res 2
cam_goal:   .res 2
lives:      .res 1
score:      .res 2                  ; tens of points
best_floor: .res 1
hud_dirty:  .res 1
in_summit:  .res 1
; enemies and the prize: actors and their state
e_act:      .res CL_ACTOR_SIZE * MAX_ENEMIES
e_state:    .res MAX_ENEMIES
e_x:        .res MAX_ENEMIES * 2    ; low bytes, then high bytes
e_y:        .res MAX_ENEMIES * 2
e_dir:      .res MAX_ENEMIES
e_base:     .res MAX_ENEMIES        ; a bird's height or a spike's ceiling, low byte of its y
e_home:     .res MAX_ENEMIES        ; a spike's ceiling, high byte
e_vy:       .res MAX_ENEMIES
e_t:        .res MAX_ENEMIES
cur:        .res 1                  ; the enemy being updated
px:         .res 2                  ; a probe point
py:         .res 2
hits:       .res 2
late:       .res 1                  ; frames that overran a tick, for testing

.segment "CODE"

; ---------------------------------------------------------------------------
; Start up
; ---------------------------------------------------------------------------
game_start:
        ClearBss
        SetLayers #0
        Load PAL_MAIN
        Load CHR_MOUNTAIN
        Load CHR_SPRITES
        Load CHR_UI
        Load OVL_TITLE
        Load OVL_HUD
        Load SONG_THEME
        Load SONG_SUMMIT
        Load SONG_MISS
        Load SFX_JUMP
        Load SFX_BREAK
        Load SFX_BONK
        Load SFX_ITEM
        UsePalettes PAL_MAIN
        UseTileset CHR_MOUNTAIN, #2
        UseTileset CHR_SPRITES, #3
        UseTileset CHR_UI, #4
        SetChrBanks #2, #2, #4, #4, #3
        SeedRandom #$1234

; ---------------------------------------------------------------------------
; The title: the foot of the mountain, the title over it
; ---------------------------------------------------------------------------
title:
        lda #ST_TITLE
        sta state
        jsr fresh_mountain
        ShowOverlay OVL_TITLE
        SetLayers #%111
        PlaySong SONG_THEME
@wait:  jsr frame
        lda frames                  ; PRESS START blinks
        and #31
        bne @input
        TextBase #128               ; the letters on a solid panel
        TextAttr #0
        TextAt #OVL_TITLE_PRESS_COL, #OVL_TITLE_PRESS_ROW
        lda frames
        and #32
        bne :+
        PrintStr str_press
        bra @input
:       PrintStr str_gap
@input: lda pressed
        and #(CL_PAD_START | CL_PAD_A)
        beq @wait
        jmp new_game

; The mountain as built: its cells, grid and objects, the camera at its foot.
fresh_mountain:
        Load BG_MOUNTAIN
        MapReset BG_MOUNTAIN
        lda #<(GROUND_Y + 32 - 200)
        sta cam_y
        sta cam_goal
        lda #>(GROUND_Y + 32 - 200)
        sta cam_y+1
        sta cam_goal+1
        CameraInit BG_MOUNTAIN, #0, cam_y
        CameraRegion #MAP_MOUNTAIN_MOUNTAIN
        ldx #MAX_ENEMIES-1
:       stz e_state,x
        dex
        bpl :-
        rts

; ---------------------------------------------------------------------------
; A game
; ---------------------------------------------------------------------------
new_game:
        jsr fresh_mountain
        ShowOverlay OVL_HUD
        TextBase #0
        lda #3
        sta lives
        stz score
        stz score+1
        stz best_floor
        stz in_summit
        lda #<START_X
        sta safe_x
        lda #>START_X
        sta safe_x+1
        lda #<START_Y
        sta safe_y
        lda #>START_Y
        sta safe_y+1
        jsr respawn
        lda #1
        sta hud_dirty
        PlaySong SONG_THEME

play_loop:
        jsr frame
        lda state
        cmp #ST_PLAY
        bne @not_play
        jsr update_hero
        jsr update_camera
        jsr spawn
        jsr update_enemies
        jsr check_summit
        bra play_loop
@not_play:
        cmp #ST_MISS
        bne @ended
        TickAnim hero
        jsr update_enemies
        jsr count_down
        bne play_loop
        dec lives
        lda #1
        sta hud_dirty
        lda lives
        beq @over
        jsr respawn
        PlaySong SONG_THEME
        bra play_loop
@over:  lda #ST_OVER
        sta state
        lda #180
        sta timer
        stz timer+1
        TextAttr #HUD_ATTR
        TextAt #OVL_HUD_MESSAGE_COL, #OVL_HUD_MESSAGE_ROW
        PrintStr str_over
        bra play_loop
@ended: TickAnim hero               ; won or over: wait, then the title
        jsr count_down
        jne play_loop
        StopSong SONG_SUMMIT
        StopSong SONG_MISS
        jmp title

; Z set once the timer has run out.
count_down:
        lda timer
        bne :+
        lda timer+1
        beq @done
        dec timer+1
:       dec timer
        lda timer
        ora timer+1
@done:  rts

; The hero back at the last safe spot.
respawn:
        lda #ST_PLAY
        sta state
        lda safe_x
        sta hx
        lda safe_x+1
        sta hx+1
        lda safe_y
        sta hy
        lda safe_y+1
        sta hy+1
        stz hy_sub
        stz vy
        stz vy+1
        lda #1
        sta on_ground
        stz swing
        lda #120
        sta invuln
        StartAnim hero, ANIM_HERO_IDLE
        jsr camera_goal
        TextAttr #0
        TextAt #OVL_HUD_MESSAGE_COL, #OVL_HUD_MESSAGE_ROW
        PrintStr str_blank
        rts

; ---------------------------------------------------------------------------
; Every frame: wait for the tick, read the pad, draw the sprites and HUD
; ---------------------------------------------------------------------------
frame:
frame_top:                          ; for profiling: a frame's work ends here
        WaitTick
frame_work:                         ; and starts here
        cmp #2                      ; a tick missed: this frame took too long
        bcc :+
        inc late
        bne :+
        dec late
:       TickSound #SFX
        inc frames
        ReadPadPressed #0
        sta pad
        lda cl_pad_pressed
        sta pressed
        jsr draw_sprites
        lda hud_dirty
        beq :+
        jsr draw_hud
:       rts

draw_hud:
        stz hud_dirty
        TextAttr #0
        TextAt #OVL_HUD_SCORE_COL, #OVL_HUD_SCORE_ROW
        PrintDec score, #5
        PrintChar #'0'
        TextAt #OVL_HUD_FLOOR_COL, #OVL_HUD_FLOOR_ROW
        lda best_floor
        ora #'0'
        jsr cl_print_char
        TextAt #OVL_HUD_LIVES_COL, #OVL_HUD_LIVES_ROW
        lda lives
        ora #'0'
        jsr cl_print_char
        rts

draw_sprites:
        SpritesBegin
        lda state
        cmp #ST_TITLE
        beq @enemies
        lda invuln                  ; blink while safe
        and #4
        bne @enemies
        jsr place_hero
        PutAnim hero
@enemies:
        ldx #0
@each:  stx cur
        lda e_state,x
        beq @next
        jsr place_enemy
        jsr cl_put_anim
@next:  ldx cur
        inx
        cpx #MAX_ENEMIES
        bne @each
        SpritesEnd
        rts

; The hero's actor on screen: map x, y less the camera.
place_hero:
        lda hx
        sta hero+CL_ACT_X
        lda hx+1
        sta hero+CL_ACT_X+1
        sec
        lda hy
        sbc cl_camera_y
        sta hero+CL_ACT_Y
        lda hy+1
        sbc cl_camera_y+1
        sta hero+CL_ACT_Y+1
        lda facing
        sta hero+CL_ACT_FLAGS
        rts

; cl_a0/cl_a1 = enemy cur's actor.
enemy_actor:
        lda cur
        asl a                       ; * 10
        sta tmp
        asl a
        asl a
        clc
        adc tmp
        clc
        adc #<e_act
        sta cl_a0
        lda #>e_act
        adc #0
        sta cl_a1
        rts

; Enemy cur's actor on screen, from its map position. Leaves cl_a0/cl_a1.
place_enemy:
        jsr enemy_actor
        ldx cur
        ldy #CL_ACT_X
        lda e_x,x
        sta (cl_a0),y
        iny
        lda e_x+MAX_ENEMIES,x
        sta (cl_a0),y
        iny
        sec
        lda e_y,x
        sbc cl_camera_y
        sta (cl_a0),y
        iny
        lda e_y+MAX_ENEMIES,x
        sbc cl_camera_y+1
        sta (cl_a0),y
        ldy #CL_ACT_FLAGS
        lda e_state,x
        cmp #E_FLY
        beq @bird
        lda e_dir,x                 ; marmots face left as drawn
        cmp #1
        lda #0
        rol a
        and #1
        eor #0
        sta (cl_a0),y
        rts
@bird:  lda e_dir,x                 ; birds face right as drawn
        cmp #$FF
        lda #0
        rol a
        sta (cl_a0),y
        rts

; ---------------------------------------------------------------------------
; The hero
; ---------------------------------------------------------------------------
update_hero:
        lda invuln
        beq :+
        dec invuln
:       stz moving
        lda swing
        beq @walk
        dec swing
        jmp @gravity
@walk:  lda pad
        and #CL_PAD_LEFT
        beq @right
        lda #1
        sta facing
        sta moving
        lda #<-7                    ; a wall to the left?
        jsr side_blocked
        bne @right
        lda hx
        bne :+
        dec hx+1
:       dec hx
@right: lda pad
        and #CL_PAD_RIGHT
        beq @jump
        stz facing
        lda #1
        sta moving
        lda #6
        jsr side_blocked
        bne @jump
        inc hx
        bne @jump
        inc hx+1
@jump:  lda on_ground
        beq @swing
        lda pressed
        and #CL_PAD_A
        beq @swing
        lda #<(-JUMP_SPEED)
        sta vy
        lda #>(-JUMP_SPEED)
        sta vy+1
        stz on_ground
        PlaySound SFX_JUMP, #SFX
@swing: lda on_ground
        beq @gravity
        lda pressed
        and #CL_PAD_B
        beq @gravity
        lda #18
        sta swing
        StartAnim hero, ANIM_HERO_SWING
@gravity:
        lda on_ground
        bne @support
        clc                         ; vy += gravity, at most MAX_FALL
        lda vy
        adc #GRAVITY
        sta vy
        lda vy+1
        adc #0
        sta vy+1
        bmi :+
        lda vy
        cmp #<MAX_FALL
        lda vy+1
        sbc #>MAX_FALL
        bcc :+
        lda #<MAX_FALL
        sta vy
        lda #>MAX_FALL
        sta vy+1
:       clc                         ; y += vy, a signed 8.8 step
        lda hy_sub
        adc vy
        sta hy_sub
        lda hy
        adc vy+1
        sta hy
        lda vy+1
        bmi :+
        lda hy+1
        adc #0
        sta hy+1
        bra @moved
:       lda hy+1
        adc #$FF
        sta hy+1
@moved: lda vy+1
        bmi @rising
        jsr feet_check
        bra @anim
@rising:
        jsr head_check
        bra @anim
@support:
        jsr feet_check              ; walked off an edge?
@anim:  jsr hero_anim
        TickAnim hero
        jsr place_hero
        jmp hero_hits

; Z clear if a SOLIDS cell is beside the hero, A = x offset from its middle.
side_blocked:
        jsr offset_x
        sec
        lda hy
        sbc #3
        sta py
        lda hy+1
        sbc #0
        sta py+1
        MapProbe BG_MOUNTAIN, px, py
        and #SOLIDS
        bne @rts
        sec
        lda py
        sbc #9
        sta py
        lda py+1
        sbc #0
        sta py+1
        MapProbe BG_MOUNTAIN, px, py
        and #SOLIDS
@rts:   rts

hero_anim:
        lda swing
        bne @done
        lda on_ground
        bne :+
        PlayAnim hero, ANIM_HERO_JUMP
        rts
:       lda moving
        beq :+
        PlayAnim hero, ANIM_HERO_WALK
        rts
:       PlayAnim hero, ANIM_HERO_IDLE
@done:  rts

; Falling or standing: land on what is under either foot.
feet_check:
        lda #<-4
        jsr under_foot
        bne @land
        lda #3
        jsr under_foot
        bne @land
        stz on_ground               ; nothing under: fall
        rts
@land:  lda on_ground
        bne @stand
        lda vy+1                    ; only when coming down
        bmi @stand
        lda hy                      ; feet on the cell's top
        and #$F8
        sta hy
        stz hy_sub
        stz vy
        stz vy+1
        lda #1
        sta on_ground
        sec                         ; a safe place to come back to, if on screen
        lda hy
        sbc cl_camera_y
        tax
        lda hy+1
        sbc cl_camera_y+1
        bne @screen
        cpx #200
        bcs @screen
        lda hx
        sta safe_x
        lda hx+1
        sta safe_x+1
        lda hy
        sta safe_y
        lda hy+1
        sta safe_y+1
@screen:
        jsr camera_goal
        jsr count_floor
@stand: rts

; Z clear if a SOLIDS cell is under the foot at x offset A.
under_foot:
        jsr offset_x
        lda hy
        sta py
        lda hy+1
        sta py+1
        MapProbe BG_MOUNTAIN, px, py
        and #SOLIDS
        rts

; px = hx + signed A.
offset_x:
        ldx #0
        cmp #$80
        bcc :+
        dex
:       clc
        adc hx
        sta px
        txa
        adc hx+1
        sta px+1
        rts

; Rising: the head breaks ice and stops at anything solid.
head_check:
        sec                         ; the head: 15 pixels above the feet
        lda hy
        sbc #15
        sta py
        lda hy+1
        sbc #0
        sta py+1
        stz hits                    ; what the head met
        lda #<-4
        jsr head_at
        lda #3
        jsr head_at
        lda hits
        beq @done
        stz vy                      ; bonk: fall from here
        stz vy+1
@done:  rts

head_at:
        jsr offset_x
        MapProbe BG_MOUNTAIN, px, py
        and #SOLIDS
        beq @rts
        tax
        ora hits
        sta hits
        txa
        and #HIT_ICE
        beq @rts
        lsr px+1                    ; break it: the cell under (px, py)
        ror px
        lsr px+1
        ror px
        lsr px+1
        ror px
        lda py
        sta hits+1
        lda py+1
        lsr a
        ror hits+1
        lsr a
        ror hits+1
        lsr a
        ror hits+1
        sta tmp+1
        lda hits+1
        sta tmp
        MapStamp BG_MOUNTAIN, px, tmp, STAMP_HOLE
        lda #1
        jsr add_score
        PlaySound SFX_BREAK, #SFX
@rts:   rts

; A tens of points to the score.
add_score:
        clc
        adc score
        sta score
        bcc :+
        inc score+1
:       lda #1
        sta hud_dirty
        rts

; best_floor = the highest floor stood on: (GROUND_Y - y) / FLOOR_H.
count_floor:
        sec
        lda #<GROUND_Y
        sbc hy
        sta tmp
        lda #>GROUND_Y
        sbc hy+1
        sta tmp+1
        ldx #0
@div:   lda tmp
        cmp #FLOOR_H
        lda tmp+1
        sbc #0
        bcc @got
        sec
        lda tmp
        sbc #FLOOR_H
        sta tmp
        lda tmp+1
        sbc #0
        sta tmp+1
        inx
        bra @div
@got:   cpx best_floor
        bcc @rts
        beq @rts
        stx best_floor
        lda #5                      ; 50 points a new floor
        jsr add_score
@rts:   rts

; Touching enemies and the prize; falling off the bottom.
hero_hits:
        sec                         ; below the screen: a miss
        lda hy
        sbc cl_camera_y
        tax
        lda hy+1
        sbc cl_camera_y+1
        bne @off
        cpx #216                    ; the whole sprite below the screen
        bcc @enemies
@off:   jmp miss
@enemies:
        ldx #0
@each:  stx cur
        lda e_state,x
        beq @next
        cmp #E_KNOCKED
        beq @next
        sec                         ; far away: no need to test the boxes
        lda e_x,x
        sbc hx
        tay
        lda e_x+MAX_ENEMIES,x
        sbc hx+1
        jsr near
        bcs @next
        sec
        lda e_y,x
        sbc hy
        tay
        lda e_y+MAX_ENEMIES,x
        sbc hy+1
        jsr near
        bcs @next
        jsr place_enemy             ; ActorHits hero, the enemy
        lda cl_a0
        sta cl_a2
        lda cl_a1
        sta cl_a3
        lda #<hero
        sta cl_a0
        lda #>hero
        sta cl_a1
        jsr cl_actor_hits
        sta hits                    ; the hero's boxes that touched
        stx hits+1                  ; the enemy's
        ldx cur
        lda hits+1
        and #HIT_GOAL
        beq :+
        lda hits
        and #HIT_BODY
        beq @next
        jmp won
:       lda hits+1
        and #HIT_ENEMY
        beq @next
        lda hits
        and #HIT_HAMMER
        beq @body
        jsr knock                   ; the hammer wins
        bra @next
@body:  lda hits
        and #HIT_BODY
        beq @next
        lda invuln
        bne @next
        jmp miss
@next:  ldx cur
        inx
        cpx #MAX_ENEMIES
        jne @each
        rts

; Carry clear if the signed word A (high) / Y (low) is within 32 of 0.
near:   cmp #0
        beq @pos
        cmp #$FF
        bne @far
        cpy #$E0                    ; -32 or more
        bcs @yes
@far:   sec
        rts
@pos:   cpy #32                     ; below 32: carry clear
        rts
@yes:   clc
        rts

miss:   lda #ST_MISS
        sta state
        lda #120
        sta timer
        stz timer+1
        StartAnim hero, ANIM_HERO_DEAD
        StopSound #SFX
        StopSong SONG_THEME
        PlaySong SONG_MISS
        rts

won:    lda #ST_WON
        sta state
        lda #<300
        sta timer
        lda #>300
        sta timer+1
        ldx cur
        stz e_state,x
        lda #100                    ; 1000 points
        jsr add_score
        PlaySound SFX_ITEM, #SFX
        StopSong SONG_THEME
        PlaySong SONG_SUMMIT
        TextAttr #HUD_ATTR
        TextAt #OVL_HUD_MESSAGE_COL, #OVL_HUD_MESSAGE_ROW
        PrintStr str_won
        rts

; In the summit region for the first time: say so.
check_summit:
        lda in_summit
        bne @rts
        RegionAt BG_MOUNTAIN, hx, hy
        bcs @rts
        cmp #MAP_MOUNTAIN_SUMMIT
        bne @rts
        lda #1
        sta in_summit
        TextAttr #HUD_ATTR
        TextAt #OVL_HUD_MESSAGE_COL, #OVL_HUD_MESSAGE_ROW
        PrintStr str_summit
@rts:   rts

; ---------------------------------------------------------------------------
; The camera: up, to show the floor the hero stands on near the bottom
; ---------------------------------------------------------------------------
camera_goal:
        sec
        lda hy
        sbc #CAM_BOTTOM
        tax
        lda hy+1
        sbc #0
        bmi @top                    ; above the map's top: the top
        cmp cam_goal+1              ; only ever up
        bcc @set
        bne @rts
        cpx cam_goal
        bcs @rts
@set:   stx cam_goal
        sta cam_goal+1
@rts:   rts
@top:   stz cam_goal
        stz cam_goal+1
        rts

update_camera:
        lda cam_goal                ; two pixels a frame toward the goal
        cmp cam_y
        lda cam_goal+1
        sbc cam_y+1
        bcs @set
        sec
        lda cam_y
        sbc #2
        sta cam_y
        bcs :+
        dec cam_y+1
:       lda cam_y                   ; not past the goal
        cmp cam_goal
        lda cam_y+1
        sbc cam_goal+1
        bcs @set
        lda cam_goal
        sta cam_y
        lda cam_goal+1
        sta cam_y+1
@set:   CameraSet #0, cam_y
        lda cl_camera_y             ; where it really is, after the bounds
        sta cam_y
        lda cl_camera_y+1
        sta cam_y+1
        rts

; ---------------------------------------------------------------------------
; Enemies
; ---------------------------------------------------------------------------

; Objects coming into view become enemies, while there is room for them.
spawn:
        sec                         ; the screen and 16 pixels around it
        lda cl_camera_y
        sbc #16
        sta py
        lda cl_camera_y+1
        sbc #0
        sta py+1
        clc
        lda cl_camera_y
        adc #<216
        sta hits
        lda cl_camera_y+1
        adc #>216
        sta hits+1
@next:  NextSpawn BG_MOUNTAIN, #0, py, #320, hits
        bcc :+
        rts
:       ldx #0                      ; a free slot
:       lda e_state,x
        beq @slot
        inx
        cpx #MAX_ENEMIES
        bne :-
        jmp @next                   ; no room: it is lost
@slot:  stx cur
        lda cl_a0
        sta e_x,x
        lda cl_a1
        sta e_x+MAX_ENEMIES,x
        lda cl_a2
        sta e_y,x
        sta e_base,x
        lda cl_a3
        sta e_y+MAX_ENEMIES,x
        lda cl_a5                   ; value 1: start going right
        beq :+
        lda #1
        bra :++
:       lda #$FF
:       sta e_dir,x
        stz e_t,x
        lda cl_a4
        cmp #OBJ_MARMOT
        bne :+
        lda #E_WALK
        sta e_state,x
        jsr enemy_actor
        cl__table cl_a2, ANIM_MARMOT_WALK
        jsr cl_start_anim
        jmp @next
:       cmp #OBJ_BIRD
        bne :+
        lda #E_FLY
        sta e_state,x
        jsr enemy_actor
        cl__table cl_a2, ANIM_BIRD_FLY
        jsr cl_start_anim
        jmp @next
:       cmp #OBJ_ICICLE
        bne :+
        lda cl_a3                   ; where it hangs from, to form again there
        sta e_home,x
        jsr spike_form
        jmp @next
:       lda #E_PRIZE
        sta e_state,x
        jsr enemy_actor
        cl__table cl_a2, ANIM_ITEM_GLOW
        jsr cl_start_anim
        jmp @next

update_enemies:
        ldx #0
@each:  stx cur
        lda e_state,x
        beq @next
        jsr enemy_actor
        jsr cl_tick_anim
        ldx cur
        lda e_state,x
        cmp #E_WALK
        bne :+
        jsr walk
        bra @gone
:       cmp #E_FLY
        bne :+
        jsr fly
        bra @gone
:       cmp #E_KNOCKED
        bne :+
        jsr fall
        bra @gone
:       cmp #E_FORM
        jcc @gone
        jsr spike                   ; E_FORM and after: an ice spike
@gone:  ldx cur                     ; far below the screen: free the slot
        sec
        lda e_y,x
        sbc cl_camera_y
        tay
        lda e_y+MAX_ENEMIES,x
        sbc cl_camera_y+1
        bmi @next                   ; above the screen: keep it
        bne @free
        cpy #240
        bcc @next
@free:  stz e_state,x
@next:  ldx cur
        inx
        cpx #MAX_ENEMIES
        bne @each
        rts

; A marmot walks its floor at half a pixel a frame and turns at walls and gaps.
walk:   lda frames
        lsr a
        jcc @rts
        lda e_dir,x                 ; the point ahead: 7 pixels in front
        bmi :+
        lda #7
        bra :++
:       lda #<-7
:       jsr enemy_ahead
        lda e_y,x                   ; at foot level: is there ground?
        sta py
        lda e_y+MAX_ENEMIES,x
        sta py+1
        MapProbe BG_MOUNTAIN, px, py
        and #SOLIDS
        beq @turn
        sec                         ; a body's height up: a wall?
        lda py
        sbc #6
        sta py
        lda py+1
        sbc #0
        sta py+1
        MapProbe BG_MOUNTAIN, px, py
        and #SOLIDS
        bne @turn
        ldx cur
        clc
        lda e_x,x
        adc e_dir,x
        sta e_x,x
        lda e_dir,x                 ; sign-extend the step
        and #$80
        beq :+
        lda #$FF
:       adc e_x+MAX_ENEMIES,x
        sta e_x+MAX_ENEMIES,x
@rts:   rts
@turn:  ldx cur
        lda e_dir,x
        eor #$FE                    ; 1 <-> $FF
        sta e_dir,x
        rts

; px = enemy cur's x + signed A.
enemy_ahead:
        ldx cur
        ldy #0
        cmp #$80
        bcc :+
        dey
:       clc
        adc e_x,x
        sta px
        tya
        adc e_x+MAX_ENEMIES,x
        sta px+1
        rts

; A bird flies across and back, bobbing.
fly:    clc
        lda e_x,x
        adc e_dir,x
        sta e_x,x
        lda e_dir,x
        and #$80
        beq :+
        lda #$FF
:       adc e_x+MAX_ENEMIES,x
        sta e_x+MAX_ENEMIES,x
        lda e_x+MAX_ENEMIES,x       ; turn at the walls: 24 and 296
        bne @far
        lda e_x,x
        cmp #24
        bcs @bob
        lda #1
        sta e_dir,x
        bra @bob
@far:   lda e_x,x
        cmp #<296
        bcc @bob
        lda #$FF
        sta e_dir,x
@bob:   inc e_t,x                   ; y = base + a triangle wave of 8
        lda e_t,x
        lsr a
        lsr a
        and #15
        cmp #8
        bcc :+
        eor #15
:       clc
        adc e_base,x
        sta e_y,x
        rts

; Knocked: falls away, faster and faster.
fall:   lda e_vy,x
        cmp #6
        bcs :+
        inc e_t,x
        lda e_t,x
        and #3
        bne :+
        inc e_vy,x
:       clc
        lda e_y,x
        adc e_vy,x
        sta e_y,x
        bcc :+
        inc e_y+MAX_ENEMIES,x
:       rts

; Enemy X is hit by the hammer.
knock:  lda e_state,x
        cmp #E_FORM                 ; a spike shatters and grows again
        bcc :+
        jsr spike_form
        lda #20                     ; 200 points
        jsr add_score
        PlaySound SFX_BREAK, #SFX
        rts
:       lda e_state,x
        cmp #E_FLY
        php
        lda #E_KNOCKED
        sta e_state,x
        stz e_vy,x
        stz e_t,x
        jsr enemy_actor
        cl__table cl_a2, ANIM_MARMOT_KNOCKED
        plp
        bne :+
        cl__table cl_a2, ANIM_BIRD_FLY
:       jsr cl_start_anim
        lda #40                     ; 400 points
        jsr add_score
        PlaySound SFX_BONK, #SFX
        rts

; ---------------------------------------------------------------------------
; Ice spikes: a drop forms under the ice (the icicle_form animation, made in
; Studio from the icicle drawing), grows into a spike and waits. When the
; hero passes underneath it shakes, then falls; it kills the hero it touches
; (its spike frames carry an "enemy" box) and shatters on the floor below,
; then forms again where it hung. The hammer shatters it too.
; ---------------------------------------------------------------------------

; Enemy x (cur) forms again, from a drop, at its ceiling.
spike_form:
        lda #E_FORM
        sta e_state,x
        lda e_base,x
        sta e_y,x
        lda e_home,x
        sta e_y+MAX_ENEMIES,x
        stz e_dir,x                 ; drawn as it hangs: never mirrored
        stz e_vy,x
        stz e_t,x
        jsr enemy_actor
        cl__table cl_a2, ANIM_ICICLE_FORM
        jmp cl_start_anim

spike:  lda e_state,x
        cmp #E_FORM
        jne @spike
        jsr enemy_actor             ; grown: its last frame shows
        ldy #CL_ACT_FRAME
        lda (cl_a0),y
        cmp #3
        jne @rts
        ldx cur
        lda #E_SPIKE
        sta e_state,x
        cl__table cl_a2, ANIM_ICICLE_HANG
        jmp cl_start_anim
@spike: cmp #E_SPIKE
        jne @shake
        sec                         ; the hero on the floor just below it?
        lda hy
        sbc e_y,x
        tay
        lda hy+1
        sbc e_y+MAX_ENEMIES,x
        jne @rts                    ; above it, or floors below
        cpy #FLOOR_H
        jcs @rts
        sec                         ; and passing under it
        lda e_x,x
        sbc hx
        tay
        lda e_x+MAX_ENEMIES,x
        sbc hx+1
        jsr under
        jcs @rts
        ldx cur
        lda #E_SHAKE
        sta e_state,x
        lda #SHAKE_TIME
        sta e_t,x
        jsr enemy_actor
        cl__table cl_a2, ANIM_ICICLE_JOLT
        jmp cl_start_anim
@shake: cmp #E_SHAKE
        jne @drop
        dec e_t,x
        jne @rts
        lda #E_DROP
        sta e_state,x
        lda #1
        sta e_vy,x
        jsr enemy_actor
        cl__table cl_a2, ANIM_ICICLE_HANG
        jmp cl_start_anim
@drop:  inc e_t,x                   ; faster every 4 frames, up to 6 a frame
        lda e_t,x
        and #3
        bne :+
        lda e_vy,x
        cmp #6
        bcs :+
        inc e_vy,x
:       clc
        lda e_y,x
        adc e_vy,x
        sta e_y,x
        bcc :+
        inc e_y+MAX_ENEMIES,x
:       lda e_x,x                   ; the tip on ice or rock: it shatters
        sta px
        lda e_x+MAX_ENEMIES,x
        sta px+1
        clc
        lda e_y,x
        adc #SPIKE_TIP
        sta py
        lda e_y+MAX_ENEMIES,x
        adc #0
        sta py+1
        MapProbe BG_MOUNTAIN, px, py
        and #SOLIDS
        jeq @rts
        ldx cur
        PlaySound SFX_BREAK, #SFX
        ldx cur
        jmp spike_form
@rts:   rts

; Carry clear if the signed word A (high) / Y (low) is within SPIKE_RANGE of 0.
under:  cmp #0
        beq @pos
        cmp #$FF
        bne @far
        cpy #<-SPIKE_RANGE
        bcs @yes
@far:   sec
        rts
@pos:   cpy #SPIKE_RANGE
        rts
@yes:   clc
        rts

; ---------------------------------------------------------------------------
; Text
; ---------------------------------------------------------------------------
.segment "RODATA"
str_press:  .asciiz "PRESS  START"
str_gap:    .asciiz "            "
str_blank:  .asciiz "                    "
str_over:   .asciiz "     GAME  OVER     "
str_won:    .asciiz " YOU TOOK THE PEAK! "
str_summit: .asciiz " TAKE THE EDELWEISS!"
