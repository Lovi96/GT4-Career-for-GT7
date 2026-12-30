# A text of the mod can stand for one of GT7's own: gt4_text.bin holds 0x04, page, NUL, key, NUL, and the
# game looks that text up instead, in the player's language. The dealers' lines about cars GT7 never sold
# there use it (gt4gt7/dealer_lines.py).
# Every text the mod supplies passes here first (.gt4cc section 0xa8c, gt4_hook_rtext_get's "found" exit).
# Sits at exe RVA 0x3ac027a, in the dead rest of UpdateTradeInMarketAsync's download callback, behind
# used_livery_picture_173.S (54 bytes free).
#
#   as --64 -o s.o text_alias_173.S && ld -Ttext=0x3ac027a --oformat binary -o s.bin s.o
.intel_syntax noprefix
.set SOPHY_TEXT, 0x3abfeb0      # sophy_labels_173.S
.set RTEXT_GET, 0x3447500       # bool (this, RTextStr *, page, key)
.globl _start
_start:                         # rdi = this, rsi = RTextStr * (+8 text)
  mov rax,[rsi+8]
  cmp byte ptr [rax],4
  jne SOPHY_TEXT
  pop rcx                       # not back to the hook: the lookup starts over
  lea rdx,[rax+1]
  mov rcx,rdx
1:
  inc rcx
  cmp byte ptr [rcx-1],0
  jne 1b
  jmp RTEXT_GET
