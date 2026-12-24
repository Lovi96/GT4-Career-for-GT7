/* GT4 career fork, GT7 1.73: Cafe book progress on the home map's World Circuits label only.
 *
 * The layouts of many screens (Cafe book page, top menu, race screens, ...) use the same text,
 * MapView/MAP_PVN_COURSES, and keep the copy they got when they were loaded. With the progress in
 * that text the book page showed the book that was active back then. So the shared text stays
 * GT7's own, and a label that sits under MapViewRoot (the home map) asks for the mod's own key
 * GT4_WC_PROGRESS (rtext_mod.WC_COUNTER_KEYS) instead. If that is missing it gets the normal text.
 *
 * Strings (keys, widget names at +8 of the name object too): +8 characters, or a pointer to them if
 * the capacity at +0x20 is 16 or more; +0x18 length. Widget: +0x28 name, +0xa0 parent.
 *
 * Sits behind multi_car_delivery_173.S in the unused trade-in list download. Build: as, then
 * ld -Ttext=0x3e41cc0 (addresses are RVAs); patch_exe.EXTRA_PATCHES has the bytes and the call. */
        .intel_syntax noprefix
        .set get_text, 0x16c8d10        /* (widget, text out, page, key) -> bool */
        .text
        .globl _start
_start:                                 /* from the text widget's SetKey, call at RVA 0x1722e54 */
        push rbx
        push r12
        push r13
        push r14
        push rax                        /* keeps the stack aligned */
        mov rbx, rdi
        mov r12, rsi
        mov r13, rdx
        mov r14, rcx
        cmp qword ptr [rcx + 0x18], 15
        jne 8f
        lea rax, [rcx + 8]
        cmp qword ptr [rcx + 0x20], 16
        jb 1f
        mov rax, [rax]
1:      mov rdx, [rip + shared_key]
        cmp rdx, [rax]
        jne 8f
        mov rdx, [rip + shared_key + 7]
        cmp rdx, [rax + 7]
        jne 8f
        mov r8d, 32                     /* parents to look at, at most */
2:      mov rdi, [rdi + 0xa0]
        test rdi, rdi
        jz 8f
        mov rax, [rdi + 0x28]
        test rax, rax
        jz 3f
        cmp qword ptr [rax + 0x18], 11
        jne 3f
        cmp qword ptr [rax + 0x20], 16
        jae 3f
        mov rdx, [rip + map_root]
        cmp rdx, [rax + 8]
        jne 3f
        mov edx, [rip + map_root + 7]
        cmp edx, [rax + 15]
        je 4f
3:      dec r8d
        jnz 2b
        jmp 8f
4:      mov rdi, rbx
        mov rsi, r12
        mov rdx, r13
        lea rcx, [rip + own_key]
        call get_text
        test al, al
        jnz 9f
8:      mov rdi, rbx
        mov rsi, r12
        mov rdx, r13
        mov rcx, r14
        call get_text
9:      pop rcx
        pop r14
        pop r13
        pop r12
        pop rbx
        ret
shared_key: .ascii "MAP_PVN_COURSES"
map_root:   .ascii "MapViewRoot"
own_key:    .quad 0                     /* a string as above */
            .asciz "GT4_WC_PROGRESS"
            .quad 15, 15
