/* The widgets of GT7's menus (1.73 and 1.71), as far as the converter's code uses them. */
#include <stdint.h>

#define U8(p, o)  (*(volatile uint8_t *)((char *)(p) + (o)))
#define U32(p, o) (*(volatile uint32_t *)((char *)(p) + (o)))
#define U64(p, o) (*(volatile uint64_t *)((char *)(p) + (o)))
#define F32(p, o) (*(volatile float *)((char *)(p) + (o)))
#define PTR(p, o) (*(char *volatile *)((char *)(p) + (o)))

typedef struct { uint64_t unused; const char *text; uint64_t unused2, size, room; } Text; /* the game's string, a long one */

#pragma GCC visibility push(hidden) /* everything is in our own section: no address tables */
extern void g_set_picture(char *widget, const Text *path, uint32_t again);
#pragma GCC visibility pop

/* places in a widget */
#define NAME 0x28
#ifdef GT7_171
#define PARENT 0xa8
#define NEXT 0xb8
#define PLACE 0xe0
#define SIZE 0xe8
#define OPACITY 0xf0
#define PIVOT 0x1a8
#define MOVED 0x1c0
#define TURN 0x1c8
#define FLAGS 0x248
#define FIRST_PART 0x2f8
#define CORNERS 0x440
#define PICTURE_PATH 0x480
#define PICTURE_FROM 0x4a8
#define PICTURE_SHOWN 0x4e8
#else
#define PARENT 0xa0
#define NEXT 0xb0
#define PLACE 0xd8           /* of a part: in its parent's size */
#define SIZE 0xe0
#define OPACITY 0xe8
#define PIVOT 0x1a0
#define MOVED 0x1b8
#define TURN 0x1c0           /* degrees, clockwise */
#define FLAGS 0x1c4          /* bit 0: place, size or turn have changed */
#define FIRST_PART 0x2f0
#define CORNERS 0x430        /* of the picture: x and y each 16 bytes, from the top left, clockwise */
#define PICTURE_PATH 0x470
#define PICTURE_FROM 0x498   /* 1 = a file, not the game's archives; the next byte: 0 = loads beside the game */
#define PICTURE_SHOWN 0x4d8
#endif

static int text_is(char *text, const char *other) { /* text: the game's string */
    const char *p = U64(text, 0x20) >= 16 ? PTR(text, 8) : text + 8;
    uint64_t n = U64(text, 0x18), i = 0;
    while (i < n && other[i] && p[i] == other[i]) i++;
    return i == n && !other[i];
}

static int is_name(char *widget, const char *name) {
    char *text = PTR(widget, NAME);
    return text && text_is(text, name);
}

/* A file as the widget's picture. */
static void set_picture(char *widget, const char *file, uint64_t length) {
    Text path; /* filled in here: a ready-made one would hold an address of the build */
    path.unused = path.unused2 = 0;
    path.text = file;
    path.size = path.room = length;
    U8(widget, PICTURE_FROM) = 1;
    U8(widget, PICTURE_FROM + 1) = 0;
    g_set_picture(widget, &path, 1);
}
