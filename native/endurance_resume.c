/*
 * GT4 Career: save and resume for the long races (Endurance, 1000 Miles! and Formula GT).
 *
 * GT7 can restart a race from the middle (CompletedRaceInformation: laps, place and fuel of every car, on new tyres), but only its
 * Power Pack uses that. This does the same for our own long races, with our own file:
 *  - every time the player completes a lap, the race is written to gt4_resume.bin (one place per event);
 *  - when that event is started again with the same car, the race goes on from there: rolling start in the order of
 *    the last completed lap (also in races with a standing start), everyone's laps, fuel, tyres and their wear, the
 *    time of day, the weather, the wet road, and the time or laps that are left. Retry, or Start after leaving to the race's menu,
 *    does the same;
 *  - finishing the race clears its place.
 * A round of a championship of ours (championships.c) has a place of its own, apart from the same race driven singly.
 * Cars are loaded in their usual order; only their start places and the engine's restore data differ.
 */
#include <stdint.h>

#define RACE_MGR   0x2560    /* in the race's organizer: what runs the race */
#define RACE_CARS  0x2568    /* its cars */
#define START_TIME 0x99e78   /* ms since midnight UTC: where the event starts, +4 = where this race did (see set_sky) */
#define SCENE      0x9c5e8   /* what is drawn of the race */
#define SKY        0x99c18   /* the sky: +0x18 where its time starts, +0x20 where it is (double, s), +0x48 its speed */
#define G_PARAMS   0x3b5b820 /* places in the exe (RVA): g_params, and the table of the usual kind of score */
#define SCORE_KIND 0x592e198
#define GET_WEAR   0x2229cd0 /* the usual kind of car's function that tells a tyre's wear */
#define GROUND     0x2e790   /* in the organizer: the road's wetness */
#define GROUND_OF  0x5827698 /* the table of its usual kind */
#define SEEDS      0x33c58   /* in the organizer: +8 -> the three random numbers its weather is made from */
#define CAR_ROWS   0x6c62918 /* the car table: first row and end, bytes per row (+0 car code, +8 label) */
#define CAR_ROW    0x210

#define U8(p, o)  (*(volatile uint8_t *)((char *)(p) + (o)))
#define I16(p, o) (*(volatile int16_t *)((char *)(p) + (o)))
#define U16(p, o) (*(volatile uint16_t *)((char *)(p) + (o)))
#define I32(p, o) (*(volatile int32_t *)((char *)(p) + (o)))
#define U32(p, o) (*(volatile uint32_t *)((char *)(p) + (o)))
#define I64(p, o) (*(volatile int64_t *)((char *)(p) + (o)))
#define F32(p, o) (*(volatile float *)((char *)(p) + (o)))
#define F64(p, o) (*(volatile double *)((char *)(p) + (o)))
#define PTR(p, o) (*(char *volatile *)((char *)(p) + (o)))

#pragma GCC visibility push(hidden) /* everything is in our own section: no address tables */
extern char *g_params(void);                                   /* the event's parameters */
extern void  g_set_restore(char *race_mgr, void *info);        /* copies info, 0 clears */
extern _Bool g_fill_entry(char *cars, int slot, void *entry);  /* tyre, wear, fuel ... of a car */
extern int   g_open(const char *path, int flags, int mode);
extern int   g_close(int fd);
extern int   g_rename(const char *from, const char *to);
extern int   g_read_all(int fd, void *buf, uint64_t len);
extern int   g_write_all(int fd, const void *buf, uint64_t len);
extern void  g_set_sky(char *sky, int32_t utc);                /* the time of day (ms): where it starts and where it is */
extern _Bool g_new_clouds(char *org);                          /* have the clouds made anew */
extern void  g_car_name(char *str, int32_t code);              /* a car's short name into a new std::string */
extern void  g_free(void *p);
extern uint32_t GAME_DAY;

#define MAGIC   0x52345447u /* "GT4R" */
#define CARS    20
#define ENTRY   0xa0
#define SECTORS 16          /* the game's own limit */
#define BY_TIME 1
#define GRID    0           /* start types */
#define ROLLING 1
#define DAY     86400000    /* ms */
#define NO_TIME 1209599999  /* ms: the game's own "no time yet" */

typedef struct {
    uint32_t label;    /* FNV-1a of the car's label */
    int16_t  laps;     /* the lap it goes on with (1 = first lap) */
    uint8_t  place;    /* 0 = first */
    uint8_t  player;
    uint8_t  tyre, wear, fuel, battery; /* wear: see Race.wheels */
    uint16_t pits, lead_laps;
    uint8_t  start_place, wear_rest[3];
    int32_t  best;     /* best lap and sector times, as the game's score keeps them (-1 = none) */
    int32_t  sector[2][SECTORS];
} Car;

typedef struct {
    uint32_t event;    /* FNV-1a of the event code, 0 = empty */
    uint32_t day;      /* calendar day: an older career's race is not resumed in a new one */
    uint32_t cars;
    int32_t  laps;     /* the player's lap, one more than are completed */
    int32_t  elapsed;  /* ms of racing so far */
    int32_t  daytime[2]; /* for versions before 1.4.0: the time of day, UTC and at the track. It follows from elapsed */
    uint32_t weather[3];
    uint32_t wheels;   /* bit 0: wear and wear_rest are the four tyres' wear, 250 = all; 0 (before 1.4.0): wear is their
                          average in %; bit 1: the last four cars' room holds the wet road */
    uint32_t spare;
    Car      car[CARS];
} Race;

typedef struct { uint32_t magic, size; } Head; /* of the file: size counts the head and its races, one per event */
#define SIZE(places) (sizeof(Head) + (places) * sizeof(Race))

extern const uint32_t rs_events[PLACES]; /* PLACES, ROUND: set by the build. New events go last, a file may hold fewer. ^ ROUND: as a round */
extern const uint32_t rs_titles[PLACES]; /* FNV-1a of the events' names (0 for a round), */
extern const int16_t  rs_length[PLACES]; /* and their laps, or minus their minutes */
#pragma GCC visibility pop
static const char PATH[] = "/data/gt7offline/gt4_resume.bin";
static const char TMP[] = "/data/gt7offline/gt4_resume.tmp";

uint32_t rs_mode;           /* the running race is a resumed one */
static uint32_t show;       /* `cur` is on the screen: the resumed race, or the screen before it */
static uint32_t cur_event;  /* event of the running race when it is one of ours */
static int32_t  last_lap, base_ms, over; /* base_ms: racing time before this start */
static Race     cur;        /* the race that is being resumed, cars in slot order */
static Race     one, other; /* the place that is read or written, and the others on their way to the new file */
static struct { uint32_t event; uint16_t minutes, new_minutes; uint8_t grid_start; int32_t grid[48]; float start_v; } old;
static char     info[0xc0] __attribute__((aligned(16)));
static char     entries[CARS][ENTRY] __attribute__((aligned(16)));
static int32_t  sectors[CARS][2][SECTORS];
static uint16_t standings[CARS];
static char    *race_org;   /* the resumed race's organizer */
static char    *race_scene; /* what is drawn of it, */
static int64_t  race_now;   /* and its clock, as the game has it */
/* the player's last time over the line: the score and clock they are counted in (0 = no race), the lap it
   began (0 = not known), the racing time there as the game has measured it, and by its clock; the car's own record */
static struct { char *score, *live; int32_t slot, lap, total, now; char *car; } line;
static int32_t player;      /* the player's slot in the race that starts, + 1 */

static void copy(void *d, const void *s, uint32_t n) { __asm__ volatile("rep movsb" : "+D"(d), "+S"(s), "+c"(n) :: "memory"); }
static void zero(void *d, uint32_t n) { __asm__ volatile("rep stosb" : "+D"(d), "+c"(n) : "a"(0) : "memory"); }

static uint32_t hash(const char *p, int64_t n) { /* FNV-1a */
    uint32_t h = 2166136261u;
    for (; n > 0; n--) h = (h ^ (uint8_t)*p++) * 16777619u;
    return h;
}

/* a std::string of the game: allocator, 16 byte buffer or pointer, length, capacity */
static char *chars(char *s) { return (uint64_t)I64(s, 0x20) >= 0x10 ? PTR(s, 8) : s + 8; }
static uint32_t hash_str(char *s) { return hash(chars(s), I64(s, 0x18)); }

extern int32_t ch_driving(void); /* championships.c: is a round of a championship being driven? */
extern void ch_car(uint32_t label);

static uint32_t code_of(char *gp) {
    char *ev = PTR(gp, 0x348);
    return ev ? hash_str(ev + 8) : 0;
}

/* what the event's race is saved as, 0 = it is not */
static uint32_t event_of(char *gp) {
    uint32_t h = code_of(gp) ^ (ch_driving() ? ROUND : 0);
    for (uint32_t i = 0; i < PLACES; i++)
        if (rs_events[i] == h) return h;
    return 0;
}

static char *holder_of(char *mode) { return PTR(PTR(PTR(mode, 0x30), 0x90), 0); }
static char *org_of(char *mode) { return PTR(PTR(holder_of(mode), 0), 0); }
static char *loader_of(char *mode) { return PTR(PTR(PTR(mode, 0x30), 0x18), 0); }
static uint32_t car_count(char *loader) { return (uint32_t)((PTR(loader, 0x18) - PTR(loader, 0x10)) / 0x150); }

/* the hash of the player's car */
static uint32_t player_car(char *loader) {
    for (uint32_t s = 0, n = car_count(loader); s < n && s < 32; s++)
        if (U8(PTR(loader, 0x10) + s * 0x150, 0x79)) return hash_str(PTR(loader, 0x10) + s * 0x150);
    return 0;
}

static char *exe(uint32_t rva) {
    char *stub = (char *)g_params;
    return stub + 5 + I32(stub, 1) - G_PARAMS + rva;
}

/* the race's score of the first car (0x238 bytes each), 0 if it isn't the usual kind */
static char *score_of(char *live) {
    char *score = PTR(live, 0x11b8);
    if (!score || PTR(score, 0) != exe(SCORE_KIND)) return 0;
    char *b = PTR(score, 8);
    return PTR(b + 24 * (int64_t)I32(b, 0x14), 0x310);
}

/* the wear of a car's first tyre as its physics count it (0 = new, 1 = all worn), 0 if it isn't the usual kind of car */
#define NEXT_TYRE 0x204
static char *wear_of(char *org, uint32_t slot) {
    char *cars = PTR(org, RACE_CARS), *car = ((char *(*)(char *, int))PTR(PTR(cars, 0), 0x10))(cars, (int)slot);
    if (!car || PTR(PTR(car, 0), 0xe8) != exe(GET_WEAR) || !PTR(car, 0x60)) return 0;
    char *physics = PTR(PTR(car, 0x60), 0x20);
    return physics ? physics + 0x2a0 : 0;
}

static int open_file(uint32_t *places) {
    Head h;
    int fd = g_open(PATH, 0, 0);
    *places = 0;
    if (fd >= 0 && g_read_all(fd, &h, sizeof h) >= 0 && h.magic == MAGIC
        && h.size - sizeof h <= PLACES * sizeof(Race)) /* unsigned: also no size below the head's */
        *places = (h.size - sizeof h) / sizeof(Race);
    return fd;
}

/* the event's place of the file into `one`: is there a race in it? */
static int read_place(uint32_t event) {
    uint32_t places;
    int fd = open_file(&places), ok = 0;
    for (uint32_t i = 0; i < places && g_read_all(fd, &one, sizeof one) >= 0; i++)
        if (rs_events[i] == event) {
            ok = one.event == event;
            break;
        }
    if (fd >= 0) g_close(fd);
    return ok;
}

/* `one` into the event's place of the file, which keeps its other races */
static void write_place(uint32_t event) {
    static const Head h = {MAGIC, SIZE(PLACES)};
    uint32_t places;
    int to = g_open(TMP, 0x601, 0777);
    if (to < 0) return;
    int from = open_file(&places), bad = g_write_all(to, &h, sizeof h);
    for (uint32_t i = 0; i < PLACES; i++) {
        if (i >= places || g_read_all(from, &other, sizeof other) < 0) zero(&other, sizeof other);
        bad |= g_write_all(to, rs_events[i] == event ? &one : &other, sizeof one);
    }
    if (from >= 0) g_close(from);
    g_close(to);
    if (!bad) g_rename(TMP, PATH);
}

/* the cars of four races changed in 1.4.0: the Prelude Gr.3 goes on for the NSX Gr.3 of a race saved before that */
#define PRELUDE_GR3 0x6c9c6f89u
#define NSX_GR3     0xa7880e8du

/* A resumed race starts just before the line, and the game takes passing it for a sector of a few ms: not a best time */
static int32_t best_sector(int32_t ms, int32_t otherwise) { return (uint32_t)ms < 1000 ? otherwise : ms; }

/* put the saved race into `cur`, its cars in the order they are loaded in now */
static int load(uint32_t event, char *loader) {
    Race *r = &one;
    uint32_t n = car_count(loader), used = 0;
    if (!read_place(event) || r->cars != n || n < 2 || n > CARS || r->laps < 2 || r->elapsed < 0 || r->day > GAME_DAY)
        return 0;
    cur = *r;
    for (uint32_t s = 0; s < n; s++) {
        char *rec = PTR(loader, 0x10) + s * 0x150;
        uint32_t label = hash_str(rec), hit = n;
        for (uint32_t k = 0; k < n; k++) {
            const Car *c = &r->car[k];
            if (used >> k & 1 || (c->label != label && (label != PRELUDE_GR3 || c->label != NSX_GR3 || c->player)) || c->player != (U8(rec, 0x79) != 0) || c->place >= n) continue;
            if (hit == n || k == s) hit = k;
        }
        if (hit == n) return 0; /* another car */
        used |= 1u << hit;
        cur.car[s] = r->car[hit];
        for (int k = 0; k < SECTORS; k++) cur.car[s].sector[0][k] = best_sector(cur.car[s].sector[0][k], NO_TIME);
    }
    return 1;
}

/* undo what resume() changed in the event's parameters */
static void restore(char *gp, char *loader) {
    char *race = PTR(gp, 0x378);
    if (old.event && old.event == code_of(gp)) {
        if (U16(race, 0x34) == old.new_minutes) U16(race, 0x34) = old.minutes;
        if (old.grid_start && I32(race, 0x08) == ROLLING) {
            I32(race, 0x08) = GRID;
            F32(race, 0x10) = old.start_v;
        }
        uint32_t same = 0;
        for (uint32_t k = 0; k < cur.cars; k++) same += I32(loader, 0x68 + 4 * k) == cur.car[k].place;
        if (same == cur.cars) copy(loader + 0x68, old.grid, sizeof old.grid);
    }
    old.event = 0;
}

/* The game starts the sky at the event's own time of day, also in a resumed race, so move that start on by the racing
   time. Does nothing once that is done. On most tracks the game holds the sun at an hour in the evening: so do we. */
static void set_sky(void) {
    char *sky = race_org + SKY;
    int32_t zone = ((int32_t (*)(char *))PTR(PTR(sky, 0), 0x38))(sky);
    int32_t start = I32(race_org, START_TIME);
    I32(race_org, START_TIME + 4) = start; /* at the start the game notes the sky's time here, which is ours already */
    int64_t begin = ((int64_t)start + zone + DAY) % DAY; /* on the clock at the track */
    int64_t at = begin + (int64_t)((double)cur.elapsed * F32(sky, 0x48));
    double last = F64(sky, 0x30);
    if (!U8(sky, 0xb) && last > 0.0 && at > (int64_t)(last * 1000.0)) at = (int64_t)(last * 1000.0);
    at += start - begin; /* and back to the game's */
    int64_t off = (((int64_t)(F64(sky, 0x18) * 1000.0) - at) % DAY + DAY) % DAY;
    if (off > 1000 && off < DAY - 1000) g_set_sky(sky, (int32_t)(at % DAY));
}

/* GT7 counts the road's water and puddles, on and off the racing line, for 170 pieces of the track (0 = dry, 1 = full).
   A resumed race would start on a dry road, and its cars are on the tyres they had in the rain. 7 bits each, in the room of
   four cars that our races don't have. */
#define PIECES    170
#define ROAD_ROOM 4
static _Bool road(char *org, Race *r, _Bool save) {
    char *ground = PTR(org, GROUND);
    if (r->cars > CARS - ROAD_ROOM || !ground || PTR(ground, 0) != exe(GROUND_OF)) return 0;
    uint8_t *room = (uint8_t *)&r->car[CARS - ROAD_ROOM];
    for (uint32_t i = 0; i < PIECES * 4; i++) {
        char *water = PTR(ground, 8) + 0xa4 + (i / 4) * 0x30 + 0x18 + (i & 1) * 4 + (i >> 1 & 1) * 0xc;
        uint32_t bit = i * 7;
        if (save) {
            float w = F32(water, 0);
            U16(room, bit / 8) |= (uint16_t)((uint32_t)((w > 0.0f ? w < 1.0f ? w : 1.0f : 0.0f) * 127.0f + 0.5f) << bit % 8);
        } else
            F32(water, 0) = (U16(room, bit / 8) >> bit % 8 & 127) / 127.0f;
    }
    return 1;
}

static void set_road(void) {
    if (cur.wheels & 2) road(race_org, &cur, 0);
}

static void resume(char *gp, char *org, char *loader) {
    char *race = PTR(gp, 0x378);
    race_org = org;
    old.event = code_of(gp);
    old.minutes = U16(race, 0x34);
    copy(old.grid, loader + 0x68, sizeof old.grid);
    base_ms = cur.elapsed;
    if (I32(race, 0x2c) == BY_TIME && old.minutes) {
        int32_t left = (old.minutes * 60000 - cur.elapsed + 30000) / 60000; /* the game counts whole minutes */
        if (left < 1) left = 1;
        U16(race, 0x34) = (uint16_t)left;
        base_ms = (old.minutes - left) * 60000;
    }
    old.grid_start = I32(race, 0x08) == GRID;
    if (old.grid_start) { /* the race is under way: no standing start any more */
        old.start_v = F32(race, 0x10); /* a start speed of -1 = as fast as the start's own says */
        I32(race, 0x08) = ROLLING;
        F32(race, 0x10) = -1.0f;
    }
    old.new_minutes = U16(race, 0x34);

    zero(info, sizeof info);
    zero(entries, sizeof entries);
    for (uint32_t s = 0; s < cur.cars; s++) {
        const Car *c = &cur.car[s];
        char *e = entries[s];
        I64(e, 0x38) = 0xf; /* capacity of the empty driver name */
        U16(e, 0x42) = (uint16_t)(c->laps > 1 ? c->laps - 1 : 0); /* completed ones: passing the start line adds one */
        U8(e, 0x44) = c->start_place;
        U8(e, 0x45) = c->tyre;
        U8(e, 0x47) = c->fuel;
        U8(e, 0x48) = c->battery;
        U16(e, 0x4a) = c->pits;
        U16(e, 0x4c) = c->lead_laps;
        I32(e, 0x50) = c->best;
        copy(sectors[s], c->sector, sizeof sectors[s]);
        for (int k = 0; k < 2; k++) { /* the game reads one time per sector, without looking at the size */
            PTR(e, 0x60 + 0x20 * k) = (char *)sectors[s][k];
            PTR(e, 0x68 + 0x20 * k) = PTR(e, 0x70 + 0x20 * k) = (char *)(sectors[s][k] + SECTORS);
        }
        U8(e, 0x98) = U8(e, 0x99) = c->player;
        U8(e, 0x9a) = 1;
        standings[c->place] = (uint16_t)s;
        I32(loader, 0x68 + 4 * s) = c->place;
    }
    U32(info, 0x04) = MAGIC; /* unused by the game: tells our races from the Power Pack's */
    I64(info, 0x08) = (int64_t)cur.elapsed * 3;
    I32(info, 0x10) = cur.elapsed;
    I32(info, 0x14) = cur.laps - 1;
    for (int i = 0; i < 3; i++) U32(info, 0x68 + 4 * i) = cur.weather[i];
    U8(info, 0x78) = 1;
    PTR(info, 0x88) = entries[0];
    PTR(info, 0x90) = PTR(info, 0x98) = entries[cur.cars];
    PTR(info, 0xa8) = (char *)standings;
    PTR(info, 0xb0) = PTR(info, 0xb8) = (char *)(standings + cur.cars);
    g_set_restore(PTR(org, RACE_MGR), info);
}

static void watch_line(char *live, int32_t slot) {
    char *score = score_of(live) ? PTR(PTR(live, 0x11b8), 8) : 0;
    if (score == line.score && slot == line.slot) return;
    line.score = score;
    line.live = live;
    line.slot = slot;
    line.lap = 0;
}

/* a car's list of laps in the game's score (word +0xa: how many, from +0x10 8 bytes each: time, flags), 0 = none */
#define ROWS 0x3ff
static char *laps_of(char *score, int32_t slot) {
    char *board = PTR(score, 0x310 + 24 * I32(score, 0x14)), *tables = board ? PTR(board, 0x3500) : 0;
    char *table = tables && PTR(tables, 8) ? PTR(tables, 8) + slot * 0x2730 : 0;
    return table && table + 0x2730 <= PTR(tables, 0x10) ? table : 0;
}

/* Laps without a row or time are those before a resumed race's start. The screen's list trips over a time of 0 and shows
   later laps several times, so give them the game's own "no time". */
#define COUNTS 0x800000000000/* the flag of a lap that counts: the others are red */
static void fill_laps(char *table, int32_t laps) {
    for (int32_t k = 0; k < laps && k < ROWS; k++)
        if (k >= U16(table, 0xa) || !I32(table, 0x10 + 8 * k)) I64(table, 0x10 + 8 * k) = COUNTS | NO_TIME;
}

/* Every frame, before the game sets the sky and the weather for the race's clock `t`, which in a resumed race starts at 0
   again: how much later is it really? */
int64_t rs_clock(char *org, int64_t t) {
    if (!show || org != race_org) return 0;
    race_scene = PTR(org, SCENE);
    race_now = t;
    set_sky();
    if (!rs_mode) return cur.elapsed;
    char *impl = PTR(PTR(org, RACE_MGR), 0x48), *score = impl && PTR(impl, 0x1748) ? score_of(PTR(impl, 0x1748)) : 0;
    if (score) score = PTR(PTR(PTR(impl, 0x1748), 0x11b8), 8);
    for (uint32_t s = 0; score && s < cur.cars; s++) {
        char *table = laps_of(score, (int32_t)s);
        if (!table) continue;
        int32_t n = cur.car[s].player ? cur.laps - 1 : U16(table, 0xa);
        if (n > cur.car[s].laps) n = cur.car[s].laps; /* later ones have a time */
        fill_laps(table, n);
        if (U16(table, 0xa) < n && n < ROWS) U16(table, 0xa) = (uint16_t)n;
    }
    return cur.elapsed;
}

/* The game works out the weather more than once: for the road, the tyres and the radar (above), and for the rain, the
   clouds and the drops that are drawn. Those go by the clock of the scene, `t` here (-10000 = it has none yet). */
int64_t rs_scene_clock(char *scene, int64_t t) {
    int64_t off = t - race_now;
    if (!show || (scene != race_scene && (off <= -5000 || off >= 5000))) return t;
    return (t > 0 ? t : 0) + cur.elapsed;
}

/* The game gets the sky and the weather ready, for the screen before the race and for the race itself: the weather from
   the saved race's numbers. Was that done? */
_Bool rs_weather(char *org) {
    if (!show || org != race_org || !(cur.weather[0] | cur.weather[1] | cur.weather[2])) return 0;
    for (int i = 0; i < 3; i++) U32(PTR(PTR(org, SEEDS), 8), 4 * i) = cur.weather[i];
    return 1;
}

/* they are ready, but as at the event's start: the time of day, the wet road and the clouds as they were left */
void rs_ready(char *org) {
    if (!show || org != race_org) return;
    race_scene = PTR(org, SCENE);
    race_now = 0;
    set_sky();
    set_road();
    g_new_clouds(org);
}

/* A resumed race's cars pass the start line just before the start. The game times a lap from the line only when it is
   passed after the start: the whole first lap would have no time (the clock on the screen stands at 0:00.000). So count
   it from where the car was on the line. */
#define NO_LAP_TIME 0x38d
static int32_t time_first_lap(char *rec, int32_t lap, float length) {
    float v = F32(rec, 0x70), speed = F32(rec, 0x34c); /* m behind the line; the highest speed so far, m/s */
    int32_t c = I16(rec, 0x8e) ? I16(rec, 0x8e) : I32(rec, 0x84), since = 0;
    if (c != lap || !(v < length * 0.5f)) return -1; /* not there yet: the game does it */
    if (v > 0.0f && speed > 5.0f && v < speed * 20.0f) since = (int32_t)(v / speed * 1000.0f);
    if (U8(rec, NO_LAP_TIME)) {
        I32(rec, 0x148) = -since; /* when the lap began */
        U8(rec, 0x140) = 1;       /* it is timed */
        U8(rec, NO_LAP_TIME) = 0;
    }
    return since;
}

/* The list of laps on the screen: a car's laps so far (its slot's `done`), and the rows that are new since the lap shown
   last. In a resumed race the game counts the lap before the saved one until the car passes the start line, which can be
   after the start: the list would go on from there and show the laps before the load, without times. It starts with the
   saved lap instead, as a new race does with the first one. */
uint32_t rs_laps_done(uint32_t slot, uint32_t done) {
    if (!rs_mode || slot >= cur.cars || (int32_t)done >= cur.car[slot].laps - 1) return done;
    return (uint32_t)(cur.car[slot].laps - 1);
}

int32_t rs_new_rows(uint32_t slot, int32_t lap, int32_t shown) {
    int32_t rows = lap - shown;
    if (!rs_mode || slot >= cur.cars) return rows;
    int32_t most = lap - cur.car[slot].laps;
    if (most < 1) most = 1; /* the game takes the empty lap before this one off the list again */
    return rows < most ? rows : most;
}

/* a race (or practice, qualifying ...) is about to start; also after Retry, and for the screen before the race */
void rs_phase(char *mode) {
    line.score = 0;
    int32_t state = I32(mode, 0x1a4);
    _Bool before = state == 3 || state == 4, race = state == 6 || state == 10;
    player = race ? I32(holder_of(mode), 0x204) + 1 : 0;
    if (race && ch_driving()) ch_car(player_car(loader_of(mode)));
    char *gp = g_params();
    uint32_t event = before || race ? event_of(gp) : 0;
    cur_event = race ? event : 0;
    if (!event && !rs_mode && !old.event) {
        if (before || race) show = 0;
        return;
    }
    char *org = org_of(mode), *loader = loader_of(mode);
    if (old.event) restore(gp, loader);
    if (!event || before) {
        if (rs_mode) g_set_restore(PTR(org, RACE_MGR), 0);
        if (before || race) rs_mode = show = 0;
        if (event) {
            race_org = org;
            show = load(event, loader); /* so that this screen shows its sky */
        }
        return;
    }
    uint32_t was = rs_mode;
    rs_mode = show = load(event, loader);
    if (was && !rs_mode) g_set_restore(PTR(org, RACE_MGR), 0);
    last_lap = 0;
    base_ms = 0;
    over = 0;
    if (rs_mode) {
        last_lap = cur.laps;
        resume(gp, org, loader);
    }
}

/* the race starts (the green light, or the end of the rolling start's lead): the game has put new tyres on every car,
   so give them back their wear; and the wet road, in case the start's own sequence has set it again */
void rs_start(char *mode) {
    char *org = org_of(mode);
    set_road();
    for (uint32_t s = 0; s < cur.cars; s++) {
        const Car *c = &cur.car[s];
        char *wear = wear_of(org, s);
        for (int k = 0; wear && k < 4; k++) {
            float w = !cur.wheels ? c->wear / 100.0f : (k ? c->wear_rest[k - 1] : c->wear) / 250.0f;
            F32(wear, k * NEXT_TYRE) = w < 1.0f ? w : 1.0f;
        }
    }
}

/* the light goes green: the game's race clock starts at 0 */
void rs_green(char *impl) {
    if (!rs_mode && player > 0) { /* any other race: only its list of laps, see rs_line */
        watch_line(PTR(impl, 0x1748), player - 1);
        line.car = PTR(impl, 0x19b8) + (player - 1) * 0xad0;
    }
    if (!rs_mode || impl != PTR(PTR(race_org, RACE_MGR), 0x48)) return;
    char *live = PTR(impl, 0x1748), *recs = PTR(impl, 0x19b8);
    for (uint32_t s = 0; s < cur.cars; s++) {
        int32_t since = time_first_lap(recs + s * 0xad0, cur.car[s].laps, F32(PTR(impl, 0x1760), 0x180));
        if (!cur.car[s].player) continue;
        watch_line(live, (int32_t)s);
        line.lap = since < 0 ? 0 : cur.car[s].laps;
        line.total = -since;
        line.now = -since;
        char *table = line.score ? laps_of(line.score, (int32_t)s) : 0;
        if (table && cur.laps - 1 < ROWS) U16(table, 0xa) = (uint16_t)(cur.laps - 1); /* passing the line may have added one */
    }
}

/* start place and stored state of a car when its race is resumed (the game itself puts slot k on place k) */
char *rs_entry(char *impl, char *car, int32_t *grid) {
    uint32_t slot = U32(car, 8);
    if (slot >= cur.cars) slot = 0;
    set_road();
    *grid = cur.car[slot].place;
    return PTR(PTR(impl, 0x1ad0), 0x88) + slot * ENTRY;
}

static void clear_place(void) {
    over = 1;
    if (!read_place(cur_event)) return;
    zero(&one, sizeof one);
    write_place(cur_event);
}

/* is the race over? `lap` is the leader's (1 = first lap), `now` ms since this start */
static int at_end(char *race, int32_t lap, int32_t now) {
    if (I32(race, 0x2c) == BY_TIME) return now >= U16(race, 0x34) * 60000; /* the minutes left at this start */
    return lap > U16(race, 0x32);
}

/* any car has completed a lap */
void rs_lap(char *mode, int32_t slot, int32_t laps, int32_t flag) {
    (void)flag;
    int32_t state = I32(mode, 0x1a4);
    if (!cur_event || over || (state != 6 && state != 10) || slot != I32(holder_of(mode), 0x204)) return;
    char *gp = g_params(), *race = PTR(gp, 0x378), *org = org_of(mode), *loader = loader_of(mode);
    char *impl = PTR(PTR(org, RACE_MGR), 0x48), *live = PTR(impl, 0x1748), *recs = PTR(impl, 0x19b8);
    float length = F32(PTR(impl, 0x1760), 0x180);
    uint32_t n = car_count(loader);
    if (n < 2 || n > CARS || (uint32_t)slot >= n || !(length > 100.0f)) return;
    watch_line(live, slot);
    line.car = recs + slot * 0xad0;

    double at[CARS], first = -1e30;
    for (uint32_t s = 0; s < n; s++) {
        char *rec = recs + s * 0xad0;
        int32_t c = I16(rec, 0x8e) ? I16(rec, 0x8e) : I32(rec, 0x84);
        float v = F32(rec, 0x70);
        if (s == (uint32_t)slot) { /* on the line: before or after the game has counted the lap */
            if (v > length * 0.5f && laps != c) c++;
            v = 0.0f;
            laps = c;
        }
        at[s] = (double)c * length + v;
        if (at[s] > first) first = at[s];
    }
    char *score = score_of(live);
    for (uint32_t s = 0; score && rs_mode && s < n; s++)
        for (int k = 0; k < SECTORS; k++) {
            char *t = score + s * 0x238 + 0x110;
            I32(t, 4 * k) = best_sector(I32(t, 4 * k), cur.car[s].sector[0][k]);
        }
    if (laps <= last_lap || laps < 2) return; /* the start line of a rolling start */
    last_lap = laps;

    int32_t down[CARS];
    for (uint32_t s = 0; s < n; s++) down[s] = (int32_t)((first - at[s]) / length);
    int32_t leader = laps + down[slot], now = I32(live, 0x30);
    if (at_end(race, leader, now)) {
        clear_place(); /* that was the last one */
        return;
    }

    Race *r = &one;
    zero(r, sizeof *r);
    r->event = cur_event;
    r->day = GAME_DAY;
    r->cars = n;
    r->wheels = 1;
    r->laps = laps;
    r->elapsed = base_ms + (now > 0 ? now : 0);
    for (int i = 0; i < 3; i++) r->weather[i] = U32(PTR(impl, 0x1ad0), 0x68 + 4 * i);
    static char e[ENTRY] __attribute__((aligned(16)));
    for (uint32_t s = 0; s < n; s++) {
        Car *c = &r->car[s];
        uint32_t place = 0;
        for (uint32_t k = 0; k < n; k++) place += at[k] > at[s] || (at[k] == at[s] && k < s);
        zero(e, sizeof e);
        if (!g_fill_entry(PTR(org, RACE_CARS), (int)s, e)) return;
        c->label = hash_str(PTR(loader, 0x10) + s * 0x150);
        c->laps = (int16_t)(leader - down[s]);
        c->place = (uint8_t)place;
        c->player = s == (uint32_t)slot;
        c->tyre = U8(e, 0x45);
        char *wear = wear_of(org, s);
        for (int k = 0; k < 4; k++) {
            float w = wear ? F32(wear, k * NEXT_TYRE) : U8(e, 0x46) / 100.0f;
            *(k ? &c->wear_rest[k - 1] : &c->wear) = (uint8_t)((w > 0.0f ? w < 1.0f ? w : 1.0f : 0.0f) * 250.0f + 0.5f);
        }
        c->fuel = U8(e, 0x47);
        c->battery = U8(e, 0x48);
        c->best = -1;
        for (int k = 0; k < SECTORS; k++) c->sector[0][k] = c->sector[1][k] = -1;
        if (score) {
            char *t = score + s * 0x238;
            c->start_place = U8(t, 0x36);
            c->pits = U16(t, 0x82);
            c->lead_laps = U16(t, 0xac);
            c->best = I32(t, 0x88);
            copy(c->sector, t + 0x110, sizeof c->sector);
        }
    }
    if (road(org, r, 1)) r->wheels |= 2;
    write_place(cur_event);
}

/* a car has finished, or was taken out: only a race at its end loses its place */
void rs_finish(char *mode, int32_t slot) {
    int32_t state = I32(mode, 0x1a4), most = 0;
    if (!cur_event || over || (state != 6 && state != 9 && state != 10) || slot != I32(holder_of(mode), 0x204)) return;
    char *race = PTR(g_params(), 0x378), *impl = PTR(PTR(org_of(mode), RACE_MGR), 0x48), *recs = PTR(impl, 0x19b8);
    uint32_t n = car_count(loader_of(mode));
    for (uint32_t s = 0; s < n && s < CARS; s++)
        if (I32(recs + s * 0xad0, 0x84) > most) most = I32(recs + s * 0xad0, 0x84);
    if (at_end(race, most, I32(PTR(impl, 0x1748), 0x30))) clear_place();
}

/* `event` (a car has passed the line or a sector) is about to be entered in the score. In a resumed race the game's own
   lap table goes wrong: it is one row short from the start, and some laps come with the time of the lap before, or twice.
   So keep the player's laps right here: each goes into its own row, with the time since the last pass of the line where
   the game has none or the old one. Other races can get the time of the lap before, too (two laps with the same time).
   Is the event one to leave out? */
_Bool rs_line(char *score, int32_t slot, char *event) {
    if (!line.score || score != line.score || slot != line.slot || !(U8(event, 5) & 1)) return 0;
    char *board = PTR(score, 0x310 + 24 * I32(score, 0x14)), *table = laps_of(score, slot);
    int32_t lap = I16(event, 2), now = I32(line.live, 0x30), total = I32(event, 0x78), ms = I32(event, 0x10);
    if (line.lap && lap == line.lap) {
        if (now - line.now < 5000) { /* the same pass again */
            if (rs_mode) return 1;
            if (table && lap >= 2 && lap - 2 < U16(table, 0xa)) { /* into the same row */
                I32(event, 0x10) = I32(table, 0x10 + 8 * (lap - 2));
                U16(table, 0xa) = (uint16_t)(lap - 2);
            }
            return 0;
        }
        lap++; /* a new one with the old lap */
        if (rs_mode || (I16(line.car, 0x8e) ? I16(line.car, 0x8e) : I32(line.car, 0x84)) >= lap) I16(event, 2) = (int16_t)lap;
    }
    _Bool known = line.lap && lap > line.lap;
    if (total <= 0 || total >= NO_TIME || (known && total <= line.total)) total = known ? line.total + now - line.now : now;
    int32_t took = total - line.total, laps = lap - line.lap; /* since the last pass */
    if (known && laps == 1 && took > 0 && (ms <= 0 || ms >= NO_TIME || ms == I32(board + 0x20 + slot * 0x238, 0x70)))
        I32(event, 0x10) = ms = took;

    if (table && lap >= 2 && lap - 2 < ROWS) {
        uint32_t row = (uint32_t)lap - 2, rows = U16(table, 0xa); /* where this lap goes: the first one is row 0 */
        fill_laps(table, lap - 2);
        if (known && laps == 2 && row && rows < row && took - ms > 0) I32(table, 0x10 + 8 * (row - 1)) = took - ms; /* one was left out */
        U16(table, 0xa) = (uint16_t)row;
    }
    line.lap = lap;
    line.total = total;
    line.now = now;
    return 0;
}

char *rs_put(char *to, const char *words, int64_t n) {
    while (n-- > 0 && *words) *to++ = *words++;
    return to;
}

char *rs_put_number(char *to, int32_t n) {
    if (n > 9) to = rs_put_number(to, n / 10);
    *to++ = (char)('0' + n % 10);
    return to;
}

/* the short name of a car with this label's hash, up to 80 bytes: nothing if there is none */
char *rs_put_car(char *to, uint32_t car) {
    for (char *row = PTR(exe(CAR_ROWS), 0), *end = PTR(exe(CAR_ROWS), 8); row < end; row += CAR_ROW) {
        const char *label = PTR(row, 8);
        int64_t n = 0;
        while (label && label[n]) n++;
        if (n && hash(label, n) == car) {
            char name[0x28] __attribute__((aligned(16)));
            g_car_name(name, I32(row, 0));
            to = rs_put(to, chars(name), I64(name, 0x18) < 80 ? I64(name, 0x18) : 80);
            if ((uint64_t)I64(name, 0x20) >= 0x10) g_free(PTR(name, 8));
            break;
        }
    }
    return to;
}

/* the hash of a race's name; its title may have the licence in front ("[S] ") and " (Sophy)" behind */
uint32_t rs_title(const char *title, uint64_t len) {
    if (len > 3 && title[0] == '[')
        for (; len; len--)
            if (*title++ == ' ') {
                len--;
                break;
            }
    if (len > 8 && title[len - 1] == ')' && title[len - 8] == ' ' && title[len - 7] == '(') len -= 8;
    return hash(title, (int64_t)len);
}

/* The saved race with this name (its hash), singly (0) or as a championship's round (ROUND): its car, and the laps that are left of it
   or minus the minutes; 0 = none, NO_LONG_RACE = races with this name are not saved. */
#define NO_LONG_RACE INT32_MIN
int32_t rs_left(uint32_t title, uint32_t round, uint32_t *car) {
    uint32_t i = 0, k = 0;
    while (i < PLACES && rs_titles[i] != title) i++;
    if (i == PLACES) return NO_LONG_RACE;
    if (!read_place(rs_events[i] ^ round) || one.laps < 2 || one.elapsed < 0 || one.day > GAME_DAY) return 0;
    while (k < CARS && !one.car[k].player) k++;
    if (k == CARS) return 0;
    *car = one.car[k].label;
    int32_t left = rs_length[i] < 0 ? (-rs_length[i] * 60000 - one.elapsed + 59999) / 60000 : rs_length[i] - (one.laps - 1);
    if (left < 1) left = 1;
    return rs_length[i] < 0 ? -left : left;
}

char *rs_put_laps(char *to, int32_t left) { return rs_put(rs_put_number(to, left), left == 1 ? " lap left" : " laps left", 99); }

/* What the page of a race with this title says about its saved race, up to 170 bytes, and their length. 0: not one of our races.
   series: the page tells about its championship, too. */
int rs_note(const char *title, uint64_t len, char *words, int series) {
    uint32_t car = 0;
    char *start = words;
    int32_t left = rs_left(rs_title(title, len), 0, &car);
    if (left == NO_LONG_RACE) return 0;
    if (!left) {
        words = rs_put(words, series ? "Single race: No Mid-Race Save present" : "No Mid-Race Save present", 99);
        *words = 0;
        return (int)(words - start);
    }
    words = rs_put(words, series ? "Single race already in progress: " : "Race already in progress: ", 99);
    char *to = rs_put_car(words, car);
    if (to != words) words = rs_put(to, ", ", 2);
    if (left < 0) {
        words = rs_put(rs_put_number(words, -left / 60), ":", 1);
        *words++ = (char)('0' + -left % 60 / 10);
        *words++ = (char)('0' + -left % 10);
        words = rs_put(words, " hours left", 99);
    } else
        words = rs_put_laps(words, left);
    *words = 0;
    return (int)(words - start);
}
