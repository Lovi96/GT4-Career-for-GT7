/*
 * GT4 Career: L1 and R1 jump between the categories of the Cafe's list of menu books and of a track's races.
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
 * The race screen of a track works the same way. Its races are rows of EventTable.dmsb, in the order of their
 * categories; the last four bytes, which GT7 leaves 0, carry the category and a hash of the track's logo picture. The
 * scripts may ask for the races of several tracks, so the lists of all tracks are kept, and the logo on the screen tells
 * which one is shown. Its note is the label of a button that GT7 never shows there (Quick Race).
 *
 * The page of a race that endurance_resume.c saves also says, behind its name and suggested PP, whether there is a saved
 * one: its words go into the subtitle of the page's unused Sport Mode header, which moves there.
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
#define IMAGE    0x480
#else
#define LIST     0
#define WIDGET   0
#define STATE    0x240
#define ALIGN    0x3b0          /* of a text: bits 1-4, 1 = in the middle */
#define TEXT_KEY 0x458          /* the name of its words in GT7's text files */
#define IMAGE    0x470          /* of a picture: its file */
#endif
#define NAME     0x28
#define PARENT   (WIDGET + 0xa0)
#define NEXT     (WIDGET + 0xb0)
#define ENABLED  (WIDGET + 0xc0) /* bit 0: without it, the page never lays the widget out or draws it */
#define PLACE    (WIDGET + 0xd8)
#define SIZE     (WIDGET + 0xe0)
#define OPACITY  (WIDGET + 0xe8)
#define CHILDREN (WIDGET + 0x2e0) /* a list: +0x10 its first */
#define PAGE     (WIDGET + 0x78)
#define PACKING  (STATE + (WIDGET ? 0x1c : 0x20)) /* how its page places it: +0x18 alignment, +0x20 margins, +0x28 flags */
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
#define TRACKS 64
#define RACES 40

#pragma GCC visibility push(hidden)
extern int bj_list_key(char *list, void *page, char *event); /* the game's own handler */
extern void g_insert_child(char *children, void *page, char *widget, char *before); /* takes it from its old parent */
extern void g_set_text(char *text, const char *words);
extern int rs_note(const char *title, uint64_t len, char *words); /* endurance_resume.c: length of the words, 0 = not such a race */
extern void g_pack_alignment_y(char *widget, float y); /* 0 = at the top of its page, 1 = at the bottom */

static uint8_t category[2][BOOKS]; /* [archive][place in the list] */
static int32_t books[2];

static struct {
    uint32_t logo; /* 0: free */
    int32_t n;
    uint8_t category[RACES];
} track[TRACKS];
static int32_t last_track;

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

/* after GetUnlockedEventListInLocation: a std::vector of the race's rows, in the order of the list */
void bj_races(char *list) {
    char **row = (char **)PTR(list, 8), **end = (char **)PTR(list, 0x10);
    int n = end - row, k, t = 0;
    if (n <= 0 || n > RACES)
        return;
    uint32_t logo = *(uint32_t *)(row[0] + 0xbc) >> 8;
    if (!logo)
        return;
    while (t < TRACKS - 1 && track[t].logo && track[t].logo != logo)
        t++;
    track[t].logo = logo;
    track[t].n = n;
    for (k = 0; k < n; k++)
        track[t].category[k] = U8(row[k], 0xbc);
    last_track = t;
}

static char *child(char *w, const char *name) {
    for (w = w ? PTR(w, CHILDREN + 0x10) : 0; w && !same(PTR(w, NAME), name);)
        w = PTR(w, NEXT);
    return w;
}

/* the hash of a picture's file name (gt4_halls.py: logo_hash); "/piece/4k/course_logo_posi/wls.img" -> "wls" */
static uint32_t picture(char *image) {
    char *str = image + IMAGE;
    uint64_t len = *(uint64_t *)(str + 0x18);
    const char *s = *(uint64_t *)(str + 0x20) >= 16 ? PTR(str, 8) : str + 8;
    uint32_t h = 0;
    for (uint64_t i = 0; i < len && s[i] != '.'; i++)
        h = s[i] == '/' ? 0x811c9dc5u : (h ^ (uint8_t)s[i]) * 0x01000193u;
    return h & 0x7fffff;
}

/* the categories of a list we know, and how many there are */
static uint8_t *categories(char *w, int *n) {
    char *name = PTR(w, NAME);
    for (int archive = 0; archive < 2; archive++)
        if (same(name, archive ? "ArchiveListBox" : "MenuBookListBox")) {
            *n = books[archive];
            return category[archive];
        }
    if (!same(name, "ListBox") || !(w = PTR(w, PARENT)) || !same(PTR(w, NAME), "EventRace"))
        return 0;
    char *image = child(PTR(w, PARENT), "ImageFace");
    uint32_t logo = image ? picture(image) : 0;
    int t = 0;
    while (t < TRACKS && track[t].logo != logo)
        t++;
    if (!logo || t == TRACKS)
        t = last_track;
    *n = track[t].n;
    return track[t].category;
}

static void show_note(char *to, char *note) {
    g_insert_child(to + CHILDREN, 0, note, 0);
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

/* after a text has got its words, while GT7 sets a page up. The labels of the Archive tab come late enough: the
 * templates and the lists that copy them are done. */
void bj_text(char *w, char *key) {
    int races = same(key, "GWM_CIRCUIT_EXPERIENCE"); /* the button after the unused one */
    if (!races && !same(key, "GTCAFE_LabelArchive"))
        return;
    for (int k = 0; k < 3 + races; k++) /* label, tab, tabs, page; label, button, buttons, menu, page */
        if (!(w = PTR(w, PARENT)))
            return;
    char *note;
    if (races)
        note = child(child(child(child(w, "Menu"), "HBox"), "SingleRace"), "TextFace");
    else
        note = child(child(child(w, "ItemType"), "MenuBookItemTemplate"), "SubTitle_old");
    if (note && same(PTR(w, NAME), races ? "LocationView" : "MenuBookBoxRoot")) {
        show_note(races ? child(w, "Menu") : w, note); /* Menu: the buttons, which GT7 fades out with the track */
        if (races) /* Menu (0,850, 1920x230) places its parts itself: a line of 50, 1023 to 1073 of 1080, under the buttons */
            g_pack_alignment_y(note, 173 / 180.0f);
    }
}

/* GT7 locks (insensitive) a track's page when it is left and unlocks it when a track is opened. The page itself stays
 * where it is, so the note goes away with the lock. */
void bj_lock(char *w, int locked) {
    if (!same(PTR(w, NAME), "LocationView") || !(w = child(child(w, "Menu"), "TextFace")))
        return;
    F32(w, OPACITY) = locked & 1 ? 0 : 1;
}

int bj_key(char *list, void *page, char *event) {
    int key = I32(event, 0x70), dir = key == 0xffdc ? 1 : key == 0xffd7 ? -1 : 0, known;
    uint8_t *cat;
    if (!dir || I32(event, 0x60) || !(cat = categories(list, &known)))
        return bj_list_key(list, page, event);
    int n = I32(list, ITEMS), at = I32(list, FOCUS), to = at;
    int quick = n - known; /* some tracks have a Quick Race card in front of the races */
    if ((!quick || (quick == 1 && cat != category[0] && cat != category[1])) && !U8(event, 0x80)) /* a held key does nothing more */
        while (to + dir >= 0 && to + dir < n) {
            to += dir;
            if (!to || to == n - 1 || to == quick || cat[to - quick] != cat[to - quick - 1])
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

/* after any text of the game has got its words: is it the title on a race's page? */
void bj_title(char *title, char *words) {
    char *w = title, *line = PTR(title, PARENT), *event = line ? PTR(line, PARENT) : 0, text[160];
    if (!same(PTR(w, NAME), "Title"))
        return;
    for (int k = 0; k < 3; k++)
        if (!(w = PTR(w, PARENT)) || !same(PTR(w, NAME), k ? k == 1 ? "Event" : "GTWorld" : "HBox"))
            return;
    char *note = child(line, "SubTitle"), *from;
    if (!note)
        note = child(event, "SubTitle");
    uint64_t len = *(uint64_t *)(words + 0x18);
    int n = rs_note(*(uint64_t *)(words + 0x20) >= 16 ? PTR(words, 8) : words + 8, len, text);
    if (!n) {
        if (note)
            g_set_text(note, "");
        return;
    }
    if (!note && !(note = child(child(child(PTR(w, PARENT), "SportMode"), "Event"), "SubTitle")))
        return;
    /* behind the suggested PP, or a line of its own below, if that would run into "Your Record" (about 9 and 12 px a letter) */
    int fits = n * 9 + (int)len * 12 <= 840;
    char *to = fits ? line : event, *before = fits ? 0 : child(event, "Description");
    if (PTR(note, PARENT) != to && (from = fits ? title : before)) {
        I32(note, ALIGN) = I32(title, ALIGN);
        I32(note, ENABLED) |= 1;
        I32(note, STATE) |= 1 << 30;
        char *rules = PTR(note, PACKING), *pp = child(line, "RecommendedPP");
        if (rules && (from = PTR(from, PACKING))) {
            for (int k = 0x18; k < 0x2a; k++) /* placed like its new neighbour */
                U8(rules, k) = U8(from, k);
            if (fits && pp && (rules = PTR(pp, PACKING))) /* and the PP takes no more room than it needs */
                I32(rules, 0x28) = (I32(rules, 0x28) & ~0x140) | (I32(from, 0x28) & 0x140);
        }
        /* a page that is up already takes it in at once, one that is being set up does so by itself */
        g_insert_child(to + CHILDREN, U8(to, ENABLED) & 0x80 ? PTR(to, PAGE) : 0, note, before);
        if (fits)
            g_pack_alignment_y(note, 0.5f);
    }
    g_set_text(note, text);
}
