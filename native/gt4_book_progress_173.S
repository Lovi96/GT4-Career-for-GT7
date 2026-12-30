/* GT4 career fork, GT7 1.73: live progress of the active Cafe race book in the World Circuits map label.
 * Code sits in two unused zero runs of the .gt4cc section (2896..3071, 4112..4351); data sits in
 * the zero-filled, mapped tail past g_state (g_state = 4352..5711). Offsets are section offsets
 * of the 1.73 blob in gt4gt7/data/gt4_native_hook_173.json.
 *
 *  - stub_reset: read_save_sig's `and qword [rsi+8],0` (section 430) calls here; it also zeroes
 *    the per-book win counts, so every save read counts from scratch.
 *  - stub_row:   read_save_sig's EVTR row loop `add [r12+4],edx` (section 793) calls here with the
 *    96-byte row at rsp+8+0x1a. Row +0x3D = best finish (1-based), +0x33 = event id (u32 BE).
 *    A win counts for book b when the EventPP table (gt4_text.bin) maps id ^ "GT4H" to b.
 *  - The QUEST hook: read_save_sig's "not EVTR" branch (section 0x275) jumps to stub_quest. The
 *    QUEST payload is a 0x56 byte head (+0x52 = u32 BE count of books whose page was OPENED, not
 *    accepted), their u32 BE ids padded to 4, 0x10e bytes, then 64 "qupd" records of 0x170 bytes.
 *    A record's +0x32 is the id of a quest in progress (0 = free record). The active book is the
 *    first record with a Cafe book's id; without one, no book is accepted.
 *  - stub_text:  gt4_hook_rtext_get's "found" exit (section 2700) comes here through
 *    sophy_labels_173.S (rsi = RTextStr *), which handles texts starting with 0x02 or 0x03.
 *    A text starting with 0x01 is a template. The active book's text entry (key64 0x47340000 +
 *    quest id; value chr(0x20 + races) + chr(0x1F + Cafe ordinal & 127) + "Name %p/N"; quest id 0 =
 *    no book) goes into %m, then the template is formatted into a static buffer.
 */
        .intel_syntax noprefix
        .set rss_other, 0x351   /* read_save_sig: other section, consumed = 0 */
        .set rss_next, 0x353    /* read_save_sig: skip the rest of the section */
        .set skip_bytes, 0xca3  /* (fd, n) -> 0 or -1 */
        .text
        .org 0
gt4_fmt:                        /* (dst, fmt, const FmtCtx *) */

/* GT4 calendar: every action that passed a day in GT4 passes exactly one day.
 *  - one of our races passes its day when it starts, finished or not (race_day_173.S);
 *  - every other race result the game reports (gt4_process_race_result entry, section 0xe2d) adds
 *    one pending day, applied at the next save write;
 *  - licence tests and missions never reach that hook, so a save write with no pending race
 *    where an event record's result changed (read_save_sig's state sum, now the sum of row
 *    +0x3D + 1; new rows without a result add 0) adds one;
 *  - a save write where the garage size changed (car bought, sold or won) adds one;
 *  - a save write where credits went down and the garage did not change (parts, tuning, paint,
 *    maintenance) adds one.
 * This replaces the old day maths of sync_calendar_from_mount (section 0x757..0x794: +4 per new
 * event record, +2 per rerun record, +3 for credits only), whose bytes hold the new code. */
        .org 0x757
sync_days:                      /* edi = garage, r9d = credits, r10d = results sum; previous at
                                   [rsp+0x34] / [rsp+0x38] / [rsp+0x30] */
        xor ecx, ecx
        xchg ecx, dword ptr [rip + race_days]
        test ecx, ecx
        jnz 3f
        cmp r10d, dword ptr [rsp + 0x30]    /* licence test / mission: an event result changed */
        setne cl
3:
        movzx ecx, cx           /* a race whose day passed at its start counts 0x10000 */
        cmp edi, dword ptr [rsp + 0x34]
        jne 1f
        cmp r9d, dword ptr [rsp + 0x38]
        jae 2f
1:
        inc ecx
2:
        test ecx, ecx
        jnz sync_apply
        jmp sync_keep
        .org 0x78b              /* race_day_173.S knows these two addresses */
stub_race:                      /* both go to race_day_173.S in the exe */
        .byte 0xe8
race_result_rel:
        .long 0
stub_start:
        .byte 0xe8
race_start_rel:
        .long 0
sync_end:

/* sync_calendar_from_mount's day apply (section 0x795..0x7ea) used to clamp days at the
 * milestone weeks; GT4 days come one at a time, so it just adds them, and the freed bytes hold
 * the rest of the QUEST reader. */
        .org 0x795
sync_apply:                     /* ecx = days to add */
        add dword ptr [rsp + 0x28], ecx
        jmp sync_keep
quest_pick:                     /* rest of stub_quest: rsi = qbuf with the payload head */
        movzx edx, byte ptr [rsi + 0x55]
        add edx, 3
        and edx, -4             /* the id list is padded to 4 ids */
        lea edx, [rdx * 4 + 0x10e]
        call quest_read         /* up to the first "qupd" record */
1:
        cmp ebp, ebx
        jae 2f                  /* last record passed: edx = no book's id */
        mov edx, 0x170
        call quest_read
        mov edx, dword ptr [rsi + 0x32]
        bswap edx
        test dh, dh             /* Cafe books are 601..942, GT7's guides 101..155 */
        jz 1b
2:
        mov dword ptr [rip + active_qid], edx
        jmp rss_next
/* Used Car Dealer appraisal (selling) button: the scripts' quest status lookup (call at exe RVA
 * 0x2173a2, esi = quest id) asks whether 699 (GT7's final book) is complete. The answer is
 * "complete" (2) once every race of any book is won (book_done, from the last save read). */
        .org 0x7d6              /* fixed: patch_exe recognises installed exes by the hook's target */
sell_gate:
        cmp si, 0x2bb           /* 699 */
        je sell_more
sell_orig:
        .byte 0xe9              /* jmp the original lookup (fixup) */
sell_rel:
        .long 0
quest_end:
        .org 0x7eb
sync_keep:                      /* sync_calendar_from_mount: no days, store the new signature */

        .org 0xafc              /* padding between two lookup tables (0xaf0..0xafb, 0xb10..) */
sell_more:
        cmp byte ptr [rip + book_done], 0
        je sell_orig
        push 2
        pop rax
        ret
hole_end:

        .org 2896
stub_reset:
        and qword ptr [rsi + 8], 0
        push rdi
        push rcx
        push rax
        lea rdi, [rip + total]
        push 34                 /* total + book_done + counts (book ordinals 1-96, 98-127) */
        pop rcx
        xor eax, eax
        rep stosd
        pop rax
        pop rcx
        pop rdi
        ret
stub_row:                       /* replaces `add [r12+4],edx` (the state byte sum) */
        push rax
        mov eax, dword ptr [rsp + 0x67] /* row +0x3D: result (0xffffffff = no result yet) */
        inc eax
        add dword ptr [r12 + 4], eax    /* results sum: rows without a result add 0 */
        push rcx
        push rdx
        push rsi
        push rdi
        push r8
        push r9
        mov al, byte ptr [rsp + 64 + 0x57]
        dec al
        cmp al, 0               /* a win; GT7's own books take a podium (2) */
        ja 2f
        mov edi, dword ptr [rsp + 64 + 0x4d]
        bswap edi
        xor edi, 0x47543448
        call gt4_lookup_event_pp        /* hall race: races << 8 | Cafe ordinal (from 1); else 0 */
        test al, al
        jz 2f
        lea rcx, [rip + counts]
        movzx edx, al
        inc byte ptr [rcx + rdx]
        cmp byte ptr [rcx + rdx], ah
        jb 3f
        mov byte ptr [rcx - 4], 1       /* book_done: every race of some book is won */
3:
        inc dword ptr [rcx - 8]         /* total: hall races won, all books */
2:
        pop r9
        pop r8
        pop rdi
        pop rsi
        pop rdx
        pop rcx
        pop rax
        ret
stub_quest:                     /* eax = section tag, ebx = payload length, r13d = fd */
        cmp eax, 0x53455551     /* "QUES" */
        jne 9f
        xor ebp, ebp            /* bytes read = consumed */
        push 0x56
        pop rdx
        call quest_read         /* payload head; +0x52 = u32 BE count of opened books */
        jmp quest_pick
quest_read:                     /* read edx bytes into qbuf; returns rsi = qbuf, ebp += edx */
        add ebp, edx
        mov edi, r13d
        lea rsi, [rip + qbuf]
        push rsi                /* also aligns the stack */
        .byte 0xe8              /* call gt7_read_all (fixup) */
read_all_rel:
        .long 0
        pop rsi
        ret
9:
        jmp rss_other
rows_end:

        .org 3098
gt4_lookup_event_pp:            /* (code_hash) -> target_pp or 0; leaf */
        .org 3173
bsearch_text:                   /* (blob, key64) -> Gt4TextEntry * or 0; leaf */

        .org 4112
stub_text:
        mov rax, qword ptr [rsi + 8]
        cmp byte ptr [rax], 1
        jne 9f
        push rsi
        push rax
        push rax                /* same stack alignment as before */
        mov rdi, qword ptr [rip + text_blob]
        test rdi, rdi
        jz 8f
        mov esi, dword ptr [rip + active_qid]
        or esi, 0x47340000
        call bsearch_text
        test rax, rax
        jnz 2f
        mov rdi, qword ptr [rip + text_blob]
        mov esi, 0x47340000     /* no (known) active book */
        call bsearch_text
        test rax, rax
        jz 8f
2:
        mov rdi, qword ptr [rip + text_blob]
        mov edx, dword ptr [rax + 8]
        add edx, dword ptr [rdi + 0x18]
        add rdi, rdx            /* rdi = book line */
        movzx edx, byte ptr [rdi + 1]
        sub edx, 0x1f           /* Cafe ordinal */
        and edx, 127
        lea r8, [rip + counts]
        movzx edx, byte ptr [r8 + rdx]
        lea r8, [rip + ctx]
        mov dword ptr [r8 + 12], edx    /* %p: wins in the active book */
        mov eax, dword ptr [rip + total]
        mov dword ptr [r8 + 16], eax    /* %e: wins in all hall races */
        lea rsi, [rdi + 2]
        lea rdi, [rip + line]
        mov qword ptr [r8 + 32], rdi
        mov rdx, r8
        call gt4_fmt            /* line = "Name 3/5" */
        mov rsi, qword ptr [rsp + 8]
        inc rsi
        lea rdi, [rip + outbuf]
        lea rdx, [rip + ctx]
        call gt4_fmt            /* outbuf = template with %m = line */
        pop rax
        pop rax
        pop rsi
        lea rax, [rip + outbuf]
        mov qword ptr [rsi + 8], rax
        or ecx, -1
3:
        inc ecx
        cmp byte ptr [rax + rcx], 0
        jne 3b
        inc ecx
        mov dword ptr [rsi + 4], ecx
        jmp 9f
8:                              /* no book table: show the template without its marker */
        pop rax
        pop rax
        pop rsi
        inc qword ptr [rsi + 8]
        dec dword ptr [rsi + 4]
9:
        mov eax, 1
        ret
code_end:

        .org 4376
text_blob:                      /* g_state.text_blob */
        .org 6144
ctx:                            /* FmtCtx: u32 v[8] (v[3] = %p, v[4] = %e), const char *ms */
        .skip 40
        .org 6280
line:
        .skip 72
        .org 6352
outbuf:
        .skip 88
        .org 6440
active_qid:                     /* the active Cafe book's quest id */
        .skip 4
        .org 6448
race_days:                      /* race results since the last save write */
        .skip 4
day_paid:                       /* 1 while a race runs whose day has passed already */
        .skip 4
        .org 6456
ten_layouts:                    /* sophy_labels_173.S keeps its answer here */
        .skip 4
        .org 6464
total:                          /* hall races won (cleared with counts) */
        .skip 4
book_done:                      /* 1 when some book is won in every race (cleared too) */
        .skip 4
counts:                         /* wins per book ordinal (stub_row addresses total/book_done as counts-8/-4) */
        .skip 128
        .org 6600
qbuf:                           /* QUEST payload pieces (at most 1294 bytes), up to endurance_resume.S at 0x1f00 */
        .skip 1336
