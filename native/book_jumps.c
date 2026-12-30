/*
 * GT4 Career: L1 and R1 jump between the categories of the Cafe's list of menu books.
 *
 * Every book's row in Quests.dmsb carries its category in the last four bytes, which GT7 leaves 0 (gt4_halls.py:
 * CATEGORY): 0 for the first books, then B, A, IB, IA and S licence, Special Conditions, Endurance. The page's script
 * fills its list from GetCafeQuests, so the categories are noted there each time: they are always those of the books
 * that are in the list right now, without the finished ones (or only those, in the archive).
 *
 * The keys stop at the first book, the first book of every category that is there, and the last book. A jump is
 * GT7's own cursor movement, with another key and number of steps, so scrolling, sound and focus are the game's.
 *
 * The page has no line for hints. Its hidden box of templates (ItemType) holds a hidden text that nothing uses,
 * SubTitle_old; while GT7 sets the page up, it moves to the page itself, below the two tabs, with our words.
 *
 * Widget: name, parent, next one beside it, first child, place, size, state (bit 30 = visible).
 */
#include <stdint.h>

#ifdef GT7_171
#define LIST     0x10
#define WIDGET   8
#define STATE    0x24c
#define ALIGN    0x464
#define TEXT_KEY 0x548
#else
#define LIST     0
#define WIDGET   0
#define STATE    0x240
#define ALIGN    0x3b0          /* of a text: bits 1-4, 1 = in the middle */
#define TEXT_KEY 0x458          /* the name of its words in GT7's text files */
#endif
#define NAME     0x28
#define PARENT   (WIDGET + 0xa0)
#define NEXT     (WIDGET + 0xb0)
#define ENABLED  (WIDGET + 0xc0) /* bit 0: without it, the page never lays the widget out or draws it */
#define PLACE    (WIDGET + 0xd8)
#define SIZE     (WIDGET + 0xe0)
#define CHILDREN (WIDGET + 0x2e0) /* a list: +0x10 its first */
#define UPRIGHT  (LIST + 0x3d0) /* the list's direction: 0 = left to right */
#define STEP_MIN (LIST + 0x3dc) /* steps of one key press, and while it is held */
#define STEP_MAX (LIST + 0x3e0)
#define ITEMS    (LIST + 0x4bc)
#define FOCUS    (LIST + 0x4c0)

#define F32(p, o) (*(volatile float *)((char *)(p) + (o)))
#define I32(p, o) (*(volatile int32_t *)((char *)(p) + (o)))
#define U8(p, o)  (*(volatile uint8_t *)((char *)(p) + (o)))
#define PTR(p, o) (*(char *volatile *)((char *)(p) + (o)))
#define BOOKS 256

#pragma GCC visibility push(hidden)
extern int bj_list_key(char *list, void *page, char *event); /* the game's own handler */
extern void g_insert_child(char *children, void *page, char *widget, char *before); /* takes it from its old parent */
extern void g_set_text(char *text, const char *words);

static uint8_t category[2][BOOKS]; /* [archive][place in the list] */
static int32_t books[2];

/* after GetCafeQuests: a std::map of quests, in the order of the list */
void bj_quests(char *map, int archive, int collections, int championships) {
    if (collections & 1 || championships & 1)
        return; /* other pages' lists */
    uint8_t *to = category[archive & 1];
    char *head = PTR(map, 8), *n = PTR(head, 0);
    int k = 0;
    for (; n != head && k < BOOKS; k++) {
        char *row = PTR(n, 0x50); /* the quest's row */
        to[k] = row ? U8(row, 0x7c) : 0;
        char *m = PTR(n, 0x10); /* the next node */
        if (!U8(m, 0x19)) {
            while (!U8(PTR(m, 0), 0x19))
                m = PTR(m, 0);
        } else {
            while (m = PTR(n, 8), !U8(m, 0x19) && n == PTR(m, 0x10))
                n = m;
        }
        n = m;
    }
    books[archive & 1] = k;
}

/* a string of the game: characters at +8, or a pointer to them if there is room for 16 or more (+0x20); length +0x18 */
static int same(char *str, const char *want) {
    if (!str)
        return 0;
    uint64_t len = *(uint64_t *)(str + 0x18), i = 0;
    const char *s = *(uint64_t *)(str + 0x20) >= 16 ? PTR(str, 8) : str + 8;
    while (i < len && want[i] && s[i] == want[i])
        i++;
    return i == len && !want[i];
}

static int which_list(char *w) {
    return same(PTR(w, NAME), "MenuBookListBox") ? 0 : same(PTR(w, NAME), "ArchiveListBox") ? 1 : -1;
}

static char *child(char *w, const char *name) {
    for (w = w ? PTR(w, CHILDREN + 0x10) : 0; w && !same(PTR(w, NAME), name);)
        w = PTR(w, NEXT);
    return w;
}

/* after a text has got its words, while GT7 sets a page up. The labels of the Archive tab come late enough: the
 * templates and the lists that copy them are done. */
void bj_text(char *w, char *key) {
    if (*(uint64_t *)(key + 0x18) != 19 || !same(key, "GTCAFE_LabelArchive"))
        return;
    for (int k = 0; k < 3; k++) /* label, tab, tabs, page */
        if (!(w = PTR(w, PARENT)))
            return;
    char *note = child(child(child(w, "ItemType"), "MenuBookItemTemplate"), "SubTitle_old");
    if (!same(PTR(w, NAME), "MenuBookBoxRoot") || !note)
        return;
    g_insert_child(w + CHILDREN, 0, note, 0);
    char *own = note + TEXT_KEY;
    *(*(uint64_t *)(own + 0x20) >= 16 ? PTR(own, 8) : own + 8) = 0;
    *(uint64_t *)(own + 0x18) = 0; /* or GT7 would put its own words back */
    g_set_text(note, "L1 Previous category      R1 Next category");
    F32(note, PLACE) = 510; /* of 1920 x 1080 */
    F32(note, PLACE + 4) = 1028;
    F32(note, SIZE) = 900;
    F32(note, SIZE + 4) = 40;
    I32(note, ALIGN) = (I32(note, ALIGN) & ~0x1e) | 0x22;
    I32(note, ENABLED) |= 1; /* GT7's layout switches the unused text off, besides hiding it */
    I32(note, STATE) |= 1 << 30;
}

int bj_key(char *list, void *page, char *event) {
    int key = I32(event, 0x70), dir = key == 0xffdc ? 1 : key == 0xffd7 ? -1 : 0, which;
    if (!dir || I32(event, 0x60) || (which = which_list(list)) < 0)
        return bj_list_key(list, page, event);
    int n = I32(list, ITEMS), at = I32(list, FOCUS), to = at;
    if (n == books[which] && !U8(event, 0x80)) /* a held key does nothing more */
        while (to + dir >= 0 && to + dir < n) {
            to += dir;
            if (!to || to == n - 1 || category[which][to] != category[which][to - 1])
                break;
        }
    if (to == at)
        return 2; /* handled */
    int least = I32(list, STEP_MIN), most = I32(list, STEP_MAX), pad = I32(event, 0x74);
    I32(list, STEP_MIN) = I32(list, STEP_MAX) = (to - at) * dir;
    I32(event, 0x74) = 0;
    I32(event, 0x70) = (I32(list, UPRIGHT) ? 0xff53 : 0xff52) + dir;
    int done = bj_list_key(list, page, event);
    I32(event, 0x70) = key;
    I32(event, 0x74) = pad;
    I32(list, STEP_MIN) = least;
    I32(list, STEP_MAX) = most;
    return done;
}
