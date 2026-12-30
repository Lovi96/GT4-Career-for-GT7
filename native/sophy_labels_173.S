# Race names and descriptions say so when Gran Turismo Sophy drives the AI cars (RyGT's Sophy AI folder).
# Sits at exe RVA 0x3abfeb0, in the dead rest of UpdateTradeInMarketAsync (behind trade_in_offline_173.S).
#
# gt4_text.bin holds two versions of such a text: 0x02 or 0x03, the normal text, NUL, the Sophy text, NUL.
# 0x02 = a layout Sophy always drives on, 0x03 = one of the ten she knows but GT7 never offers with her.
# Every text the mod supplies passes here on its way out (.gt4cc section 0xa8c by way of text_alias_173.S, a call
# because the return address gives the section's address), so a change of the RyGT setting shows with the next start of the game.
#
#  - Sophy is in use when RyGT has hooked the per-frame function it drives her from: the first byte is no
#    longer `push rbp`. RyGT only does that with a complete Sophy folder and without SHADGT_GT7_SOPHY=0.
#  - The ten layouts: newer RyGT builds keep her off them ("Sophy only on official layouts"), unless
#    SHADGT_GT7_SOPHY_OFFICIAL_TRACKS=0 or SHADGT_GT7_SOPHY_ALL_TRACKS=1 is set. A build has that rule when
#    its renderer (libSceVideoOut.prx) holds the switch's name. Looked up once, kept in the section.
#
#   as --64 -o s.o sophy_labels_173.S && ld -Ttext=0x3abfeb0 --oformat binary -o s.bin s.o
.intel_syntax noprefix
.set RET, 0xa91                 # section offsets
.set STUB_TEXT, 0x1010
.set TEN_LAYOUTS, 6456          # 0 = not looked up yet, 1 = Sophy stays off them, 2 = she drives there
.set RACE_FRAME, 0x209a190
.set OFFICIAL_IS_0, 0x64c7830b  # hash of SHADGT_GT7_SOPHY_OFFICIAL_TRACKS=0 with its NUL
.set ALL_IS_1, 0xb19550cc       # hash of SHADGT_GT7_SOPHY_ALL_TRACKS=1 with its NUL
.globl _start
_start:                         # rsi = RTextStr * (+4 length with NUL, +8 text)
  pop rcx
  mov rax,[rsi+8]
  mov dl,[rax]
  sub dl,2
  cmp dl,1
  jbe 1f
  add rcx,STUB_TEXT-RET
  jmp rcx
1:
  xor r9d,r9d                   # texts to skip
  .byte 0x80,0x3d               # cmp byte ptr [rip -> RACE_FRAME],0x55
  .long RACE_FRAME-0x3abfeb0-(2f-_start)
  .byte 0x55
2:
  je 4f
  test dl,dl
  jz 3f
  cmp byte ptr [rcx+TEN_LAYOUTS-RET],0
  jne 5f
  call ten_layouts
  mov [rcx+TEN_LAYOUTS-RET],al
5:
  cmp byte ptr [rcx+TEN_LAYOUTS-RET],2
  jne 4f
3:
  inc r9d
4:
  mov rax,[rsi+8]
  inc rax
6:
  xor ecx,ecx
7:
  inc ecx
  cmp byte ptr [rax+rcx-1],0
  jne 7b
  dec r9d
  js 8f
  add rax,rcx
  jmp 6b
8:
  mov [rsi+8],rax
  mov [rsi+4],ecx
  push 1
  pop rax
  ret

ten_layouts:                    # -> al; keeps rcx, rsi, r9
  mov r8,gs:[0x60]              # PEB
  mov r10,[r8+0x20]
  mov r10,[r10+0x80]            # environment: UTF-16 strings, an empty one ends it
1:
  cmp word ptr [r10],0
  je 3f
  mov eax,0x811c9dc5            # FNV-1a over the characters
2:
  movzx edx,word ptr [r10]
  add r10,2
  xor eax,edx
  imul eax,eax,0x1000193
  test edx,edx
  jnz 2b
  cmp eax,OFFICIAL_IS_0
  je yes
  cmp eax,ALL_IS_1
  je yes
  jmp 1b
3:
  mov r8,[r8+0x18]              # loaded modules
  add r8,0x20
  mov r10,r8
4:
  mov r10,[r10]
  cmp r10,r8
  je yes
  cmp word ptr [r10+0x48],36    # "libSceVideoOut.prx"
  jne 4b
  mov rdx,[r10+0x50]
  movabs rax,0x0065006400690056
  cmp [rdx+12],rax
  jne 4b
  mov r8,[r10+0x20]             # its image
  mov edx,[r8+0x3c]
  add rdx,r8
  movzx eax,word ptr [rdx+0x14]
  lea rdx,[rdx+rax+0x18]        # section headers; .rdata is among the first ones
  movabs rax,0x000061746164722e
5:
  cmp [rdx],rax
  je 6f
  add rdx,40
  cmp byte ptr [rdx],0
  jne 5b
  jmp yes
6:
  mov r10d,[rdx+12]
  add r10,r8
  mov r8d,[rdx+8]
  lea r8,[r10+r8-12]
  movabs rax,0x4149434946464f5f # "_OFFICIAL_TR"
7:
  cmp [r10],rax
  jne 8f
  cmp dword ptr [r10+8],0x52545f4c
  je no
8:
  inc r10
  cmp r10,r8
  jb 7b
yes:
  mov al,2
  ret
no:
  mov al,1
  ret
