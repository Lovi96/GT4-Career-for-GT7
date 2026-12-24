# GT7 1.73: what the game pays for a car and its parts falls with the mileage, like GT4.
# The car valuation's detail list (exe RVA 0x3ac3fb0) copies the price list entry (25% of the price
# when new, trade_in_offline_173.S) for every car. Its call at 0x3ac433c, made once per car right
# after that, comes here: price and parts rate x the used dealer's factor for this car's mileage
# (shop.USED_PRICE_FACTORS), then on to the function it called.
# Lives in the download-finished callback at 0x3ac0100, dead since the offline price list.
# Build: as + ld -Ttext=0x3ac0100 --oformat binary. The bytes live in gt4gt7/patch_exe.py EXTRA_PATCHES.
# In: rsi = &CarParameter of the garage car, [rbp-0x118] = &detail list (0x30 bytes each: +4 price,
# +0xc float parts rate).
.intel_syntax noprefix
.set NEXT, 0x3ac4620
.text
.globl _start
_start:
  mov rax,[rsi]
  test rax,rax
  jz 4f
  mov rax,[rax+0x10]
  test rax,rax
  jz 4f
  mov ecx,[rax+8]                 # odometer, meters
  lea r8,[rip+table]
1:
  cmp ecx,[r8]
  jbe 2f                          # the last limit is the largest number there is
  add r8,8
  jmp 1b
2:
  mov r8d,[r8+4]                  # % of the price when new
  mov r9,[rbp-0x118]
  mov r9,[r9+0x10]                # end of the list
  mov eax,[r9-0x2c]
  imul rax,r8
  xor edx,edx
  mov ecx,1000
  div rcx
  imul eax,eax,10
  test eax,eax
  jnz 3f
  mov eax,10                      # 0 would mean "give the car away"
3:
  mov [r9-0x2c],eax
  imul eax,r8d,25
  vcvtsi2ss xmm0,xmm0,eax
  mov eax,10000
  vcvtsi2ss xmm1,xmm1,eax
  vdivss xmm0,xmm0,xmm1
  vmovss [r9-0x24],xmm0
4:
  jmp NEXT
.balign 4
table:
  .long 3499999,85, 10499999,80, 17499999,78, 34999999,77, 52499999,76
  .long 87499999,75, 139999999,65, 209999999,50, 349999999,35, 0xffffffff,10
