# The calendar day of a race passes when the race starts, as in GT4: a race that is started and
# then left costs its day too. (A race left before the start costs none.)
# Sits at exe RVA 0x3ac04d8, behind trade_in_list_173.S. The two entries are called by the 5 byte
# trampolines at the end of sync_days in gt4_book_progress_173.S; the return address they push
# gives the address of the .gt4cc section, which differs per install.
#
#  - race_start: hook on the call that reports a race start (RVA 0x385cbde, OfflineMode). When the
#    event is one of ours (EventPP table), the day is added, saved and shown at once.
#  - race_result: the entry of gt4_process_race_result. A race whose day was added at the start
#    counts as 0x10000 in race_days, any other result as 1; sync_days adds only the low half, but
#    a value of either kind keeps it from taking the new result for a licence test's.
#
#   as --64 -o r.o race_day_173.S && ld -Ttext=0x3ac04d8 --oformat binary -o r.bin r.o
.intel_syntax noprefix
.set SEND_RACE_START, 0x3848d20
.set RET_RESULT, 0x790          # section offsets
.set RET_START, 0x795
.set REBUILD_HUD, 0x398
.set SAVE_CAL_DISK, 0x628
.set LOOKUP_EVENT_PP, 0xc1a
.set RACE_REST, 0xe33
.set DISK, 0x1120               # g_state.disk
.set GAME_DAY, 0x1128
.set RACE_DAYS, 6448
.set DAY_PAID, 6452
.globl _start
_start:
race_start:                     # rdi = shared_ptr of the running race
  pop rax
  push rbx
  push rdi
  push rsi
  lea rbx,[rax-RET_START]
  mov rax,[rdi]
  xor edi,edi
  mov rax,[rax+0x30]            # the event, as in gt4_process_race_result
  test rax,rax
  jz 3f
  mov rax,[rax+0x18]
  test rax,rax
  jz 3f
  mov rcx,[rax+0x20]            # event code: length
  lea rsi,[rax+0x10]
  cmp qword ptr [rax+0x28],0x10
  jb 1f
  mov rsi,[rsi]
1:
  mov edi,0x811c9dc5            # FNV-1a
2:
  sub rcx,1
  jb 3f
  movzx eax,byte ptr [rsi]
  inc rsi
  xor edi,eax
  imul edi,edi,0x1000193
  jmp 2b
3:
  lea rax,[rbx+LOOKUP_EVENT_PP]
  call rax
  neg eax
  sbb eax,eax
  neg eax
  mov [rbx+DAY_PAID],eax
  jz 4f
  inc dword ptr [rbx+GAME_DAY]
  lea rdi,[rbx+DISK]
  lea rax,[rbx+SAVE_CAL_DISK]
  call rax
  lea rax,[rbx+REBUILD_HUD]
  call rax
4:
  pop rsi
  pop rdi
  pop rbx
  jmp SEND_RACE_START

race_result:                    # keeps rdi, rsi, rdx
  pop rax
  xor ecx,ecx
  xchg ecx,[rax-RET_RESULT+DAY_PAID]
  imul ecx,ecx,0xffff
  inc ecx
  add [rax-RET_RESULT+RACE_DAYS],ecx
  lea rcx,[rax-RET_RESULT+RACE_REST]
  lea eax,[rsi-0x1f4]           # the instruction the jump to stub_race replaced
  jmp rcx
