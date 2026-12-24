/* GT4 career fork, GT7 1.73: the Cafe's delivery scene for books that pay more than one car
 * (Special Conditions pay three).
 *
 * GT7 never pays two cars for one book. Its script (event.swift pushRewardSequence) plays one
 * delivery scene per CAR reward, but looks the car up as "the first car in the list" every time, so
 * the first car was shown three times. The garage always got the right cars.
 *
 * quest_by_id: the turn-in asks for its quest with GetQuestByDataID just before the scenes. If the
 * quest starts with two or three CAR rewards, their car codes are remembered.
 * garage_car: each scene then asks the garage for the same id. The first time it gets that car, the
 * second and third time the car next to it (cars paid together have consecutive garage ids). A car
 * is only swapped in if its code is the one the book pays; otherwise nothing changes.
 *
 * Script quest: +0x88/+0x90 rewards, 0x38 bytes each, first field = CommonReward row (@0x10 type,
 * 3 = CAR, @0x18 car code). Script car: **p + 0x208 = car code.
 *
 * Sits at RVA 0x3e41bb0, the trade-in list download, which nothing calls since the offline selling
 * patch. State: 16 unused bytes at the end of the game's data. Build: as, then
 * ld -Ttext=0x3e41bb0 --defsym=state=0x72abff0 (addresses are RVAs); patch_exe.EXTRA_PATCHES has the bytes and the two calls. */
        .intel_syntax noprefix
        .set get_quest_by_id, 0x3a5c460         /* (ctx, quest out, status out, id) -> quest uid */
        .set get_car, 0x3a31f90                 /* (ctx, garage id, car out) -> bool */
        /* state (from ld): 3 car codes, u16 first garage id, u8 next car */
        .text
        .globl _start, garage_car
_start:                                         /* from the script entry, call at RVA 0x2172dd */
        push rbx
        mov rbx, rsi
        call get_quest_by_id
        vpxor xmm0, xmm0, xmm0
        vmovdqu xmmword ptr [rip + state], xmm0
        test rax, rax
        jle 3f
        mov rcx, [rbx + 0x88]
        mov rdx, [rbx + 0x90]
        lea r8, [rip + state]
        lea r9, [r8 + 12]
1:      cmp rcx, rdx                            /* the leading CAR rewards, three at most */
        jae 2f
        mov rsi, [rcx]
        cmp dword ptr [rsi + 0x10], 3
        jne 2f
        mov esi, [rsi + 0x18]
        mov [r8], esi
        add r8, 4
        add rcx, 0x38
        cmp r8, r9
        jb 1b
2:      cmp dword ptr [rip + state + 4], 0      /* one car: nothing to do */
        jne 3f
        mov dword ptr [rip + state], 0
3:      pop rbx
        ret

garage_car:                                     /* from the script entry, call at RVA 0xebf99 */
        push rbx
        push r12
        push r13
        movzx ebx, si
        mov r12, rdx
        lea r13, [rip + state]
        call get_car
        cmp dword ptr [r13], 0
        je 9f
        movzx ecx, word ptr [r13 + 12]
        test ecx, ecx
        jnz 5f
        mov rcx, [r12]                          /* first scene: is this the book's first car? */
        mov rcx, [rcx]
        mov ecx, [rcx + 0x208]
        cmp ecx, [r13]
        jne 9f
        mov [r13 + 12], bx
        mov byte ptr [r13 + 14], 1
        jmp 9f
5:      cmp ebx, ecx
        jne 9f
        movzx esi, byte ptr [r13 + 14]
        add esi, ebx
        mov rdx, r12
        call get_car
        movzx edx, byte ptr [r13 + 14]
        mov rcx, [r12]
        mov rcx, [rcx]
        mov ecx, [rcx + 0x208]
        cmp ecx, [r13 + rdx * 4]
        je 6f
        mov esi, ebx                            /* not the car the book pays: as before */
        mov rdx, r12
        call get_car
        movzx edx, byte ptr [r13 + 14]
6:      inc edx
        mov [r13 + 14], dl
        cmp edx, 3
        je 7f
        cmp dword ptr [r13 + rdx * 4], 0
        jne 9f
7:      mov dword ptr [r13], 0                  /* last scene */
9:      pop r13
        pop r12
        pop rbx
        ret
