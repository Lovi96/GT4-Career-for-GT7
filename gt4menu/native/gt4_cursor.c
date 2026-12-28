/*
 * GT4 Menu Converter: GT4's cursor in place of the pointer of GT7's menus (GT7 1.73).
 *
 * All menus draw one of two widgets as the pointer: Cursor, or CursorWait while the game is busy. Both have a part with
 * the picture of the arrow. It gets GT4's (gt4menu/cursor_picture.py), for CursorWait the one with the clock, and the
 * widget GT4's size and tilt. The tip is in the middle of the picture's top edge in both games. Without those files GT7's
 * own pointer is seen.
 */
#include "gt4_widget.h"

#pragma GCC visibility push(hidden)
extern uint64_t g_draw_widget(char *menus, char *widget);
extern int32_t  g_open(const char *path, int32_t flags, uint32_t mode);
extern int32_t  g_close(int32_t fd);
#pragma GCC visibility pop

/* ---- Change the look here. ---- */
#define CURSOR_SIZE 72.0f  /* of the picture, in GT7's units (1080 for the screen's height): GT4 has 32 of 480 */
#define CURSOR_TURN -22.5f /* GT4 leans it like this at nearly every button */
/* ------------------------------- */

/* in what the menus share */
#define CURSOR 0x730
#define CURSOR_WAIT 0x738

/* /APP_DATA is the game's own name of the folder: for the system's functions it is /download0/APP_DATA. */
#define SYSTEM "/download0"
static const char ARROW[] = SYSTEM "/APP_DATA/gt4_cursor.png", WAIT[] = SYSTEM "/APP_DATA/gt4_cursor_wait.png";
static volatile int files; /* 1 = there, -1 = not */

static int there(const char *path) {
    int fd = g_open(path, 0, 0);
    if (fd < 0) return 0;
    g_close(fd);
    return 1;
}

static void changed(char *widget) { __atomic_fetch_or((uint32_t *)(widget + FLAGS), 1, __ATOMIC_SEQ_CST); }

/* the call that draws the pointer (RVA 0x16dc079) */
uint64_t cursor_draw(char *menus, char *widget) {
    int wait = widget && widget == PTR(menus, CURSOR_WAIT);
    if (!wait && (!widget || widget != PTR(menus, CURSOR))) return g_draw_widget(menus, widget);
    if (!files) files = there(ARROW) && there(WAIT) ? 1 : -1;
    if (files < 0) return g_draw_widget(menus, widget);

    char *arrow = PTR(widget, FIRST_PART);
    while (arrow && !is_name(arrow, wait ? "main0" : "main")) arrow = PTR(arrow, NEXT);
    if (!arrow) return g_draw_widget(menus, widget);
    const char *file = (wait ? WAIT : ARROW) + sizeof SYSTEM - 1;
    if (!text_is(arrow + PICTURE_PATH, file)) /* GT7's /image/4k/cursor/pointer.png */
        set_picture(arrow, file, (wait ? sizeof WAIT : sizeof ARROW) - sizeof SYSTEM);

    F32(widget, SIZE) = F32(widget, SIZE + 4) = CURSOR_SIZE;
    F32(widget, MOVED) = -CURSOR_SIZE / 2; /* the game does the same with its size */
    F32(widget, TURN) = CURSOR_TURN;
    changed(widget);
    for (char *part = PTR(widget, FIRST_PART); part; part = PTR(part, NEXT)) {
        if (part != arrow) { /* CursorWait's turning circle: GT4 has the clock */
            F32(part, OPACITY) = 0;
            continue;
        }
        F32(part, PLACE) = F32(part, PLACE + 4) = 0; /* as large as the widget */
        F32(part, SIZE) = F32(part, SIZE + 4) = 1;
        F32(part, PIVOT + 4) = 0; /* GT7 makes it a little smaller at times: the tip stays */
        changed(part);
    }
    return g_draw_widget(menus, widget);
}
