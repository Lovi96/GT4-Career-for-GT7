# Prize cars with one of the game's own liveries. A reward row (CommonReward for the books, RaceEventRewards for the
# licences) holds a car and a paint; its last four bytes (+0x3c) are unused and 0. With a style's number there, the
# finished car (livery, tuning, body parts) takes the plain car's place just before it goes into the garage, the way
# the dealers do it (RVA 0x3aca0d2): load the style, copy its car, keep the rest of the reward as it was. If the style
# can't be loaded or is for another car, the plain car is paid.
# Lives in what is left of the old offline price list's download callback, behind used_livery_picture_173.S.
# Build: as + ld -Ttext=0x3ac02b0 --oformat binary.
.intel_syntax noprefix
.set ADD_REWARD_CAR, 0x3a90d70
.set ADD_LICENCE_CAR, 0x3d4acb0
.set STYLE_INIT, 0x252210       # (style)
.set STYLE_LOAD, 0x3c84220      # (style, id) -> loaded
.set STYLE_PART_FREE, 0x1158e0  # (style + 0x150)
.set STYLE_BASE_FREE, 0x68ee0   # (style + 0x10)
.set CAR_COPY, 0x2ab3760        # (to, from)
.set CAR_FREE, 0x2ab36b0        # (car)
.set FREE, 0x3fd49f0
.set STYLE_CAR, 0x320           # the style's car; car: +0 code (@0x208), +0x10 condition (odometer @8), +0x30 (@0x58)
.text
.globl _start
# Called from RVA 0x3a8fbdc and 0x3a8ff4b instead of ADD_REWARD_CAR: rdx = car, [r14] = CommonReward row.
_start:
  push rdi
  push rsi
  push rdx
  push rcx
  push r8
  mov rdi,rdx
  mov rax,[r14]
  mov esi,[rax+0x3c]
  call finish_car
  pop r8
  pop rcx
  pop rdx
  pop rsi
  pop rdi
  jmp ADD_REWARD_CAR
# Called from RVA 0x3ea912f instead of ADD_LICENCE_CAR: rcx = car, r14 = RaceEventRewards row (r12 in 1.71).
.globl licence
licence:
  push rdi
  push rsi
  push rdx
  push rcx
  push r8
  push r9
  push r9
  mov rdi,rcx
  mov esi,[r14+0x3c]
  nop
  call finish_car
  pop r9
  pop r9
  pop r8
  pop rcx
  pop rdx
  pop rsi
  pop rdi
  jmp ADD_LICENCE_CAR

finish_car:                     # (car, style number)
  test esi,esi
  jle 9f
  push rbp
  mov rbp,rsp
  push rbx
  push r12
  push r13
  sub rsp,0x3a8
  and rsp,-32
  mov rbx,rdi
  mov r12d,esi
  mov r13,rsp                   # the style, 0x370 bytes
  mov rdi,r13
  call STYLE_INIT
  mov esi,1
  shl rsi,60
  add rsi,r12
  mov rdi,r13
  call STYLE_LOAD
  test al,al
  je 5f
  lea rsi,[r13+STYLE_CAR]
  mov rax,[rsi]
  mov rcx,[rax]
  mov ecx,[rcx+0x208]
  mov rdx,[rbx]
  mov r8,[rdx]
  cmp ecx,[r8+0x208]
  jne 5f
  mov rax,[rax+0x10]
  mov dword ptr [rax+8],0
  mov rdx,[rdx+0x30]
  mov r12,[rdx+0x58]
  mov rdi,rbx
  call CAR_COPY
  mov rax,[rbx]
  mov rax,[rax+0x30]
  mov [rax+0x58],r12
5:
  lea rdi,[r13+STYLE_CAR]
  call CAR_FREE
  lea rdi,[r13+0x150]
  call STYLE_PART_FREE
  lea rdi,[r13+0x128]
  call free_text
  lea rdi,[r13+0x100]
  call free_text
  lea rdi,[r13+0x10]
  call STYLE_BASE_FREE
  lea rsp,[rbp-24]
  pop r13
  pop r12
  pop rbx
  pop rbp
9:
  ret

free_text:                      # (text: pointer to it +0, capacity +0x18)
  mov rax,[rdi+0x18]
  cmp rax,16
  jb 9f
  mov rdi,[rdi]
  cmp rax,0xfff                 # long ones are aligned; the block's own address is in front
  jb 1f
  mov rdi,[rdi-8]
1:
  jmp FREE
9:
  ret
