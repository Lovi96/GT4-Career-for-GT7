# GT7 1.73: offline trade-in price list (replaces UpdateTradeInMarketAsync at exe RVA 0x3abfd50).
# Build: as + ld -Ttext=0x3abfd50 --oformat binary; the two RIP-relative index loads are then
# re-pointed to RVA 0x6c628f8 / 0x6c62900 by hand (GAS treats [rip+const] as a raw disp).
# The bytes live in gt4gt7/patch_exe.py EXTRA_PATCHES.
# Stack: [rsp] insert result (0x20), [rsp+0x20] record (code, price, tuning_rate 0.25,
# day_before_ratio 0, empty history), [rsp+0x50] key, [rsp+0x54] callback bool.
.intel_syntax noprefix
.set SNAP, 0x3ab3f40
.set LOCK, 0x3fd4bc0
.set LOCKFAIL, 0x3fd4bd0
.set UNLOCK, 0xb1fb10
.set INSERT, 0x3acb470
.set IDX_BEGIN, 0x6c628f8
.set IDX_END, 0x6c62900
.text
.globl _start
_start:
  push rbp
  mov rbp,rsp
  push r15
  push r14
  push r13
  push r12
  push rbx
  sub rsp,0x58
  mov r15,rdi
  call SNAP
  mov rbx,rax
  lea rdi,[rbx+0x20]
  call LOCK
  test eax,eax
  jz 1f
  mov edi,eax
  call LOCKFAIL
1:
  cmp qword ptr [rbx+0x58],0
  jne 4f
  mov r12,[rip + IDX_BEGIN - 0x3abfd50 - (. - _start) - 7]
  mov r13,[rip + IDX_END - 0x3abfd50 - (. - _start) - 7]
2:
  cmp r12,r13
  jae 4f
  mov eax,[r12]
  mov [rsp+0x50],eax
  mov [rsp+0x20],eax
  mov rcx,[r12+8]
  mov eax,[rcx+0x38]
  shr eax,2
  add eax,5
  xor edx,edx
  mov ecx,10
  div ecx
  imul eax,eax,10
  test eax,eax
  jnz 3f
  mov eax,2500
3:
  mov [rsp+0x24],eax
  mov dword ptr [rsp+0x28],0x3e800000
  xor eax,eax
  mov [rsp+0x2c],eax
  mov [rsp+0x30],rax
  mov [rsp+0x38],rax
  mov [rsp+0x40],rax
  mov [rsp+0x48],rax
  mov rdi,rsp
  lea rsi,[rbx+0x48]
  lea rdx,[rsp+0x50]
  lea rcx,[rsp+0x20]
  call INSERT
  add r12,16
  jmp 2b
4:
  lea rdi,[rbx+0x20]
  call UNLOCK
  mov rdi,[r15+0x20]
  test rdi,rdi
  jz 5f
  mov byte ptr [rsp+0x54],1
  mov rax,[rdi]
  lea rsi,[rsp+0x54]
  call [rax+0x10]
5:
  add rsp,0x58
  pop rbx
  pop r12
  pop r13
  pop r14
  pop r15
  pop rbp
  ret
