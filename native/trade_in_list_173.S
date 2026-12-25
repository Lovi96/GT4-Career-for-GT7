# The car valuation's first page (a list of the owned models) showed the price list entry, 25% of the price when new.
# Selling pays less with the mileage (trade_in_mileage_173.S), so the list now shows that amount too. A model owned
# more than once shows its best one.
# Lives in what is left of the old offline price list's download callback, behind livery_prize_173.S.
# Build: as + ld -Ttext=0x3ac03f0 --oformat binary.
# The page's function is at RVA 0x3ac0620: r13 = owned car (+8 u16 garage id, +0xc car code), [rbp-0xb8] = the list
# (+8 first entry; 12 bytes each: code, price, change), r12 = shop (rbx in 1.71; +0x50 price list).
.intel_syntax noprefix
.set CAR_INIT, 0x2ab2180        # (car)
.set CAR_FREE, 0x2ab36b0        # (car)
.set GET_CAR, 0x3a48ed0         # (garage id, car to fill) -> found
.set FIND_PRICE, 0x3ac1220      # (price list, car code) -> entry, +4 price
.set FACTORS, 0x3ac0178         # trade_in_mileage_173.S: table of (odometer up to, % of the price when new)
.text
.globl _start
# From RVA 0x3ac0950, a model's first car: r12d = its price. Ends with the two instructions the call replaced.
_start:
  push rax
  sub rsp,16
  movss [rsp],xmm0
  mov edi,r12d
  call real_price
  mov r12d,eax
  movss xmm0,[rsp]
  add rsp,16
  pop rax
  mov rsi,r14
  sub rsi,rax
  ret
# From RVA 0x3ac0ac5, one more car of a listed model: esi = code, rax = its place in the list.
.globl another
another:
  push rax
  sub rsp,16
  mov rdi,[r12+0x50]
  call FIND_PRICE
  mov edi,[rax+4]
  call real_price
  add rsp,16
  mov rcx,[rsp]
  lea rcx,[rcx+rcx*2]
  mov rdx,[rbp-0xb8]
  mov rdx,[rdx+8]
  cmp eax,[rdx+rcx*4+4]
  jbe 1f
  mov [rdx+rcx*4+4],eax
1:
  pop rax
  mov rcx,[rbp-0xc0]            # the instruction the call replaced
  ret

real_price:                     # (price) -> what the car at r13 brings, as in trade_in_mileage_173.S
  push rbx
  push r12
  sub rsp,0x88
  mov ebx,edi
  mov rdi,rsp
  call CAR_INIT
  movzx edi,word ptr [r13+8]
  mov rsi,rsp
  call GET_CAR
  test al,al
  jz 4f
  mov rax,[rsp]
  test rax,rax
  jz 4f
  mov rax,[rax+0x10]
  test rax,rax
  jz 4f
  mov ecx,[rax+8]               # odometer, meters
  .byte 0x4c,0x8d,0x05          # lea r8,[rip -> FACTORS]
  .long FACTORS-0x3ac03f0-(1f-_start)
1:
  cmp ecx,[r8]
  jbe 2f
  add r8,8
  jmp 1b
2:
  mov eax,[r8+4]
  imul rax,rbx
  xor edx,edx
  mov ecx,1000
  div rcx
  imul ebx,eax,10
  test ebx,ebx
  jnz 4f
  mov ebx,10
4:
  mov rdi,rsp
  call CAR_FREE
  mov eax,ebx
  add rsp,0x88
  pop r12
  pop rbx
  ret
