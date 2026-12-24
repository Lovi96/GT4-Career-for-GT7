/* GT4 career fork, GT7 1.73: every race has its own event logo.
 *
 * GT7 takes the logo from the EventType of the folder a race is in, so all events in one folder
 * share it. gt4_halls.py adds EventType rows without a folder (the game leaves them out of the
 * directory) that only carry a logo name, and stores how far such a row is from the folder's own
 * row, in bytes, in padding the game doesn't use: EventTable @0x9c, MenuBookRace @0x04. Rows are
 * 16 bytes and stay in one block when loaded. 0 = the folder's own logo.
 *
 * Both pieces are written over the game's own code, no extra space needed. Build: as, ld with
 * --section-start for the four sections below (addresses are RVAs), bytes to patch_exe.EXTRA_PATCHES. */
        .intel_syntax noprefix

/* GetRaceEventType (RVA 0x3c32990) returns {EventTable row, EventType row}. r14 = event row,
 * [rbx+0x28] = the folder's type row, rcx = result. The middle piece replaces an overflow check
 * on a list size that can never be true. */
        .section .race, "ax"                    /* 0x3c32b77 */
        .byte 0xeb, 0x81                 /* jmp short race_type */
race_done:
        mov [rcx + 8], rdx
        .byte 0x0f, 0x1f, 0x44, 0, 0            /* nop */
race_out:                                       /* 0x3c32b82 */

        .section .check, "ax"                   /* 0x3c32af8 */
        jmp short check_out
race_type:
        mov edx, [r14 + 0x9c]
        add rdx, [rbx + 0x28]
        mov [rcx], r14
        .byte 0xeb, 0x6f                 /* jmp short race_done */
        nop
check_out:                                      /* 0x3c32b0b */

/* Cafe book race page (RVA 0x3a650e0): r15 = MenuBookRace row, rdx = the folder's type row, never
 * null here (the check for that made room). The call after it finds the folder by type id. */
        .section .book, "ax"                    /* 0x3a65180 */
        mov edi, [rdx]
        mov ecx, [r15 + 4]
        add rdx, rcx
        mov [rbx + 8], rdx
        .byte 0x66, 0x90                        /* nop */
