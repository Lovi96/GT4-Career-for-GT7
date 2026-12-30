/* GT4 career fork, GT7 1.73: the race book page shows only the rows its book has races for.
 *
 * The page has three fixed race rows. Its script (QuestMenuBookRaceEventTypeEvent.onInitialize)
 * fills one row per race and never clears the others, so a book with one or two races showed the
 * last race of the book opened before it. GT7's own books always have three.
 *
 * The script gets its quest first and makes the page (the widget RaceEventType) visible last.
 * book_quest notes how many races the quest has; shown sets the opacity of the page's rows then:
 * 1 for a row with a race, 0 for one without. Opacity 0 draws nothing and moves nothing else.
 *
 * Widget: +0x28 name (characters at +8 if there are less than 16, length +0x18), +0xb0 next widget of
 * the same parent, +0x2f0 first child, +0xe8 opacity. Quest: see book_page_173.S.
 * The page: RaceEventType / Detail / VBox / Race0, Race1, Race2.
 *
 * Three pieces, in what is left of functions that nothing calls any more. Build, one at a time:
 * as --defsym PIECE=1, 2, 3, then ld with -Ttext and all of --defsym
 *   shown=0x3abffff child=0x3e41e29 other=0x3e41e32 book_quest=0x3ac058b rows=0x72abfff
 * (addresses are RVAs; rows = the byte that multi_car_delivery_173.S leaves of its 16).
 * patch_exe.EXTRA_PATCHES has the bytes, the call and the jump. */
        .intel_syntax noprefix
        .set book_page, 0x3dc4120               /* book_page_173.S */
        .text
        .globl _start
_start:
.if PIECE == 1
/* shown: the end of the setter of a widget's `visible` (RVA 0x175e49b) jumps here; rdi = widget */
        mov rax, [rdi + 0x28]
        test rax, rax
        jz 9f
        cmp qword ptr [rax + 0x18], 13
        jne 9f
        movabs rdx, 0x65707954746e6576          /* the last 8 of "RaceEventType" */
        cmp rdx, [rax + 13]
        jne 9f
        mov edx, 0x61746544                     /* "Deta" */
        call child
        mov edx, 0x786f4256                     /* "VBox" */
        call child
        mov edx, 0x65636152                     /* "Race" */
        call child
1:      imul eax, [rax + 12], 0x30              /* the row's digit: al = 0x30 * number */
        cmp al, [rip + rows]
        sbb eax, eax
        and eax, 0x3f800000                     /* 1.0 */
        mov [rdi + 0xe8], eax
        call other
        jmp 1b
9:      ret
.elseif PIECE == 2
/* child: the first child of rdi whose name starts with edx; other: the next one beside rdi.
 * Returns rdi = widget, rax = its name. None: back to the caller's caller. */
        mov rdi, [rdi + 0x2f0]
        jmp 1f
2:      mov rdi, [rdi + 0xb0]                   /* other */
1:      test rdi, rdi
        jz 3f
        mov rax, [rdi + 0x28]
        test rax, rax
        jz 2b
        cmp edx, [rax + 8]
        jne 2b
        ret
3:      pop rax
        ret
.else
/* book_quest: the GetQuest script entry (RVA 0x2172ae) calls this */
        push rbx
        mov rbx, rsi
        call book_page
        mov rcx, [rbx + 0x1d0]
        sub rcx, [rbx + 0x1c8]                  /* 0x30 bytes a race */
        cmp rcx, 0x90
        jbe 1f
        mov cl, 0x90
1:      mov [rip + rows], cl
        pop rbx
        ret
.endif
