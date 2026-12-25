# AI cars with upgrades: the biggest turbo GT7 sells for the car, fitted with the game's own functions, the same two
# it calls for a finished car that comes with a turbo. The code that builds the cars of a race calls this for each.
# An entry asks for it with CustomBoPPower above 100: 100 in every race of the game's, and the game itself only
# looks at it in races with a custom balance of performance. The player's entry has 100.
# Lives in what is left of the old trade-in list download, behind map_label_173.S (157 bytes; hook at RVA 0x2e43075).
# Build: as + ld -Ttext=0x3e41dc3 --oformat binary. The bytes live in gt4gt7/patch_exe.py EXTRA_PATCHES.
.intel_syntax noprefix
.set GET_PARTS, 0x2ab6940       # (car): +0x338 = its turbos, a list of part numbers by TURBINE_KIT_CATEGORY, -1 = none
.set OWN_TURBO, 0x2aca610       # (car, category)
.set FIT_TURBO, 0x2acaa40       # (car, category): only parts the car owns, not in a race with balance of performance
.text
.globl _start
_start:                         # rbx = car or 0, [rbp-0x98] = its entry; returns with the zero flag for rbx
  mov [rbp-0xb0],rbx            # the instruction the call replaced
  test rbx,rbx
  jz 3f
  mov rax,[rbp-0x98]
  cmp dword ptr [rax+0x12c],0x42c80000  # above 100.0
  jle 2f
  push r12
  mov rdi,rbx
  call GET_PARTS
  mov rcx,[rax+0x338]
  mov r12,[rax+0x340]
  sub r12,rcx
  shr r12,2
0:                              # the highest category the car has; 0 = its stock turbo
  dec r12d
  jle 1f
  cmp dword ptr [rcx+r12*4],-1
  je 0b
  mov rdi,rbx
  mov esi,r12d
  call OWN_TURBO
  mov rdi,rbx
  mov esi,r12d
  call FIT_TURBO
1:
  pop r12
2:
  test rbx,rbx
3:
  ret
