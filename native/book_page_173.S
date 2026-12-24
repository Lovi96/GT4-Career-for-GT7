/* GT4 career fork, GT7 1.73: the race book page (Cafe, top bar). Two changes, both made only in
 * the copy of the quest that the game's scripts get from GetQuest. The game's own quest data, the
 * progress and what turning the book in pays are not touched.
 *
 * 1. The page has three fixed race rows and lists the first three races. The races are rotated so
 *    the rows show the last race before the first unfinished one, then what comes next.
 * 2. With "hide prize cars" on (MenuBookRace row @0x64 = 1, written by gt4_halls), the prize car
 *    becomes a code no car has. The page then finds no maker, and the two script entries below give
 *    it the mod's question mark picture (gt4_mystery_car.png, written by the installer; GT7's own
 *    question mark icon is white on the page's paper) and an empty name. It stays hidden once every
 *    race is done: the delivery scene at turn-in is the reveal, and it takes the car from the
 *    garage, not from this copy. The archive shows no prizes at all, as in GT7.
 *
 * Quest object (script copy): +0x88/+0x90 rewards, 0x38 bytes each, first field = CommonReward row
 * (@0x10 type, @0x18 car code, @0x1c variation); +0x1a8 MenuBookRace row (0 for other books);
 * +0x1c8/+0x1d0 races, 0x30 bytes each.
 *
 * Sits in the old "one sale per model per 24 h" check (RVA 0x3dc4120, 288 bytes with
 * its padding), which nothing
 * calls once CanSellCar always says yes. Build: as, then ld -Ttext=0x3dc4120 (addresses are
 * RVAs); patch_exe.EXTRA_PATCHES has the bytes and the three jumps here. */
        .intel_syntax noprefix
        .set get_quest, 0x3a5c450               /* (ctx, quest out, status out, id) -> bool */
        .set race_done, 0x3a7e4c0               /* (race) -> bool: podium reached */
        .set string_from, 0x3e220               /* (string out, const char *) */
        .set car_thumbnail, 0x2b97860           /* (string out, car code, colour) */
        .set car_short_name, 0x2b99f80          /* (string out, car code) */
        .set MYSTERY, 0x7ffffff1
        .text
        .globl _start, thumbnail, short_name
_start:                                         /* from the GetQuest script entry, RVA 0x2172ae */
        push rbx
        mov rbx, rsi
        call get_quest
        test al, al
        jz 9f
        add rbx, 0x1c8                          /* rbx -> races: begin, end */
        cmp qword ptr [rbx - 0x20], 0
        je 9f                                   /* not a race book */
        push r12
        push rax
        mov r12, [rbx]
1:      cmp r12, [rbx + 8]                      /* find the first unfinished race */
        je 2f
        mov rdi, r12
        call race_done
        add r12, 0x30
        test al, al
        jnz 1b                                  /* leaves r12 one past the unfinished race */
2:      mov rcx, [rbx - 0x20]
        cmp dword ptr [rcx + 0x64], 1
        jne 4f
        mov rcx, [rbx - 0x140]
3:      cmp rcx, [rbx - 0x138]
        je 4f
        mov rdx, [rcx]
        cmp dword ptr [rdx + 0x10], 3
        jne 5f
        lea rdx, [rip + mystery_row - 0x18]
        mov [rcx], rdx
5:      add rcx, 0x38
        jmp 3b
4:      sub r12, 0x60                           /* top row: the race before it, */
        mov rax, [rbx + 8]
        add rax, -0x90                          /* but always fill all three rows */
        cmp r12, rax
        cmova r12, rax
6:      mov rdi, [rbx]
        cmp r12, rdi
        jbe 8f
        movups xmm0, [rdi]                      /* first race to the end, the rest one up */
        movups xmm1, [rdi + 0x10]
        movups xmm2, [rdi + 0x20]
        lea rsi, [rdi + 0x30]
        mov rcx, [rbx + 8]
        sub rcx, rsi
        rep movsb
        movups [rdi], xmm0
        movups [rdi + 0x10], xmm1
        movups [rdi + 0x20], xmm2
        sub r12, 0x30
        jmp 6b
8:      pop rax
        pop r12
9:      pop rbx
        ret
thumbnail:                                      /* from GetCarThumbnail73, RVA 0xcc0f40 */
        mov rcx, [rsi + 8]
        mov rax, [rsi]
        mov esi, [rax]
        mov edx, [rcx]
        cmp esi, MYSTERY
        jne car_thumbnail
        lea rsi, [rip + question_mark]
        jmp string_from
short_name:                                     /* from GetTextCarShortName, RVA 0xcc15b0 */
        mov rax, [rsi]
        mov esi, [rax]
        cmp esi, MYSTERY
        jne 1f
        or esi, -1                              /* no car: empty name */
1:      jmp car_short_name
mystery_row:                                    /* CommonReward @0x18; @0x1c only has to be >= 0, */
        .long MYSTERY                           /* so the text below doubles as the variation */
question_mark:
        .asciz "/APP_DATA/gt4_mystery_car.png"
_end:
