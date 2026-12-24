/* GT4 career fork, GT7 1.73: every track, event folder and championship is open from the first
 * boot of a new career, with no Cafe visit and no save editing.
 *
 * The world circuits' own Initialize (RVA 0x3c31e20) runs with the player's data loaded. It first
 * unlocks the tracks that the collector level allows (call at RVA 0x3c31e53 -> 0x3c30f30), then
 * builds the list of open events from the player's unlocked event types (0x3c31aa0). That call
 * now goes here: the same unlock, then every track (as UnlockAllLocation does), every event type
 * and every championship. The unlock functions skip ids the player already has.
 *
 * Sits in the padding behind the trade-in replacement (trade_in_offline_173.S), RVA 0x3abfe40,
 * 112 bytes at most. Build: as, then ld -Ttext=0x3abfe40 (addresses are RVAs), then the
 * bytes go to patch_exe.EXTRA_PATCHES. The three Is...Unlocked checks are patched there too. */
        .intel_syntax noprefix
        .set level_unlocks, 0x3c30f30           /* unlock tracks up to the collector level */
        .set wm_locations, 0xf21660             /* (out, 0): WMLocations table, 0x38-byte rows */
        .set table_release, 0x45d80
        .set player_data, 0x2da66c0
        .set unlock_location, 0x2dcb9d0         /* (player, id) */
        .set unlock_event_type, 0x2dcbb80       /* (player, id) */
        .set unlock_championships, 0x3c33f20    /* all of them */
        .set event_types, 48                    /* EventType ids are 1..48 */
        .text
        .globl _start
_start:
        push rbx
        push r12
        sub rsp, 0x38
        call level_unlocks
        mov rdi, rsp
        xor esi, esi
        call wm_locations
        mov rbx, [rsp + 8]
        mov r12d, [rbx + 8]             /* rows (never 0) */
        mov rbx, [rbx + 0x10]
1:      call player_data
        mov rdi, rax
        mov esi, [rbx]
        call unlock_location
        add rbx, 0x38
        dec r12d
        jnz 1b
        mov rdi, [rsp + 0x10]
        test rdi, rdi
        jz 3f
        call table_release
3:      push event_types
        pop rbx
2:      call player_data
        mov rdi, rax
        mov esi, ebx
        call unlock_event_type
        dec ebx
        jnz 2b
        add rsp, 0x38
        pop r12
        pop rbx
        jmp unlock_championships
