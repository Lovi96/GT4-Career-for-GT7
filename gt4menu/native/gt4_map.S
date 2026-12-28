# Calls of gt4_map.c and gt4_cursor.c into the game (GT7 1.73 and 1.71). Built into the .gt4mn section by build_gt4_map.py, which fills in the
# game's addresses (g_* labels: 5 byte jumps, stored as fixups).
.intel_syntax noprefix
.section .text.entry,"ax"

.macro GAME name
.globl \name, \name\()_rel
.hidden \name
\name:
  .byte 0xe9
\name\()_rel:
  .long 0
.endm

.globl g_draw_scene, g_search
.hidden g_draw_scene, g_search
g_draw_scene:                   # the hooked functions: the six bytes the jump replaced, and on behind them
  push rbp
  mov rbp,rsp
  push r15
  jmp g_draw_scene_rest
g_search:
  push rbp
  mov rbp,rsp
  push r15
  jmp g_search_rest

GAME g_draw_scene_rest
GAME g_search_rest
GAME g_draw_picture
GAME g_set_picture
GAME g_own_picture
GAME g_set_place
GAME g_read_rect
GAME g_time
GAME g_draw_widget
GAME g_open
GAME g_close
