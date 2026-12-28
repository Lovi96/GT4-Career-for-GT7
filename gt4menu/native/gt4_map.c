/*
 * GT4 Menu Converter: the map of GT4's GT Mode in place of the island of GT7's World Map.
 * The addresses here are those of GT7 1.73; build_gt4_map.py has those of 1.71, too.
 *
 * The island is drawn by one widget as large as the screen, MapFace, a scene view. GT7 derives those from its picture
 * widget, so MapFace can hold a picture too, and has none. It gets the one the converter made from the player's own GT4
 * files (gt4menu/map_picture.py), and draws it after the island: over it, and under the icons of the places, which are
 * widgets of their own. Without that file, and until it is loaded, GT7's own map is seen.
 *
 * As in GT4 the screen shows a part of the map and glides over it to the chosen place, or with the pointer when that is
 * moved. The icons lie on the map, as far from each other as GT7 has them. GT7's D-pad chooses only what is on the
 * screen, so its search is told that the icons are where GT7 wants them.
 */
#include "gt4_widget.h"

typedef struct { float x, y, w, h; } Rect;

#pragma GCC visibility push(hidden) /* everything is in our own section: no address tables */
extern void     g_draw_scene(char *widget, char *menus);
extern void     g_draw_picture(char *widget, char *menus);
extern void   **g_own_picture(void **out, char *widget);
extern void     g_set_place(char *widget, float *x, float *y, float *w, float *h);
extern uint64_t g_search(void *search, char *menus, uint32_t a, uint32_t b, float x, float y);
extern uint64_t g_read_rect(char *widget, Rect *out);
extern uint64_t g_time(void); /* microseconds */
#pragma GCC visibility pop

/* ---- The map, in GT7's units: the screen has 1920x1080 of them. Change it here. ---- */
#define SCREEN_W 1920.0f
#define SCREEN_H 1080.0f
#define MAP_X    0.0f     /* as wide as the screen would be without the zoom, and higher: 4:3 */
#define MAP_Y    -180.0f
#define MAP_W    1920.0f
#define MAP_H    1440.0f
#define ZOOM     1.65f    /* a little less than in GT4 (1.84 here) */
#define SEEN_W   (SCREEN_W / ZOOM)
#define SEEN_H   (SCREEN_H / ZOOM)
#define GLIDE    4.3542f  /* GT4 goes 7% of the way in each 60th of a second: -60 ln 0.93 */

/* The middle of GT7's icons, with the cafe chosen. GT7 moves them with the island's view; here they lie still. */
#define PLACES 15
static const struct { char name[20]; float x, y; } places[PLACES] = {
    {"license", 630.6f, 356.3f},        /* License Center */
    {"mission", 321.7f, 368.5f},        /* Missions */
    {"brand_central", 1282.9f, 374.7f}, /* Brand Central */
    {"delivery_dealer", 937.6f, 376.3f}, /* Used Cars */
    {"sport", 1628.3f, 377.4f},         /* Sport */
    {"scapes", 206.8f, 460.2f},         /* Scapes */
    {"courses", 661.3f, 482.1f},        /* World Circuits */
    {"quest", 962.4f, 517.0f},          /* the cafe */
    {"gt_league", 1697.9f, 521.1f},     /* Legend Cars */
    {"home", 1339.3f, 540.8f},          /* Garage */
    {"discover", 507.9f, 642.6f},       /* Showcase */
    {"special_events", 229.0f, 733.7f}, /* Power Pack */
    {"gt_auto", 1375.8f, 738.0f},       /* GT Auto */
    {"multi_play", 1789.5f, 758.0f},    /* Multiplayer */
    {"tuning_shop", 939.1f, 761.5f},    /* Tuning Shop */
};
/* ------------------------------------------------------------------------------------ */

/* in what the menus share */
#define CHOSEN 0x2b0
#define POINTER 0x368
#define POINTER_FREE 0x458   /* two flags, both set where the pointer can be moved */

static const char PICTURE[] = "/APP_DATA/gt4_world_map.png";

static struct { char *volatile widget; float want_x, want_y, x, y; } icons[PLACES]; /* where GT7 wants them, and where they are */
static volatile int world, flat, searching, by_pad;
static uint64_t drawn;       /* when the world map was drawn last */

static struct {              /* the part of the map that is on the screen */
    float x, y, to_x, to_y, pointer_x, pointer_y;
    uint64_t moved, led_at, pad_at;
    int known, led, steps, had_pointer, chosen;
} view;

static float clamp(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }

static void look_at(float x, float y) {
    view.to_x = clamp(x - SEEN_W / 2, MAP_X, MAP_X + MAP_W - SEEN_W);
    view.to_y = clamp(y - SEEN_H / 2, MAP_Y, MAP_Y + MAP_H - SEEN_H);
}

/* The chosen place, by its icon or a part of it; -1 = none. */
static int chosen_place(char *menus) {
    char *w = PTR(menus, CHOSEN);
    if (!w || !U32(w, 8)) return -1; /* the game's own test */
    for (int up = 0; up < 6 && w; up++, w = PTR(w, PARENT))
        for (int i = 0; i < PLACES; i++)
            if (icons[i].widget == w) return i;
    return -1;
}

static void move_view(char *menus, uint64_t now) {
    float seconds = clamp((float)(int64_t)(now - view.moved) * 1e-6f, 0, 0.1f);
    view.moved = now;

    int chosen = chosen_place(menus);
    int has_pointer = U8(menus, POINTER_FREE) && U8(menus, POINTER_FREE + 1);
    float px = F32(menus, POINTER), py = F32(menus, POINTER + 4), dx = px - view.pointer_x, dy = py - view.pointer_y;
    if (by_pad) { /* the game takes the pointer to the place then: that is not the player's hand */
        by_pad = 0;
        view.led = 0;
        view.pad_at = now;
    }
    /* Only a pointer that moves on picture after picture is led by hand. */
    int pointed = has_pointer && view.had_pointer && dx * dx + dy * dy > 1 && now - view.pad_at > 1500000;
    view.steps = pointed ? view.steps + 1 : 0;
    if (view.steps >= 3) {
        view.led = 1;
        view.led_at = now;
    } else if (view.led && (!has_pointer || (chosen != view.chosen && now - view.led_at > 700000))) {
        view.led = 0; /* the wait: the map gliding on under a still pointer can choose a place as well */
    }
    view.chosen = chosen;
    view.pointer_x = px;
    view.pointer_y = py;
    view.had_pointer = has_pointer;

    if (view.led) { /* the pointer at the screen's edge shows the map's */
        view.to_x = MAP_X + clamp(px / SCREEN_W, 0, 1) * (MAP_W - SEEN_W);
        view.to_y = MAP_Y + clamp(py / SCREEN_H, 0, 1) * (MAP_H - SEEN_H);
    } else if (chosen >= 0) {
        look_at(places[chosen].x, places[chosen].y);
    }
    float t = GLIDE * seconds, part = 1 - 1 / (1 + t * (1 + t * (0.5f + t * (1 / 6.0f)))); /* 1 - e^-t */
    if (!view.known) part = 1; /* at once to the first place that is known */
    view.x += (view.to_x - view.x) * part;
    view.y += (view.to_y - view.y) * part;
    if (chosen >= 0 || view.led) view.known = 1;
}

static void show_part(char *widget) {
    float left = (view.x - MAP_X) / MAP_W, right = left + SEEN_W / MAP_W;
    float top = (view.y - MAP_Y) / MAP_H, bottom = top + SEEN_H / MAP_H;
    for (int i = 0; i < 4; i++) {
        F32(widget, CORNERS + 16 * i) = i == 1 || i == 2 ? right : left;
        F32(widget, CORNERS + 16 * i + 4) = i >= 2 ? bottom : top;
    }
}

/* entry of the scene views' draw (RVA 0xc2b0e0) */
void map_draw(char *widget, char *menus) {
    char *parent = PTR(widget, PARENT);
    if (!parent || !is_name(widget, "MapFace") || !is_name(parent, "MapViewRoot")) {
        g_draw_scene(widget, menus);
        return;
    }
    uint64_t now = g_time();
    if (!U64(widget, PICTURE_PATH + 0x18)) { /* the world map has just been loaded */
        set_picture(widget, PICTURE, sizeof PICTURE - 1);
        for (int i = 0; i < PLACES; i++) icons[i].widget = 0;
        view.known = view.led = view.steps = view.had_pointer = 0;
        view.pad_at = view.led_at = view.moved = now;
        view.chosen = -1;
        look_at(SCREEN_W / 2, SCREEN_H / 2);
        view.x = view.to_x;
        view.y = view.to_y;
    }
    flat = PTR(widget, PICTURE_SHOWN) != 0;
    if (flat) {
        move_view(menus, now);
        show_part(widget);
    }
    drawn = now;
    world = 1;
    g_draw_scene(widget, menus);
    world = 0;
    if (flat) g_draw_picture(widget, menus);
}

/* The scene view hands its picture on to the scene in 3D (RVA 0xc2b18a). The island stays as it is: there is none for it. */
void **map_own_picture(void **out, char *widget) {
    if (!world) return g_own_picture(out, widget);
    *out = 0;
    return out;
}

/* The scene view puts each place's icon where the place is in its picture (RVA 0xc2c783): x and y of the top left. */
void map_set_place(char *widget, float *x, float *y, float *w, float *h) {
    for (int i = 0; world && i < PLACES; i++) {
        if (!is_name(widget, places[i].name)) continue;
        icons[i].want_x = *x;
        icons[i].want_y = *y;
        if (flat) {
            *x = (places[i].x - view.x) * ZOOM - F32(widget, SIZE) / 2;
            *y = (places[i].y - view.y) * ZOOM - F32(widget, SIZE + 4) / 2;
        }
        icons[i].x = *x;
        icons[i].y = *y;
        icons[i].widget = widget;
        break;
    }
    g_set_place(widget, x, y, w, h);
}

/* entry of the D-pad's search for what is next in a direction (RVA 0x1788c40) */
uint64_t map_search(void *search, char *menus, uint32_t a, uint32_t b, float x, float y) {
    int here = flat && g_time() - drawn < 250000; /* the world map is on the screen */
    searching = here;
    uint64_t found = g_search(search, menus, a, b, x, y);
    searching = 0;
    if (here && (found & 0xff)) by_pad = 1;
    return found;
}

/* The search reads a widget's rectangle (its eleven calls of RVA 0x174e6f0). */
uint64_t map_read_rect(char *widget, Rect *out) {
    uint64_t r = g_read_rect(widget, out);
    for (int i = 0; searching && i < PLACES; i++) {
        if (icons[i].widget != widget) continue;
        out->x += icons[i].want_x - icons[i].x;
        out->y += icons[i].want_y - icons[i].y;
        break;
    }
    return r;
}
