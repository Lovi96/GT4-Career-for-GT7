# Calls of gt4_music.c into the game (GT7 1.73 and 1.71). Built into the .gt4mu section by build_gt4_music.py, which fills in
# the game's addresses (g_* labels: 5 byte jumps, stored as fixups like the other calls of the section).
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

.macro HOOKED name              # the six bytes the jump replaced, and on behind them
.globl \name
.hidden \name
\name:
  push rbp
  mov rbp,rsp
  push r15
  jmp \name\()_rest
.endm

HOOKED g_read_sound
HOOKED g_load_sound
HOOKED g_read_record
HOOKED g_load_library
HOOKED g_list_songs

GAME g_read_sound_rest
GAME g_load_sound_rest
GAME g_read_record_rest
GAME g_load_library_rest
GAME g_list_songs_rest
GAME g_set_text
GAME g_open
GAME g_close
GAME g_pread
GAME g_usleep
