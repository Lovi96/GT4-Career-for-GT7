/*
 * GT4 Career: GT4's music in GT7's menus and races (1.73 and 1.71), from the player's own files.
 *
 * The converter (convert.py, native/converter) has made GT4's tunes into files of the same format as GT7's songs, and
 * a table that says which song of GT7 becomes which of them: /APP_DATA/gt4_music.bin. Without the table, and for every
 * song that is not in it, all here does nothing: GT7's own music plays.
 *
 * GT7 streams a song from a file in its archives through one function. What that has read is replaced here by the same
 * place of the tune. The tune's loop, or its length, goes into the song's description when the game loads that; its
 * name and artist, for the label the game shows, when the game reads its list of songs.
 */
#include <stdint.h>

#define U32(p, o) (*(volatile uint32_t *)((char *)(p) + (o)))

typedef struct { /* what the reader of sound files is to do */
    uint32_t unused, type;
    struct { const char *name; } *file;
    int64_t offset;
    uint32_t size, unused2;
    char *buffer;
} FileEvent;
typedef struct { uint64_t unused[2]; char *description; } Sound;
typedef struct { uint64_t number, id[5], title[5], artist[5]; } Record; /* of the list of songs; three strings */
typedef struct { /* a song as the Showcase lists it */
    uint64_t number;
    const char *id, *file, *title, *artist, *genre;
    uint32_t milliseconds, flags;
} Listed;
typedef struct { uint64_t unused; Listed *begin, *end, *room; } List;
typedef struct { uint64_t unused; union { char here[16]; const char *far; }; uint64_t length, room; } Text;
typedef struct { /* songs that belong together, such as those of a menu, and the order they play in: numbers from 0 */
    Text name;
    struct { uint64_t unused; Text *begin, *end, *room; } songs;
    uint64_t unused[11];
    struct { uint64_t unused; int32_t *begin, *end, *room; } order;
} Group;
typedef struct { uint32_t mark, version; uint64_t songs[4]; struct { uint64_t unused; Group *begin, *end, *room; } groups; } Library;
_Static_assert(sizeof(Text) == 0x28 && sizeof(Group) == 0xc0 && __builtin_offsetof(Group, order) == 0xa0 &&
               __builtin_offsetof(Library, groups.begin) == 0x30, "as in the game");
_Static_assert(sizeof(Listed) == 0x38 && __builtin_offsetof(Listed, milliseconds) == 0x30, "as in the game");
_Static_assert(__builtin_offsetof(FileEvent, buffer) == 0x20 && __builtin_offsetof(Record, artist) == 0x58, "as in the game");

#pragma GCC visibility push(hidden) /* everything is in our own section: no address tables */
extern int64_t g_read_sound(void *context, FileEvent *event, void *c, void *d);
extern int64_t g_load_sound(Sound *sound, void *b, void *c, void *d);
extern int64_t g_read_record(Record *record, const char **at, uint32_t version, void *d);
extern int64_t g_load_library(Library *library, const char *file, void *c, void *d);
extern List   *g_list_songs(List *list, void *library, uint32_t scene, void *d);
extern void   *g_set_text(void *string, const char *text, uint64_t length);
extern int32_t g_open(const char *path, int32_t flags, uint32_t mode);
extern int32_t g_close(int32_t fd);
extern int64_t g_pread(int32_t fd, void *to, uint64_t size, int64_t offset);
extern int32_t g_usleep(uint32_t microseconds);
#pragma GCC visibility pop

#define READ 0x29000200
#define SONGS 240
#define TUNES 200 /* the most that converter/main.cpp numbers */
/* What the game calls /APP_DATA is a name of its own; for the system's functions, used here, it is this folder. */
#define APP_DATA "/download0/APP_DATA"
#define FOLDER APP_DATA "/gt4_music/"

typedef struct { /* converter/main.cpp: Entry */
    char song[48], file[48];
    uint32_t song_bytes, format, file_bytes, loop_start, loop_end, samples, bytes, tune, milliseconds, room;
    char title[72], artist[72], genre[24];
    uint32_t unused[2];
} Entry;
_Static_assert(sizeof(Entry) == 312, "as in the file");

static struct { uint32_t mark, version, count, size; } head;
static Entry songs[SONGS];
static volatile int state; /* 0: the table is not read yet, 1: someone reads it, 2: read */
static uint32_t count;

static int same(const char *a, const char *b) {
    while (*a && *a == *b) a++, b++;
    return *a == *b;
}

static uint64_t length(const char *s) {
    uint64_t n = 0;
    while (s[n]) n++;
    return n;
}

static int open_file(const Entry *e) {
    char path[sizeof(FOLDER) + sizeof(e->file)], *to = path;
    for (const char *s = FOLDER; *s;) *to++ = *s++;
    for (const char *s = e->file; *s;) *to++ = *s++;
    *to = 0;
    return g_open(path, 0, 0);
}

/* All of it, or nothing. */
static int read_at(int fd, char *to, uint64_t size, int64_t offset) {
    while (size) {
        int64_t n = g_pread(fd, to, size, offset);
        if (n <= 0 || (uint64_t)n > size) return 0;
        to += n, offset += n, size -= (uint64_t)n;
    }
    return 1;
}

static void read_table(void) {
    int fd = g_open(APP_DATA "/gt4_music.bin", 0, 0);
    if (fd < 0) return;
    uint32_t good = 0;
    if (read_at(fd, (char *)&head, sizeof(head), 0) && head.mark == 0x4d345447 && head.version == 1 && head.count <= SONGS && head.size == sizeof(Entry) &&
        read_at(fd, (char *)songs, head.count * sizeof(Entry), sizeof(head))) {
        /* A song whose file is not whole stays GT7's. */
        for (uint32_t i = 0; i < head.count; i++) {
            Entry *e = &songs[i];
            char last;
            int file = -1;
            if (!e->song[sizeof(e->song) - 1] && !e->file[sizeof(e->file) - 1] && !e->title[sizeof(e->title) - 1] && !e->artist[sizeof(e->artist) - 1] &&
                !e->genre[sizeof(e->genre) - 1] && e->file_bytes && e->tune < TUNES)
                file = open_file(e);
            if (file < 0) continue;
            if (read_at(file, &last, 1, (int64_t)e->file_bytes - 1)) {
                if (good != i)
                    for (uint32_t k = 0; k < sizeof(Entry) / 4; k++) U32(&songs[good], k * 4) = U32(e, k * 4);
                good++;
            }
            g_close(file);
        }
    }
    g_close(fd);
    count = good;
}

static Entry *find(const char *name, uint64_t size) {
    int none = 0;
    if (__atomic_load_n(&state, __ATOMIC_ACQUIRE) != 2) {
        if (__atomic_compare_exchange_n(&state, &none, 1, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE)) {
            read_table();
            __atomic_store_n(&state, 2, __ATOMIC_RELEASE);
        }
        while (__atomic_load_n(&state, __ATOMIC_ACQUIRE) != 2) g_usleep(200);
    }
    for (uint32_t i = 0; i < count; i++) {
        uint64_t k = 0;
        while (k < size && name[k] && name[k] == songs[i].song[k]) k++;
        if ((k == size || !name[k]) && !songs[i].song[k]) return &songs[i];
    }
    return 0;
}

/* ---- The music ---- */

int64_t music_read(void *context, FileEvent *event, void *c, void *d) {
    int64_t result = g_read_sound(context, event, c, d);
    if ((int32_t)result || event->type != READ || !event->file || !event->file->name || !event->size) return result;

    /* .../<song>.szd2 */
    const char *name = event->file->name, *end = name;
    for (const char *s = name; *s; s++) {
        if (*s == '/') name = s + 1;
        end = s + 1;
    }
    if (end - name <= 5 || !same(end - 5, ".szd2")) return result;
    const Entry *e = find(name, (uint64_t)(end - 5 - name));
    /* a file that began with its description would not be audio from the first byte on, as all of GT7's are */
    if (!e || event->offset < 0 || (event->offset == 0 && event->size >= 4 && U32(event->buffer, 0) == 0x5a444e53)) return result;

    int fd = open_file(e);
    if (fd < 0) return result;
    uint32_t left = event->size;
    char *to = event->buffer;
    uint32_t at = (uint32_t)((uint64_t)event->offset % e->file_bytes);
    while (left) {
        uint32_t n = e->file_bytes - at < left ? e->file_bytes - at : left;
        if (!read_at(fd, to, n, at)) break;
        to += n, left -= n, at = 0;
    }
    g_close(fd);
    return result;
}

/* ---- Where it goes round, or ends, and how loud it is ---- */

/* GT7 evens out its own songs with a volume for each, in the notes that start them: from 159 to 531, 224 for most.
 * GT4's songs are made equally loud, so they all get the same one, and the menus' are a little louder than GT7's. */
enum { MENU_VOLUME = 252, RACE_VOLUME = 224 };

static int for_races(const Entry *e) {
    return e->file[0] == 'r' && e->file[1] == 'a' && e->file[2] == 'c' && e->file[3] == 'e' && e->file[4] == '_';
}

static void set_volume(char *s, const Entry *e) {
    static const uint8_t set[6] = {0xe2, 0x02, 0x01, 0x02, 0x03, 0x33};
    uint32_t volume = for_races(e) ? RACE_VOLUME : MENU_VOLUME;
    for (uint32_t at = 0x80; at + sizeof(set) + 2 <= U32(s, 4); at++) {
        uint8_t *to = (uint8_t *)s + at;
        uint32_t k = 0;
        while (k < sizeof(set) && to[k] == set[k]) k++;
        if (k < sizeof(set)) continue;
        /* a number of two bytes, seven bits in each */
        if (to[6] < 0x80 || to[7] >= 0x80) return;
        to[6] = (uint8_t)(0x80 | volume >> 7);
        to[7] = volume & 0x7f;
        return;
    }
}

/* Many of GT7's songs start at one of several marks, drawn by lot ("!m*" in the piece RG of their description). The
 * marks don't fit GT4's songs, and a song that starts at one has no loop, so these start at their beginning. */
static void start_at_beginning(char *s) {
    for (uint32_t at = 0x80; at + 0x14 <= U32(s, 4); at += 4)
        if ((U32(s, at) & 0x7fffffff) == 0x00104752) U32(s, at) = (U32(s, at) & 0xffff0000) | 0x5858; /* one the game doesn't know, and passes over */
}

int64_t music_load(Sound *sound, void *b, void *c, void *d) {
    char *s = sound ? sound->description : 0;
    if (!s || U32(s, 0) != 0x5a444e53 /* SNDZ */ || U32(s, 4) < 0x100 || U32(s, 4) > 0x4000) goto load;
    const Entry *e = find(s + 0x20, 0x50);
    if (!e) goto load;
    uint32_t wave = 0, request = 0;
    for (uint32_t at = 0x80; at + 0x40 <= U32(s, 4); at += 4) {
        if (U32(s, at) == 0x44564157 && !wave) wave = at;       /* WAVD */
        if (U32(s, at) == 0x44514552 && !request) request = at; /* REQD */
    }
    /* One wave of 48 kHz, as long as the song is known to be. A description that was changed already is as it should be. */
    if (!wave || !request || U32(s, wave + 8) != 1 || U32(s, request + 8) != 1 || U32(s, wave + 0x20) != 48000 ||
        U32(s, wave + 0x28) != e->format || U32(s, wave + 0x34) != e->song_bytes)
        goto load;
    set_volume(s, e);
    start_at_beginning(s);
    if (e->loop_end && e->loop_end < U32(s, wave + 0x24)) {
        U32(s, wave + 0x2c) = e->loop_start;
        U32(s, wave + 0x30) = e->loop_end - 1;
        U32(s, request + 0xc) |= 0x20000; /* goes round */
    } else if (e->samples && e->samples < U32(s, wave + 0x24)) {
        U32(s, wave + 0x24) = e->samples;
        U32(s, wave + 0x34) = e->bytes;
    }
load:
    return g_load_sound(sound, b, c, d);
}

/* ---- The label, and the list of music in the Showcase ---- */

int64_t music_record(Record *record, const char **at, uint32_t version, void *d) {
    const char *id = *at + (version >= 6 ? 2 : 0);
    int64_t result = g_read_record(record, at, version, d);
    const Entry *e = find(id, sizeof(e->song));
    if (e) {
        g_set_text(record->title, e->title, length(e->title));
        g_set_text(record->artist, e->artist, length(e->artist));
    }
    return result;
}

static const char *text_of(const Text *t) { return t->room >= 16 ? t->far : t->here; }

static int begins(const char *s, const char *with) {
    while (*with && *s == *with) s++, with++;
    return !*with;
}

/* Is another of the group's songs, the longest one, to play this one's tune? */
static int is_double(const Group *g, const Text *s, const Entry *e) {
    for (const Text *t = g->songs.begin; t != g->songs.end; t++) {
        const Entry *o = t == s ? 0 : find(text_of(t), sizeof(e->song));
        if (o && o->tune == e->tune && (o->room > e->room || (o->room == e->room && t < s))) return 1;
    }
    return 0;
}

/* The groups of songs that play in races:
 * - GT7 plays two songs in its menus and in races, too: SME_Disciples and RD2_EU_QuanticxMotivicRetrograde. They have
 *   become menu tunes of GT4, which don't belong in a race. In the big group, race_bgm, the first makes room for the
 *   one race song of GT4 that is not in it.
 * - GT7 has more songs than GT4, so the same one of GT4's stands for up to four of them. A group has each only once.
 * - The order is drawn anew here, with each start of the game: the group plays through in it from the first on. */
int64_t music_library(Library *library, const char *file, void *c, void *d) {
    static const char extra[] = "GT4_Race_MyPrecious";
    int64_t result = g_load_library(library, file, c, d);
    if (library->mark != 0x4d534d54 || library->version < 12) return result;
    uint64_t random = __builtin_ia32_rdtsc();
    for (Group *g = library->groups.begin; g != library->groups.end; g++) {
        const char *name = text_of(&g->name);
        if (!begins(name, "race_") && !begins(name, "demo_race")) continue;
        int64_t songs = g->songs.end - g->songs.begin;
        if (g->order.end - g->order.begin != songs) continue;
        const Entry *more = same(name, "race_bgm") ? find(extra, sizeof(extra)) : 0;
        if (more && !for_races(more)) more = 0;
        for (Text *s = g->songs.begin; more && s != g->songs.end; s++) {
            const Entry *e = find(text_of(s), sizeof(e->song));
            if (!e || for_races(e)) continue;
            g_set_text(s, extra, sizeof(extra) - 1);
            more = 0;
        }
        for (Text *s = g->songs.begin; s != g->songs.end;) {
            const Entry *e = find(text_of(s), sizeof(e->song));
            if (!e || g->songs.end - g->songs.begin == 1 || (for_races(e) && !is_double(g, s, e))) {
                s++;
                continue;
            }
            const Text *last = g->songs.end - 1; /* takes its place */
            if (s != last) g_set_text(s, text_of(last), length(text_of(last)));
            g->songs.end--;
        }
        if (g->songs.end - g->songs.begin == songs && !same(name, "race_bgm")) continue;
        songs = g->songs.end - g->songs.begin;
        g->order.end = g->order.begin + songs;
        for (int32_t i = 0; i < songs; i++) {
            random = random * 6364136223846793005u + 1442695040888963407u;
            int32_t other = (int32_t)((random >> 33) % (uint32_t)(i + 1));
            g->order.begin[i] = g->order.begin[other];
            g->order.begin[other] = i;
        }
    }
    return result;
}

/* GT7 has more songs than GT4, so the same tune stands for several of them. The list has each tune once: of its songs
 * the longest stays. */
List *music_list(List *list, void *library, uint32_t scene, void *d) {
    List *result = g_list_songs(list, library, scene, d);
    const Entry *best[TUNES];
    for (uint32_t i = 0; i < TUNES; i++) best[i] = 0;
    for (Listed *s = list->begin; s != list->end; s++) {
        const Entry *e = s->id ? find(s->id, sizeof(e->song)) : 0;
        if (e && (!best[e->tune] || e->room > best[e->tune]->room)) best[e->tune] = e;
    }
    Listed *to = list->begin;
    for (Listed *s = list->begin; s != list->end; s++) {
        const Entry *e = s->id ? find(s->id, sizeof(e->song)) : 0;
        if (e && best[e->tune] != e) continue;
        for (uint32_t k = 0; k < sizeof(Listed) / 4; k++) U32(to, k * 4) = U32(s, k * 4);
        if (e) {
            to->milliseconds = e->milliseconds;
            if (e->genre[0]) to->genre = e->genre;
        }
        to++;
    }
    list->end = to;
    return result;
}
