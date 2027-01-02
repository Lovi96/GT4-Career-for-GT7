/*
 * GT4 Career: the series that were championships in GT4, driven as championships.
 *
 * GT7 has championships of its own: a project of its scripts ("championship") drives the events of one event folder in turn,
 * with points and a final ranking, and keeps the one that is under way in its save. Ours use it with a folder of their
 * own each (FOLDER + number), which exists only here. Every race of such a series stays a single race too; its page gets
 * a second button, made from one that GT7 never shows (EntryForDebug), and says how the championship stands.
 *
 * The button. GT7's function behind it (entryDebug) was for testing: once its script is loaded, its instructions are replaced. They
 * now do what the normal Start button does, between two calls of GetHotEvent(id) with ids of ours (ASK + 1, ASK + 2).
 * In between, the function that starts a track's race starts the project "championship" in the place of the single
 * race, after GT7's own checks of the car, and after GetHotEvent(ASK + 3), which sets the championship up.
 *
 * The progress is kept after every round in gt4_championships.bin, so a championship can be left at any time and goes on
 * with the next round, or the one that was left, from the page of any of its races. The long rounds (1000 Miles!, Formula GT) are also
 * saved on every lap, by endurance_resume.c, and go on from there.
 *
 * GT7's own ten championships have no place in the career: their list in World Circuits stays empty and is hidden (no_list).
 */
#include <stdint.h>

#define U8(p, o)  (*(volatile uint8_t *)((char *)(p) + (o)))
#define I16(p, o) (*(volatile int16_t *)((char *)(p) + (o)))
#define I32(p, o) (*(volatile int32_t *)((char *)(p) + (o)))
#define U32(p, o) (*(volatile uint32_t *)((char *)(p) + (o)))
#define I64(p, o) (*(volatile int64_t *)((char *)(p) + (o)))
#define PTR(p, o) (*(char *volatile *)((char *)(p) + (o)))

#define FOLDER 900000       /* of our first championship; the record of its result has the same number */
#define NUMBER 100          /* and its number for the books: b.GetChampionshipResult(100) */
#define ASK    0x47543400
#define MAGIC  0x43345447u  /* "GT4C" */
#define ROUNDS 10
#define SLOTS  16           /* cars; the player is the last one */
#define WORLD_RACE   6      /* game modes */
#define CHAMPIONSHIP 7

typedef struct { int32_t rank, points; } Result;                    /* of a round; rank 0 = first */
typedef struct { void *allocator; char *begin, *end, *room; } List; /* a std::vector */
typedef struct { uint32_t key, bonus; uint16_t first, count; } Series;
typedef struct {
    uint32_t key, day, car;     /* the series (0: none), the calendar day and car (hash of its label) of the last round */
    uint8_t next, cars, unused[2];
    struct { int8_t rank; uint8_t points; } result[ROUNDS][SLOTS];
} Progress;

#pragma GCC visibility push(hidden)
extern const Series   ch_series[CH_SERIES];
extern const int32_t  ch_events[CH_RACES];
extern const uint32_t ch_titles[CH_RACES];   /* FNV-1a of the names on their pages, without the licence */
extern const uint16_t ch_track_at[CH_RACES]; /* their tracks' names, in */
extern const char     ch_tracks[];

extern char *g_user(void);                                 /* the championship part of the save: */
extern _Bool g_playing(char *user);
extern void  g_set_playing(char *user, _Bool on);
extern void  g_set_round(char *user, int32_t round);
extern int32_t g_folder(char *user);
extern void  g_rankings(List *out, char *user, int32_t round);
extern void  g_set_rankings(List *of, int32_t round);      /* copies them */
extern _Bool g_enter(int32_t folder);
extern int32_t g_proceed(void *gp, Result *player);        /* after a round: the next one, or -1 and the player's final result */
extern char *g_records(void);
extern _Bool g_record(char *records, char *out, int32_t id);
extern void  g_add_record(char *records, int32_t id, int32_t folder, int32_t, int32_t, int32_t);
extern _Bool g_set_record(char *records, uint64_t id, uint8_t rank, uint8_t type, int64_t time, int64_t value, int32_t has_value);
extern void  g_push(List *list, const int32_t *value);
extern void *g_instruction(uint64_t size, uint64_t align);
extern char *g_symbol(const char *name, uint64_t len);
extern int32_t g_symbol_index(char *code, List *path);
extern void  g_free(void *p);
extern int   g_open(const char *path, int flags, int mode);
extern int   g_close(int fd);
extern int   g_rename(const char *from, const char *to);
extern int   g_read_all(int fd, void *buf, uint64_t len);
extern int   g_write_all(int fd, const void *buf, uint64_t len);
extern uint32_t GAME_DAY;

/* endurance_resume.c */
extern uint32_t rs_title(const char *title, uint64_t len); /* its hash, without licence and "(Sophy)" */
extern char *rs_put(char *to, const char *words, int64_t n);
extern char *rs_put_number(char *to, int32_t n);
extern char *rs_put_car(char *to, uint32_t label);
extern char *rs_put_laps(char *to, int32_t left);
extern int32_t rs_left(uint32_t title, uint32_t round, uint32_t *car); /* laps left of a saved round and its car, < 1 = none */

static const char PATH[] = "/data/gt7offline/gt4_championships.bin";
static const char TMP[] = "/data/gt7offline/gt4_championships.tmp";

static Progress progress[CH_SERIES];
static _Bool    loaded;
static int32_t  page;     /* the series of the race whose page is open, + 1 */
static int32_t  started;  /* the championship that was started or continued since GT7 was opened, + 1 */
static _Bool    ended;    /* the screens after its last round are up */
static uint32_t car;      /* the player's, in the race that is under way */
static struct { int32_t stack; int16_t sort; _Bool set; } grid[CH_RACES]; /* how the grid of a single race is made */

#ifdef TRACE /* for test builds (build_endurance_resume.py --trace): what was called with what, in a file next to the progress */
static void trace(const char *what, int64_t a, int64_t b) {
    static char text[16384];
    static int32_t n;
    char *to = text + n;
    if (n > 16300) return;
    to = rs_put(to, what, 40);
    *to++ = ' ';
    if (a < 0) *to++ = '-';
    to = rs_put_number(to, (int32_t)(a < 0 ? -a : a));
    *to++ = ' ';
    if (b < 0) *to++ = '-';
    to = rs_put_number(to, (int32_t)(b < 0 ? -b : b));
    *to++ = '\n';
    n = (int32_t)(to - text);
    int fd = g_open("/data/gt7offline/gt4_trace.txt", 0x601, 0777);
    if (fd < 0) return;
    g_write_all(fd, text, n);
    g_close(fd);
}
void ch_trace(const char *what, int64_t a, int64_t b) { trace(what, a, b); }
#else
#define trace(what, a, b) ((void)0)
#endif

/* ---------------------------------------------------------------------------------------------------- the progress */

static void load(void) {
    uint32_t head[2];
    static Progress one;
    if (loaded) return;
    loaded = 1;
    int fd = g_open(PATH, 0, 0);
    if (fd < 0) return;
    if (g_read_all(fd, head, sizeof head) >= 0 && head[0] == MAGIC && head[1] % sizeof one == 0 && head[1] <= 64 * sizeof one)
        for (uint32_t n = head[1] / sizeof one; n && g_read_all(fd, &one, sizeof one) >= 0; n--)
            for (int32_t k = 0; one.key && k < CH_SERIES; k++)
                if (ch_series[k].key == one.key && one.next && one.next < ch_series[k].count && one.cars > 1 && one.cars <= SLOTS)
                    progress[k] = one;
    g_close(fd);
}

static void save(void) {
    static const uint32_t head[2] = {MAGIC, sizeof progress};
    int fd = g_open(TMP, 0x601, 0777);
    if (fd < 0) return;
    int bad = g_write_all(fd, head, sizeof head) < 0 || g_write_all(fd, progress, sizeof progress) < 0;
    g_close(fd);
    if (!bad) g_rename(TMP, PATH);
}

/* the progress of a championship that is under way, 0 if there is none (one from a later day belongs to another career) */
static Progress *progress_of(int32_t k) {
    load();
    Progress *p = &progress[k];
    return p->key && p->day <= GAME_DAY ? p : 0;
}

static int32_t points_of(const Progress *p, int32_t slot) {
    int32_t sum = 0;
    for (int32_t r = 0; r < p->next; r++) sum += p->result[r][slot].points;
    return sum;
}

/* ---------------------------------------------------------------------------------------------- GT7's championship */

static int32_t ours(int32_t folder) { return folder >= FOLDER && folder < FOLDER + CH_SERIES ? folder - FOLDER + 1 : 0; }

/* the championship of ours that is being driven, + 1 */
int32_t ch_driving(void) {
    if (!started) return 0;
    char *user = g_user();
    return g_playing(user) && ours(g_folder(user)) == started ? started : 0;
}

/* GT7 goes straight on with a championship that its save has as under way, such as after GT7 was closed in the middle of it. Ours
   go on from our own file, from the button */
_Bool ch_playing(char *user) {
    if (!g_playing(user)) return 0;
    int32_t k = ours(g_folder(user));
    trace("playing", k, started);
    if (!k || k == started) return 1;
    g_set_playing(user, 0);
    return 0;
}

void ch_set_playing(char *user, _Bool on) {
    trace("set_playing", on, started);
    if (!on) started = 0;
    g_set_playing(user, on);
}

/* the events of a folder of ours: is it one? */
_Bool ch_rounds(List *out, int32_t folder) {
    int32_t k = ours(folder);
    trace("rounds", folder, k);
    if (!k) return 0;
    out->begin = out->end = out->room = 0;
    for (int32_t i = 0; i < ch_series[k - 1].count; i++) g_push(out, &ch_events[ch_series[k - 1].first + i]);
    return 1;
}

/* what a final place pays, -1 = not ours */
int32_t ch_prize(int32_t rank) {
    int32_t k = ours(g_folder(g_user()));
    return !k ? -1 : rank ? 0 : (int32_t)ch_series[k - 1].bonus;
}

/* the folder of a championship's number, 0 = not ours */
int32_t ch_number(int32_t n) { return n >= NUMBER && n < NUMBER + CH_SERIES ? FOLDER + n - NUMBER : 0; }

/* an event is looked up: what makes it a round or a single race. GT7 keeps the event, so this is set both ways. In a championship
   the cars keep their places in the list, because the points go by them; GT7's own do the same */
void ch_event(char *gp, int32_t id) {
    int32_t i = 0;
    while (i < CH_RACES && ch_events[i] != id) i++;
    char *event = PTR(gp, 0x18), *list = PTR(gp, 0xa8);
    if (i == CH_RACES || !event || !list) return;
    int32_t k = ch_driving();
    if (k && i >= ch_series[k - 1].first && i < ch_series[k - 1].first + ch_series[k - 1].count) {
        if (!grid[i].set) {
            grid[i].stack = I32(list, 0xf44);
            grid[i].sort = I16(list, 0xf5c);
            grid[i].set = 1;
        }
        I32(event, 0) = CHAMPIONSHIP;
        I32(list, 0xf44) = 0;
        I16(list, 0xf5c) = 0;
    } else if (grid[i].set) {
        I32(event, 0) = WORLD_RACE;
        I32(list, 0xf44) = grid[i].stack;
        I16(list, 0xf5c) = grid[i].sort;
        grid[i].set = 0;
    }
}

void ch_car(uint32_t label) { car = label; }

/* a round is over */
int32_t ch_proceed(void *gp, Result *player) {
    int32_t next = g_proceed(gp, player), k = ch_driving(), id = FOLDER + k - 1;
    trace("proceed", next, k);
    if (!k) return next;
    load();
    Progress *p = &progress[k - 1];
    if (next > 0 && next < ROUNDS) {
        List list = {0, 0, 0, 0};
        if (p->key != ch_series[k - 1].key || p->next != next - 1) { /* the first round, or a file that went missing */
            p->key = ch_series[k - 1].key;
            p->next = 0;
        }
        for (int32_t r = p->next; r < next; r++) {
            g_rankings(&list, g_user(), r);
            Result *of = (Result *)list.begin;
            int32_t n = (int32_t)((list.end - list.begin) / 8);
            p->cars = (uint8_t)(n < SLOTS ? n : SLOTS);
            for (int32_t s = 0; s < SLOTS; s++) {
                p->result[r][s].rank = s < n ? (int8_t)of[s].rank : 0;
                p->result[r][s].points = s < n ? (uint8_t)of[s].points : 0;
            }
            if (list.begin) g_free(list.begin);
        }
        p->next = (uint8_t)next;
        p->day = GAME_DAY;
        p->car = car;
    } else {
        char record[0x40] __attribute__((aligned(16))), *records = g_records();
        U8(record, 0x16) = 0xff;
        if (!g_record(records, record, id)) g_add_record(records, id, id, 0, 0, 0);
        int8_t best = (int8_t)U8(record, 0x16);
        if (best < 0 || player->rank < best) g_set_record(records, (uint64_t)id, (uint8_t)player->rank, 0, 0, 0, 0);
        p->key = 0;
        ended = 1;
    }
    save();
    return next;
}

void ch_over(void) { ended = 0; }

static void begin(int32_t k) {
    Progress *p = progress_of(k);
    trace("begin", k, p ? p->next : -1);
    g_enter(FOLDER + k);
    for (int32_t r = 0; p && r < p->next; r++) {
        Result of[SLOTS];
        List list = {0, (char *)of, (char *)(of + p->cars), (char *)(of + p->cars)};
        for (int32_t s = 0; s < p->cars; s++) {
            of[s].rank = p->result[r][s].rank;
            of[s].points = p->result[r][s].points;
        }
        g_set_rankings(&list, r);
    }
    if (p) g_set_round(g_user(), p->next);
    started = k + 1;
    ended = 0;
}

/* ------------------------------------------------------------------------------------------------------- the button */

/* instructions of GT7's scripts: what to do and the line, an argument, and where a variable is kept */
enum { CALL = 0x06, INT = 0x0c, STRING = 0x1d, ATTR = 0x25, VAR = 0x26, RETURN = 0x37, VOID = 0x38 };
typedef struct { uint32_t op; int32_t arg; int64_t place; } Instruction;
#define CODE(code)   ((Instruction **)PTR(code, 0xe0))
#define LENGTH(code) ((PTR(code, 0xe8) - PTR(code, 0xe0)) / 8)
#define START  236  /* instructions of the function that starts a track's race, */
#define FIRST  22   /* from which one on it does something else, */
#define OTHERS 14   /* and how many */

static char *start_code;
static Instruction *own[OTHERS], ask_begin, two;
static struct { uint64_t op, allocator; char chars[16]; uint64_t len, room; } project;
static _Bool swapped;

static _Bool is(char *code, int32_t i, uint32_t op, const char *name) {
    Instruction *at = CODE(code)[i];
    if ((at->op & 0xff) != op) return 0;
    if (!name) return 1;
    uint64_t len = 0;
    while (name[len]) len++;
    char *path = PTR(code, 0xc0) + 0x20 * (int64_t)at->arg, *last = PTR(path, 0x10);
    return last > PTR(path, 8) && PTR(last, -8) == g_symbol(name, len);
}

static _Bool can_start(char *code) {
    return code && LENGTH(code) == START && is(code, 177, ATTR, "ChampionshipCtrl") && is(code, 178, CALL, 0) && is(code, 179, ATTR, "GetHotEvent")
        && is(code, 176, VAR, "ctrl") && is(code, 183, CALL, 0) && is(code, 220, VAR, "SequenceUtil::startProject") && is(code, 221, VAR, "renderContext")
        && is(code, 222, STRING, 0) && is(code, 231, CALL, 0) && is(code, 234, VOID, 0) && is(code, 235, RETURN, 0);
}

static void swap(_Bool on) {
    static const uint8_t from[OTHERS] = {176, 177, 178, 179, 0, 183, 233, 220, 221, 0, 231, 233, 234, 235};
    static const char name[] = "championship";
    if (on == swapped || (on && !can_start(start_code))) return;
    trace("swap", on, 0);
    Instruction **code = CODE(start_code);
    swapped = on;
    if (!on) {
        for (int k = 0; k < OTHERS; k++) code[FIRST + k] = own[k];
        return;
    }
    two = *code[231];
    two.arg = 2;
    ask_begin = (Instruction){INT | (code[222]->op & ~0xffu), ASK + 3, 0};
    project.op = *(uint64_t *)code[222];
    project.allocator = ((uint64_t *)code[222])[1];
    for (uint32_t k = 0; k < sizeof name; k++) project.chars[k] = name[k];
    project.len = sizeof name - 1;
    project.room = 15;
    for (int k = 0; k < OTHERS; k++) {
        own[k] = code[FIRST + k];
        code[FIRST + k] = k == 4 ? &ask_begin : k == 9 ? (Instruction *)&project : k == 10 ? &two : code[from[k]];
    }
}

static Instruction *instruction(uint32_t op, int32_t arg, int64_t place) {
    Instruction *i = g_instruction(sizeof *i, 8);
    i->op = op;
    i->arg = arg;
    i->place = place;
    return i;
}

/* a name as the scripts keep it: once for something of an object, twice (its parts and the whole) for a function or class. A
   function's name kept only once would be a new variable with nothing in it, and calling that does nothing */
static int32_t symbol(char *code, const char *name, uint64_t len, int32_t times) {
    char *s[] = {g_symbol(name, len), g_symbol(name, len)};
    List path = {0, (char *)s, (char *)(s + times), (char *)(s + times)};
    return g_symbol_index(code, &path);
}

/* GTGameSystem::WorldMap::MHotEventsBehavior, a class of the game itself: its parts and the whole */
static int32_t hot_events(char *code) {
    char *s[] = {g_symbol("GTGameSystem", 12), g_symbol("WorldMap", 8), g_symbol("MHotEventsBehavior", 18),
                 g_symbol("GTGameSystem::WorldMap::MHotEventsBehavior", 42)};
    List path = {0, (char *)s, (char *)(s + 4), (char *)(s + 4)};
    return g_symbol_index(code, &path);
}

static _Bool from_file(char *code, const char *file, uint64_t len) {
    char *s = code + 0x60;
    uint64_t has = (uint64_t)I64(s, 0x18), i = 0;
    const char *chars = (uint64_t)I64(s, 0x20) >= 16 ? PTR(s, 8) : s + 8;
    if (has < len) return 0;
    while (i < len && chars[has - len + i] == file[i]) i++;
    return i == len;
}

#define FILE_IS(code, name) from_file(code, name, sizeof name - 1)

/* the function that fills World Circuits' list of GT7's own championships: it skips each of them, and hides the box around the list
   and the tab above it (w.parent.visible = w.parent.parent.Championship_Title.visible = 0 > list.size) before GT7 makes both
   insensitive, as while none is open yet. What chose the first one to show makes room for that */
static void no_list(char *code) {
    static const uint8_t from[] = {124, 125, 126, 97, 133, 134, 135, 136, 124, 125, 126, 97, 133, 134, 134, 134, 135, 136};
    Instruction **at = CODE(code);
    at[80] = at[87]; /* forget whether it is open */
    at[81] = at[82]; /* the next one */
    for (int k = sizeof from; k--;) at[94 + k] = at[from[k]];
    at[109] = instruction(at[99]->op, symbol(code, "Championship_Title", 18, 1), at[99]->place);
    at[100] = at[110] = instruction(at[100]->op, symbol(code, "visible", 7, 1), at[100]->place);
}

/* a function of GT7's scripts has been loaded */
void ch_code(char *code) {
    int64_t n = LENGTH(code);
#ifdef TRACE /* where entryDefaultMode returns from: each of its ends gives its own number back */
    if (n == 333 && FILE_IS(code, "PreQuickEvents/PreQuickRootEvent.swift") && is(code, 158, VAR, "ctrl") && is(code, 159, ATTR, "IsDebugEnable")) {
        Instruction **at = CODE(code); /* GT7's own button that lets its AI drive the player's car */
        at[158] = at[159] = at[165];
        at[160] = at[22];
        trace("before the race", 0, 0);
    }
    if (n == 153 && FILE_IS(code, "events/EventDetailRootEvent.swift")) {
        Instruction **at = CODE(code);
        for (int i = 0; i + 1 < n; i++)
            if (at[i]->op % 256 == VOID && at[i + 1]->op % 256 == RETURN) at[i] = instruction(INT | (at[i]->op & ~0xffu), ASK + 1000 + i, 0);
        trace("default mode function", 0, 0);
    }
#endif
    if (n == START && FILE_IS(code, "worldcircuit/event.swift") && (trace("start function", can_start(code), 0), 1) && can_start(code)) {
        swapped = 0;
        start_code = code;
    }
    if (n == 139 && is(code, 77, ATTR, "IsChampionshipUnlockedByFolderID"))
        no_list(code);
    if (n != 138 || !FILE_IS(code, "events/EventDetailRootEvent.swift") || !is(code, 20, VAR, "ctrl") || !is(code, 21, ATTR, "GetParam")
        || !is(code, 22, CALL, 0) || !is(code, 23, CALL, 0) || !is(code, 37, VAR, "getEntryCar") || !is(code, 38, VAR, "renderContext")
        || !is(code, 80, VAR, "GTGameSystem::Race::MSportBehavior")
        || !is(code, 136, VOID, 0) || !is(code, 137, RETURN, 0))
        return;
    int32_t control = hot_events(code), event = symbol(code, "GetHotEvent", 11, 1), entry = symbol(code, "entryDefaultMode", 16, 2);
    Instruction **at = CODE(code), behavior = *at[80], context = *at[38], leave = *at[136], end = *at[137], *pop = at[135];
    Instruction entry_car = *at[37];
    uint32_t line = context.op & ~0xffu;
    trace("entry function", 0, 0);
    at += 19;
    for (int k = 1; k <= 2; k++) {
        *at++ = instruction(VAR | line, control, behavior.place);
        *at++ = instruction(CALL | line, 0, 0);
        *at++ = instruction(ATTR | line, event, 0);
        *at++ = instruction(INT | line, ASK + k, 0);
        *at++ = instruction(CALL | line, 1, 0);
        *at++ = pop;
        if (k == 2) break;
#ifdef TRACE
        *at++ = instruction(VAR | line, control, behavior.place);
        *at++ = instruction(CALL | line, 0, 0);
        *at++ = instruction(ATTR | line, event, 0);
#endif
        *at++ = instruction(VAR | line, entry, entry_car.place);
        *at++ = instruction(context.op, context.arg, context.place);
        *at++ = instruction(CALL | line, 1, 0);
#ifdef TRACE
        *at++ = instruction(CALL | line, 1, 0);
#endif
        *at++ = pop;
    }
    *at++ = instruction(leave.op, leave.arg, leave.place);
    *at = instruction(end.op, end.arg, end.place);
}

/* GetHotEvent(id) from our own instructions: the id to go on with */
int32_t ch_ask(int32_t id) {
    int32_t what = id - ASK;
    if (what < 1 || what > 3) {
        if (what >= 1000 && what < 2000) trace("entryDefaultMode ended at", what - 1000, 0);
        return id;
    }
    trace("ask", what, page);
    if (what == 3) {
        if (page) begin(page - 1);
    } else {
        swap(what == 1 && page);
    }
    return 0;
}

/* ----------------------------------------------------------------------------------------------- the race's page */

/* What the page of a race with this title says about its championship, and what the button says. 0: no race of ours. */
int ch_note(const char *title, uint64_t len, char *words, const char **button) {
    uint32_t h = rs_title(title, len), i = 0;
    int32_t k = 0;
    char *start = words;
    if (swapped) swap(0);
    while (i < CH_RACES && ch_titles[i] != h) i++;
    page = 0;
    if (i == CH_RACES) return 0;
    while (i >= (uint32_t)ch_series[k].first + ch_series[k].count) k++;
    page = k + 1;
    Progress *p = progress_of(k);
    int32_t round = ch_series[k].first + (p ? p->next : 0);
    uint32_t driver = p ? p->car : 0;
    int32_t left = rs_left(ch_titles[round], ROUND, &driver); /* the round that was left in the middle */
    if (!p && left < 1) {
        *button = "Start Championship";
        words = rs_put(words, "Championship not started yet.", 99);
    } else {
        *button = "Continue Championship";
        words = rs_put(words, "Championship in progress: ", 99);
        char *to = rs_put_car(words, driver);
        if (p) {
            int32_t place = 1, points = points_of(p, p->cars - 1), ten, one;
            for (int32_t s = 0; s < p->cars - 1; s++) place += points_of(p, s) > points;
            if (to != words) words = rs_put(to, ", ", 2);
            words = rs_put_number(words, place);
            ten = place / 10 % 10;
            one = place % 10;
            words = rs_put(words, ten == 1 || !one || one > 3 ? "th" : one == 1 ? "st" : one == 2 ? "nd" : "rd", 2);
            words = rs_put(words, " place with ", 99);
            words = rs_put_number(words, points);
            to = rs_put(words, points == 1 ? " point" : " points", 99);
        }
        words = rs_put(to, left > 0 ? ".\r\nRace under way: " : ".\r\nNext race: ", 99);
        words = rs_put_number(words, round - ch_series[k].first + 1);
        words = rs_put(words, " of ", 99);
        words = rs_put_number(words, ch_series[k].count);
        words = rs_put(words, ", ", 99);
        words = rs_put(words, ch_tracks + ch_track_at[round], 99);
        if (left > 0) words = rs_put_laps(rs_put(words, ", ", 2), left);
        words = rs_put(words, ".", 99);
    }
    *words = 0;
    return (int)(words - start);
}

/* ------------------------------------------------------------------------------------------------------- its texts */

typedef struct { int32_t count; uint32_t size; const char *text; } Text; /* size: with the NUL */

/* A text of the mod is on its way to the screen. 5, a text, NUL, another one, NUL: the second is for our championships. And while
   one of them is being driven, the name of its race loses its number: GT7 writes "Race 1" behind it. The name can come twice, for
   RyGT's Sophy AI cars (sophy_labels_173.S), after a 2 or 3. */
void ch_text(Text *t) {
    static char room[4][256];
    static uint32_t turn;
    const char *from = t->text;
    if (*from == 5) {
        const char *second = ++from;
        while (*second++) {}
        t->text = from = ch_driving() ? second : from;
        while (*from++) {}
        t->size = (uint32_t)(from - t->text);
        return;
    }
    if (!ch_driving() && !ended) return;
    int twice = *from == 2 || *from == 3;
    uint64_t len = 0, i = 0;
    while (from[twice + len]) len++;
    uint32_t h = len ? rs_title(from + twice, len) : 0;
    while (i < CH_RACES && ch_titles[i] != h) i++;
    if (i == CH_RACES || len > 100) return;
    char *to = room[turn++ % 4], *start = to;
    if (twice) *to++ = *from++;
    for (int k = 0; k <= twice; k++) {
        char *space = 0; /* in front of the number */
        for (; *from; *to++ = *from++) {
            if (from[0] == ' ' && from[1] >= '0' && from[1] <= '9' && to - start < 240) space = to;
            if (to - start >= 250) return;
        }
        from++;
        *to = 0;
        if (space) {
            char *rest = space + 1;
            while (*rest >= '0' && *rest <= '9') rest++;
            if (!*rest || *rest == ' ') {
                while ((*space++ = *rest++)) {}
                to = space - 1;
            }
        }
        to++;
    }
    t->text = start;
    t->size = (uint32_t)(to - start);
}
