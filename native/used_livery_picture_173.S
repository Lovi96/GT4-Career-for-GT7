# The used dealer's tiles show a photo of the car. For a car with one of the game's own liveries they ask for the
# livery's own photo, /livery/style/10000000/<n>/used.jpg, which no livery has. The mod brings its own photos of the
# cars it sells there, so an image with such a path loads /APP_DATA/gt4_used_<n>.jpg instead (gt4gt7/data/used_photos).
# Build: as + ld -Ttext=0x3ac0200 --oformat binary.
.intel_syntax noprefix
.text
.globl _start
# Jumped to from RVA 0x167e9c8, right after an image has copied its path: rbx = the image, its path is the string
# at +0x20 (text or pointer to it +0x28, length +0x38, capacity +0x40).
_start:
  mov r15,[rbx+0x38]
  cmp r15,33
  jb 9f
  mov rax,[rbx+0x28]              # longer than 15 letters: always a pointer
  mov rdx,0x2f79726576696c2f      # "/livery/"
  cmp [rax],rdx
  jne 9f
  mov rdx,0x67706a2e64657375      # "used.jpg"
  cmp [rax+r15-8],rdx
  jne 9f
  push rdi
  mov rdx,0x5441445f5050412f      # "/APP_DAT"
  mov [rax],rdx
  mov rdx,0x73755f3474672f41      # "A/gt4_us"
  mov [rax+8],rdx
  mov dword ptr [rax+16],0x5f6465 # "ed_"
  lea rdi,[rax+19]
  lea rsi,[rax+23]                # <n>, behind "/livery/style/10000000/"
  lea rcx,[r15-32]
  rep movsb
  mov dword ptr [rdi],0x67706a2e  # ".jpg"
  mov byte ptr [rdi+4],0
  pop rdi
  sub r15,9
  mov [rbx+0x38],r15
9:
  test r15,r15
  jmp 0x167e9cf
