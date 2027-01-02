# Entries of endurance_resume.c, championships.c and book_jumps.c: the hooks in the game's code and the calls into it
# (GT7 1.73).
# Built into the .gt4cc section at offset 0x1f00 by build_endurance_resume.py, which fills in the game's addresses
# (g_* labels: 5 byte jumps, stored as fixups like the other calls of the section).
.intel_syntax noprefix
.section .text.entry,"ax"
.globl hook_phase, hook_entry, hook_lap, hook_finish, hook_race_start, hook_quests, hook_races, hook_list_key, bj_list_key, hook_text, hook_lock, hook_score, hook_words, hook_green, hook_clock, hook_scene, hook_weather, hook_ready, hook_laps, hook_laps_again, hook_rows
.globl hook_playing, hook_set_playing, hook_rounds, hook_prize, hook_number, hook_proceed, hook_event, hook_code, hook_ask
.globl hook_types, hook_frame, hook_by_frame

.macro GAME name
.globl \name, \name\()_rel
\name:
  .byte 0xe9
\name\()_rel:
  .long 0
.endm

hook_phase:                     # call that turns "ready" into the next phase (RVA 0x385ad26); rbx = OfflineMode
  sub rsp,8
  call g_next_phase
  mov rdi,rbx
  call rs_phase
  add rsp,8
  ret

hook_entry:                     # call that looks up a car's stored start (RVA 0x1d403b8): impl, car, int *grid
  mov rax,[rdi+0x1ad0]
  cmp dword ptr [rax+4],0x52345447  # our own mark; the Power Pack's races have none
  jne g_stored_entry
  jmp rs_entry

hook_lap:                       # entry of OfflineMode's onVehicleLapCount (RVA 0x3859f90): this, slot, laps, flag
  push rdi
  push rsi
  push rdx
  push rcx
  sub rsp,8
  call rs_lap
  add rsp,8
  pop rcx
  pop rdx
  pop rsi
  pop rdi
  push rbp                      # the six bytes the jump replaced
  mov rbp,rsp
  push r15
  jmp g_lap_rest

hook_finish:                    # entry of OfflineMode's onVehicleFinish (RVA 0x385cca0): this, slot, all finished
  push rdi
  push rsi
  push rdx
  call rs_finish
  pop rdx
  pop rsi
  pop rdi
  push rbp
  mov rbp,rsp
  push r15
  jmp g_finish_rest

hook_race_start:                # call that reports a race start (RVA 0x385cbde): a resumed race costs no second day; rbx = OfflineMode
  cmp dword ptr [rip+rs_mode],0
  je DAY_START
  mov dword ptr [rip+DAY_PAID],1
  push rdi
  push rsi
  sub rsp,8
  mov rdi,rbx
  call rs_start
  add rsp,8
  pop rsi
  pop rdi
  jmp g_send_race_start

hook_green:                     # call that starts the race clock (RVA 0x1d3148f): race manager's impl, time
  push rdi
  push rsi
  sub rsp,8
  call rs_green
  add rsp,8
  pop rsi
  pop rdi
  jmp g_start_clock

hook_quests:                    # the scripts' call of GetCafeQuests (RVA 0x216e39): map in rsi, three flags behind it
  push rsi
  push rdx
  push rcx
  push r8
  sub rsp,8
  call g_cafe_quests
  add rsp,8
  pop rcx
  pop rdx
  pop rsi
  pop rdi
  push rax
  call bj_quests
  pop rax
  ret

hook_races:                     # the scripts' call of GetUnlockedEventListInLocation (RVA 0x29bafc): list, this, location
  sub rsp,8
  call g_race_list
  mov [rsp],rax
  mov rdi,rax
  call bj_races
  pop rax
  ret

hook_list_key:                  # entry of MListBox's key handler (RVA 0x1847890): this, page, event
  jmp bj_key

bj_list_key:                    # the handler itself
  push rbp
  mov rbp,rsp
  push r15
  jmp g_list_rest

hook_text:                      # call that looks a text's words up while a page is set up (RVA 0x171cf97): this, name of the words
  push rdi
  push rsi
  sub rsp,8
  call g_set_key
  add rsp,8
  pop rsi
  pop rdi
  jmp bj_text

hook_lock:                      # start of the setter of a widget's `insensitive` (RVA 0x175e2a0): widget, on
  push rdi
  push rsi
  sub rsp,8
  call bj_lock
  add rsp,8
  pop rsi
  pop rdi
  mov rax,[rdi+0x240]
  jmp g_lock_rest

hook_score:                     # entry of what enters a passed line in the score (RVA 0x368b8e0): score, slot, event
  push rdi
  push rsi
  push rdx
  call rs_line
  pop rdx
  pop rsi
  pop rdi
  test al,al
  jnz 1f
  push rbp
  mov rbp,rsp
  push r15
  jmp g_score_rest
1:
  ret

hook_words:                     # entry of what gives a text its words (RVA 0x1722c40): text, std::string
  push rdi
  push rsi
  sub rsp,8
  call 1f
  add rsp,8
  pop rsi
  pop rdi
  jmp bj_title
1:
  push rbp
  mov rbp,rsp
  push r15
  jmp g_words_rest

hook_clock:                     # entry of what sets the sky and the weather (RVA 0x1cd3310): organizer, race clock (ms), frame time (xmm0)
  push rdi
  push rsi
  sub rsp,8
  movss [rsp],xmm0
  call rs_clock
  movss xmm0,[rsp]
  add rsp,8
  pop rsi
  pop rdi
  add rsi,rax
  push rbp
  mov rbp,rsp
  push r15
  jmp g_clock_rest

hook_scene:                     # calls that ask a scene for its clock, for the clouds and rain that are drawn (RVA 0x23645ee, 0x20d9449, 0x20d946b, 0x3668e3a): rdi = scene, rax = its functions
  push rbx
  mov rbx,rdi
  call [rax+0xa8]
  mov rdi,rbx
  mov rsi,rax
  call rs_scene_clock
  pop rbx
  ret

hook_weather:                   # call that starts the sky before the weather is made (RVA 0x1cd67c8): organizer, flag; r12 = the weather is a new one, to be tried out
  push rdi
  push rsi
  sub rsp,8
  call rs_weather
  test al,al
  je 1f
  xor r12d,r12d
1:
  add rsp,8
  pop rsi
  pop rdi
  jmp g_start_sky

hook_ready:                     # call that gets the race on the track ready, sky and weather too (RVA 0x2e319b3): organizer
  push rbx
  mov rbx,rdi
  call g_make_ready
  test al,al
  je 1f
  mov rdi,rbx
  call rs_ready
  mov eax,1
1:
  pop rbx
  ret

.set SHOWN_SLOT,-0xb0
hook_laps:                      # call in what fills the list of laps on the screen (RVA 0x3878d81): how many laps the car has done
  sub rsp,8
  call [rcx+0x18]
  movzx esi,ax
  mov edi,[rbp+SHOWN_SLOT]
  call rs_laps_done
  add rsp,8
  movzx edx,word ptr [r15+0xa]
  ret

hook_laps_again:                # the same (RVA 0x3879844), before it takes a lap without a time off the list
  sub rsp,8
  call [rax+0x18]
  movzx esi,ax
  mov edi,[rbp+SHOWN_SLOT]
  call rs_laps_done
  add rsp,8
  ret

hook_rows:                      # there: the lap under way minus the one shown last, and the size of the list (RVA 0x38790ba)
  push rdi
  push rax
  sub rsp,8
  mov edi,[rbp+SHOWN_SLOT]
  mov edx,[rsi+0x30]
  mov esi,r8d
  call rs_new_rows
  mov r8d,eax
  add rsp,8
  pop rax
  pop rdi
  mov edx,[rax+0x60]
  ret

# ------------------------------------------------------------------------------------------------ championships.c
hook_playing:                   # jump of the scripts' IsPlaying (RVA 0x3c1fd4d)
  jmp ch_playing

hook_set_playing:               # jump of the scripts' SetPlaying (RVA 0x3c1fd78)
  jmp ch_set_playing

hook_proceed:                   # jump of the scripts' UpdateAndProceedToNextRound (RVA 0x3c1ff76)
  jmp ch_proceed

hook_rounds:                    # call in GetCurrentEvents that lists a folder's events (RVA 0x3c21b34): list, folder
  push rdi
  push rsi
  sub rsp,8
  call ch_rounds
  add rsp,8
  pop rsi
  pop rdi
  test al,al
  je g_folder_events
  mov rax,rdi
  ret

hook_prize:                     # entry of GetPrize (RVA 0x3c23000): final place
  push rdi
  call ch_prize
  pop rdi
  test eax,eax
  js 1f
  ret
1:
  push rbp
  mov rbp,rsp
  push r15
  jmp g_prize_rest

hook_number:                    # entry of what tells a championship's folder from its number (RVA 0x2bf0300): number
  push rdi
  call ch_number
  pop rdi
  test eax,eax
  je 1f
  ret
1:
  push rbp
  mov rbp,rsp
  push r15
  jmp g_number_rest

hook_event:                     # entry of what looks an event up (RVA 0x2e1aa50): event (out), id
  push rdi
  push rsi
  sub rsp,8
  call 1f
  mov [rsp],rax
  mov rdi,[rsp+16]
  mov esi,[rsp+8]
  call ch_event
  pop rax
  pop rsi
  pop rdi
  ret
1:
  push rbp
  mov rbp,rsp
  push r15
  jmp g_event_rest

hook_code:                      # entry of what loads a function of the scripts (RVA 0x2993a30): function, file
  push rdi
  sub rsp,16
  call 1f
  mov [rsp],rax
  mov rdi,[rsp+16]
  call ch_code
  mov rax,[rsp]
  add rsp,24
  ret
1:
  push rbp
  mov rbp,rsp
  push r15
  jmp g_code_rest

hook_ask:                       # jump of the scripts' GetHotEvent (RVA 0x29fbbc): out, this, id
  push rdi
  push rsi
  sub rsp,8
  mov edi,edx
  call ch_ask
  mov edx,eax
  add rsp,8
  pop rsi
  pop rdi
  jmp g_hot_event

GAME g_start_sky
GAME g_make_ready
GAME g_new_clouds
GAME g_clock_rest
GAME g_next_phase
GAME g_stored_entry
GAME g_lap_rest
GAME g_finish_rest
GAME g_send_race_start
GAME g_start_clock
GAME g_params
GAME g_set_restore
GAME g_fill_entry
GAME g_open
GAME g_close
GAME g_rename
GAME g_read_all
GAME g_write_all
GAME g_list_rest
GAME g_cafe_quests
GAME g_race_list
GAME g_set_key
GAME g_set_text
GAME g_set_font
GAME g_set_image
GAME g_insert_child
GAME g_pack_alignment_y
GAME g_lock_rest
GAME g_set_sky
GAME g_score_rest
GAME g_words_rest
GAME g_car_name
GAME g_free
GAME g_user
GAME g_playing
GAME g_set_playing
GAME g_set_round
GAME g_folder
GAME g_rankings
GAME g_set_rankings
GAME g_enter
GAME g_proceed
GAME g_records
GAME g_record
GAME g_add_record
GAME g_set_record
GAME g_push
GAME g_instruction
GAME g_symbol
GAME g_symbol_index
GAME g_folder_events
GAME g_prize_rest
GAME g_number_rest
GAME g_event_rest
GAME g_code_rest
GAME g_hot_event
GAME g_mod_text
GAME g_types

# ------------------------------------------------------------------------------------------------ folders.c
.set ROW, 0x40000000            # + a race's place in EventTable: in the place of the number of its picture

hook_types:                     # call that reads the opened types of folders (RVA 0x3c31ad1): list, save
  push rdi
  call g_types
  pop rdi
  jmp fd_types

hook_frame:                     # call in GetFrameIDs that puts a race's picture on the list (RVA 0x2bda0fb): list, picture; r15 = place
  sub rsp,8
  lea eax,[r15+ROW]
  mov [rsp],eax
  mov rsi,rsp
  call g_push
  add rsp,8
  ret

hook_by_frame:                  # GetEventDataByFrameID, before its search (RVA 0x2bd9d15): rax = races, rcx = their number, r14d = picture
  lea rdx,[rax+0x98]
  lea edi,[r14-ROW]
  cmp rdi,rcx
  jae 1f
  mov esi,edi                   # the search starts at this race and ends there
  imul edi,edi,0xc0
  add rdx,rdi
  mov r14d,[rdx]
1:
  ret

hook_mod_text:                  # every text of the mod comes by (.gt4cc section 0xa8c, before text_alias_173.S): this, GT7's text
  push rdi
  push rsi
  push rdx
  push r8
  push r9
  push r10
  push r11
  sub rsp,8
  mov rdi,rsi
  call ch_text
  add rsp,8
  pop r11
  pop r10
  pop r9
  pop r8
  pop rdx
  pop rsi
  pop rdi
  jmp g_mod_text
