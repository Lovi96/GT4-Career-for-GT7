/*
 * GT4 Career, native in-process parts:
 *   #1 Native 100-Week Used Car Calendar & Live Day/Week HUD
 *   #2 Unlimited External RText Override Engine (/data/gt7offline/gt4_text.bin)
 *   #3 Live GT4 A-Spec Underdog Points (10..200) & Pure-Upside Credit Bonus (1.00x..1.60x)
 *   #4 Race and A-Spec counters on the World Map
 *
 * Strictly RIP-relative (100% ASLR-safe on Windows 10/11 and Linux/Wine).
 * The compiled code sits in the .gt4cc section (gt4gt7/data/gt4_native_hook_173.json), with later parts added by
 * build_book_progress_173.py. Addresses in the comments below are GT7 1.71 .elf0 addresses.
 */

#include <stdint.h>
#include <stddef.h>

extern int      gt7_open(const char *path, int flags, int mode);
extern int      gt7_close(int fd);
extern int      gt7_rename(const char *oldpath, const char *newpath);
extern void    *gt7_malloc(size_t size);
extern void     gt7_free(void *ptr);
extern int      gt7_read_all(int fd, void *buf, uint64_t len);
extern int      gt7_write_all(int fd, const void *buf, uint64_t len);
extern void     gt7_build_save_paths(const char *mount_dir, char *tmp_out, char *bin_out);
extern void     gt7_save_milestones(const char *mount_dir);
extern int      gt7_pjson_parse_file(const char *path, void *root);
extern void    *gt7_pjson_get_key(void *obj, int key_id);
extern int      gt7_rotate_cars(void *cars_arr, int step, int count, uint64_t epoch);
extern int      gt7_load_shop_fallback(void *root);
extern char     gt7_rtext_get_resume;   /* 0x033174c6 */
extern int32_t  gt7_get_riding_car_pp(void);
extern void    *gt7_get_credit_mgr(void);
extern void     gt7_get_free_credits(void *cm, uint32_t *out);
extern void     gt7_set_free_credits(void *cm, const uint32_t *in);
extern char     gt7_notify_race_result; /* 0x03b75390 */

#define CAVE2 __attribute__((section(".text.gt4c2"), noinline))

typedef struct {
    int32_t     id;
    int32_t     byte_length; /* includes trailing NUL */
    const char *str;
    uint8_t     encrypted;
    uint8_t     pad[7];
} RTextStr;

#define GT4_CAL_MAGIC 0x43345447u /* "GT4C" */
#define GT4_CAL_VER   2u
#define GT4_TXT_MAGIC 0x54345447u /* "GT4T" */
#define GT4_TXT_VER   1u

typedef struct {
    uint32_t magic;
    uint32_t version;
    uint32_t game_day;
    uint32_t prev_ev_count;
    uint32_t prev_ev_state_sum;
    uint32_t prev_garage;
    uint32_t prev_credits;
    uint32_t prev_ev_hash;
    /* v2 fields (zeroed cleanly when upgrading from v1 32-byte file) */
    uint32_t a_spec_total;
    uint32_t last_aspec;
    uint32_t last_bonus_pct;
    uint32_t last_bonus_cr;
} Gt4CalDisk; /* 48 bytes */

typedef struct {
    uint32_t magic;
    uint32_t version;
    uint32_t text_count;
    uint32_t event_pp_count;
    uint32_t text_entries_off;
    uint32_t event_pp_off;
    uint32_t str_pool_off;
    uint32_t total_size;
} Gt4TextHeader; /* 32 bytes */

typedef struct {
    uint64_t key64;
    uint32_t str_off;
    uint32_t str_len;
} Gt4TextEntry; /* 16 bytes */

typedef struct {
    uint32_t code_hash;
    uint16_t target_pp;
    uint16_t flags;
} Gt4EventPP; /* 8 bytes */

typedef struct {
    /* 0:pvn_ucd 1:pvn_lcd 2:tip_ucd 3:tip_lcd 4:hdr_ucd 5:hdr_lcd 6:pvn_hub 7:tip_hub */
    char s[8][80];
} Gt4HudStrings; /* 640 bytes */

typedef struct {
    volatile uint32_t initialized;
    volatile uint32_t active_buf;
    volatile uint32_t text_loaded; /* 0=unloaded, 1=loading, 2=ready, 3=missing */
    uint32_t          cur_week;
    uint32_t          day_in_wk;
    uint32_t          pad0;
    uint8_t          *text_blob;
    Gt4CalDisk        disk;        /* 48 B */
    Gt4HudStrings     hud[2];      /* 1,280 B -> total 1,360 B <= 1,536 B! */
} Gt4RuntimeState;

static Gt4RuntimeState g_state __attribute__((section(".bss.gt4cal")));

static inline uint32_t rd_le32(const uint8_t *p) {
    uint32_t v;
    __builtin_memcpy(&v, p, 4);
    return v;
}
static inline uint32_t rd_be32(const uint8_t *p) {
    uint32_t v;
    __builtin_memcpy(&v, p, 4);
    return __builtin_bswap32(v);
}
static inline uint16_t rd_be16(const uint8_t *p) {
    uint16_t v;
    __builtin_memcpy(&v, p, 2);
    return __builtin_bswap16(v);
}

CAVE2
static uint32_t fnv1a(const char *s) {
    uint32_t h = 2166136261u;
    while (*s) {
        h ^= (uint8_t)(*s++);
        h *= 16777619u;
    }
    return h;
}

__attribute__((noinline))
static char *cat_str(char *dst, const char *src) {
    while (*src) *dst++ = *src++;
    *dst = '\0';
    return dst;
}

typedef struct {
    uint32_t v[8]; /* 0:d 1:w 2:r 3:p 4:e 5:a 6:l 7:b */
    const char *ms;
} FmtCtx;

__attribute__((noinline))
static void gt4_fmt(char *dst, const char *fmt, const FmtCtx *c) {
    static const char keys[] __attribute__((aligned(1))) = "dwrpealb";
    char *end = dst + 79;
    while (*fmt && dst < end) {
        if (*fmt == '%' && fmt[1]) {
            char ch = fmt[1];
            fmt += 2;
            if (ch == 'm') {
                const char *s = c->ms;
                while (*s && dst < end) *dst++ = *s++;
            } else {
                int k = 0;
                for (; k < 8; k++) {
                    if (ch == keys[k]) break;
                }
                if (k == 8) {
                    *dst++ = ch;
                    continue;
                }
                uint32_t v = c->v[k];
                char tmp[12];
                int n = 0;
                do { tmp[n++] = (char)('0' + (v % 10u)); v /= 10u; } while (v);
                while (n && dst < end) *dst++ = tmp[--n];
            }
        } else {
            *dst++ = *fmt++;
        }
    }
    *dst = '\0';
}

static const uint8_t MS_WEEKS[6] __attribute__((aligned(1))) = {10u, 25u, 50u, 75u, 99u, 100u};

static const Gt4TextEntry *bsearch_text(const uint8_t *blob, uint64_t key64);
static void ensure_text_loaded(void);

__attribute__((noinline))
static const char *skip_z(const char *p, int n) {
    while (n-- > 0) {
        while (*p++) {}
    }
    return p;
}

__attribute__((noinline))
static void rebuild_hud_strings(void) {
    ensure_text_loaded();
    uint32_t day = g_state.disk.game_day;
    if (day < 1u) day = 1u;
    uint32_t week = ((day - 1u) / 7u) % 100u + 1u;
    uint32_t diw  = ((day - 1u) % 7u) + 1u;
    uint32_t ev   = g_state.disk.prev_ev_count;
    uint32_t pct  = (ev * 100u) / 150u;
    if (pct > 100u) pct = 100u;

    const char *tpl = NULL;
    const uint8_t *blob = g_state.text_blob;
    if (blob) {
        const Gt4TextEntry *e = bsearch_text(blob, 0x2BC0B2B99D22159FULL);
        if (e) {
            const Gt4TextHeader *hdr = (const Gt4TextHeader *)blob;
            tpl = (const char *)(blob + hdr->str_pool_off + e->str_off);
        }
    }

    int ms_idx = -1;
    for (int i = 0; i < 6; i++) {
        if (week == MS_WEEKS[i]) { ms_idx = i; break; }
    }

    FmtCtx ctx = {
        { day, week, 8u - diw, pct, ev,
          g_state.disk.a_spec_total,
          g_state.disk.last_aspec,
          g_state.disk.last_bonus_pct },
        (tpl && ms_idx >= 0) ? skip_z(tpl, ms_idx) : ""
    };
    uint32_t next_slot = 1u - g_state.active_buf;
    Gt4HudStrings *h = &g_state.hud[next_slot];

    if (tpl) {
        const char *up = skip_z(tpl, (ms_idx >= 0) ? 9 : 6);
        const char *lp = skip_z(tpl, 12);
        for (int i = 0; i < 3; i++) {
            gt4_fmt(h->s[i * 2],     up, &ctx);
            gt4_fmt(h->s[i * 2 + 1], lp, &ctx);
            up = skip_z(up, 1);
            lp = skip_z(lp, 1);
        }
        gt4_fmt(h->s[6], lp, &ctx);
        int hti = (ctx.v[6] > 0u) ? ((ctx.v[7] > 0u) ? 1 : 2) : 3;
        gt4_fmt(h->s[7], skip_z(lp, hti), &ctx);
    } else {
        for (int i = 0; i < 8; i++) gt4_fmt(h->s[i], "Wk %w", &ctx);
    }

    g_state.cur_week  = week;
    g_state.day_in_wk = diw;
    __sync_synchronize();
    g_state.active_buf  = next_slot;
    g_state.initialized = 1u;
}

#define CAL_BIN_PATH "/data/gt7offline/gt4_calendar.bin"
#define TXT_BIN_PATH "/data/gt7offline/gt4_text.bin"

__attribute__((noinline))
static void save_cal_disk(const Gt4CalDisk *in) {
    char tmp[40];
    cat_str(tmp, CAL_BIN_PATH);
    tmp[30] = 't'; tmp[31] = 'm'; tmp[32] = 'p';
    int fd = gt7_open(tmp, 0x601, 0x1ff);
    if (fd < 0) return;
    int ok = (gt7_write_all(fd, in, sizeof(*in)) == 0);
    gt7_close(fd);
    if (ok) gt7_rename(tmp, CAL_BIN_PATH);
}

__attribute__((noinline))
static int load_cal_disk(Gt4CalDisk *out) {
    uint8_t *p = (uint8_t *)out;
    for (size_t i = 0; i < sizeof(*out); i++) p[i] = 0u;

    int fd = gt7_open(CAL_BIN_PATH, 0, 0);
    if (fd < 0) return 0;
    /* Read v1 32-byte base first (compatible with BOTH v1 and v2!) */
    int ok = (gt7_read_all(fd, out, 32u) == 0 &&
              out->magic == GT4_CAL_MAGIC &&
              (out->version == 1u || out->version == GT4_CAL_VER) &&
              out->game_day >= 1u);
    if (ok && out->version == GT4_CAL_VER) {
        if (gt7_read_all(fd, p + 32, sizeof(*out) - 32u) < 0) {
            for (size_t i = 32; i < sizeof(*out); i++) p[i] = 0u;
        }
    } else if (ok) {
        out->version = GT4_CAL_VER;
    }
    gt7_close(fd);
    return ok;
}

CAVE2
static void ensure_text_loaded(void) {
    if (g_state.text_loaded >= 2u) return;
    if (__sync_val_compare_and_swap(&g_state.text_loaded, 0u, 1u) != 0u) return;

    static const char txt_path[] __attribute__((section(".rodata.gt4c2"), aligned(1))) = TXT_BIN_PATH;
    int fd = gt7_open(txt_path, 0, 0);
    if (fd < 0) {
        g_state.text_loaded = 3u;
        return;
    }
    Gt4TextHeader hdr;
    if (gt7_read_all(fd, &hdr, sizeof(hdr)) < 0 ||
        hdr.magic != GT4_TXT_MAGIC || hdr.version != GT4_TXT_VER ||
        hdr.total_size < sizeof(hdr) || hdr.total_size > 524288u ||
        hdr.str_pool_off > hdr.total_size) {
        gt7_close(fd);
        g_state.text_loaded = 3u;
        return;
    }
    uint8_t *buf = (uint8_t *)gt7_malloc(hdr.total_size);
    if (!buf) {
        gt7_close(fd);
        g_state.text_loaded = 3u;
        return;
    }
    __builtin_memcpy(buf, &hdr, sizeof(hdr));
    int ok = (gt7_read_all(fd, buf + sizeof(hdr), hdr.total_size - sizeof(hdr)) == 0);
    gt7_close(fd);
    if (!ok) {
        gt7_free(buf);
        g_state.text_loaded = 3u;
        return;
    }
    g_state.text_blob = buf;
    __sync_synchronize();
    g_state.text_loaded = 2u;
}

CAVE2
static void ensure_initialized(void) {
    if (!g_state.initialized) {
        if (!load_cal_disk(&g_state.disk)) {
            g_state.disk.magic    = GT4_CAL_MAGIC;
            g_state.disk.version  = GT4_CAL_VER;
            g_state.disk.game_day = 1u;
        }
        rebuild_hud_strings();
    }
    ensure_text_loaded();
}

typedef struct {
    uint32_t ev_count;
    uint32_t ev_state_sum;
    uint32_t garage;
    uint32_t credits;
    uint32_t ev_hash;
} SaveSig;

CAVE2
static int skip_bytes(int fd, uint32_t n) {
    uint8_t sink[256];
    while (n > 0u) {
        uint32_t c = (n > sizeof(sink)) ? (uint32_t)sizeof(sink) : n;
        if (gt7_read_all(fd, sink, c) < 0) return -1;
        n -= c;
    }
    return 0;
}

__attribute__((noinline))
static int read_save_sig(const char *save_path, SaveSig *sig) {
    sig->ev_count = sig->ev_state_sum = sig->garage = sig->credits = sig->ev_hash = 0u;

    int fd = gt7_open(save_path, 0, 0);
    if (fd < 0) return 0;

    uint8_t buf[0x156];
    int got_any = 0;
    for (int sec = 0; sec < 80; sec++) {
        if (gt7_read_all(fd, buf, 56u) < 0) break;
        got_any = 1;
        uint32_t plen = rd_le32(buf + 12);
        uint32_t tag  = rd_le32(buf + 24);
        if (plen > 0x02000000u) break;

        uint32_t consumed = 0u;
        if (tag == 0x474F5250u && plen >= 0x156u) {        /* "PROG" */
            if (gt7_read_all(fd, buf, 0x156u) < 0) break;
            sig->credits = rd_be32(buf + 0x152);
            consumed = 0x156u;
        } else if (tag == 0x41524147u && plen >= 0x62u) {  /* "GARA" */
            if (gt7_read_all(fd, buf, 0x62u) < 0) break;
            sig->garage = rd_be16(buf + 0x60);
            consumed = 0x62u;
        } else if (tag == 0x52545645u && plen >= 0x42u) {  /* "EVTR" */
            if (gt7_read_all(fd, buf, 0x42u) < 0) break;
            consumed = 0x42u;
            uint32_t cnt = rd_be16(buf + 0x40);
            uint32_t idx_bytes = cnt * 2u;
            if (consumed + idx_bytes <= plen && skip_bytes(fd, idx_bytes) == 0) {
                consumed += idx_bytes;
                uint32_t h1 = 0u, h2 = 0u;
                for (uint32_t i = 0u; i < cnt && consumed + 0x60u <= plen; i++) {
                    if (gt7_read_all(fd, buf, 0x60u) < 0) { consumed = plen; break; }
                    consumed += 0x60u;
                    uint32_t st  = buf[0x2E];
                    uint32_t mix = (rd_be32(buf + 0x33) * 2654435761u) ^ (st * 2246822519u);
                    h1 ^= mix;
                    h2 += mix;
                    sig->ev_state_sum += st;
                    sig->ev_count++;
                }
                sig->ev_hash = h1 ^ (h2 * 3266489917u);
            }
        }
        if (consumed < plen && skip_bytes(fd, plen - consumed) < 0) break;
    }

    gt7_close(fd);
    return got_any;
}

__attribute__((noinline))
static void sync_calendar_from_mount(const char *mount_dir, int allow_advance) {
    char save_tmp[64], save_bin[64];
    gt7_build_save_paths(mount_dir, save_tmp, save_bin);

    Gt4CalDisk st;
    int have_disk = load_cal_disk(&st);

    SaveSig cur;
    int have_save = read_save_sig(save_bin, &cur);

    if (!have_disk) {
        st.magic    = GT4_CAL_MAGIC;
        st.version  = GT4_CAL_VER;
        st.game_day = 1u;
    } else if (have_save && allow_advance) {
        /* New career: a GT7 save starts with no cars, and an ongoing career always has at least
         * one, so a car-less save while the calendar is past Day 1 is a new career. Reset day and
         * A-Spec. (Counting event records broke when the intro race was skipped: the first real
         * race then looked like a fresh save and wiped its own day and points.) */
        if (cur.garage == 0u && st.game_day > 1u) {
            st.game_day = 1u;
            st.a_spec_total = st.last_aspec = st.last_bonus_pct = st.last_bonus_cr = 0u;
        } else if (cur.ev_count > st.prev_ev_count ||
                   (cur.ev_count == st.prev_ev_count && cur.ev_state_sum >= st.prev_ev_state_sum)) {
            uint32_t d_ev = cur.ev_count - st.prev_ev_count;
            uint32_t d_state = (d_ev == 0u && cur.ev_hash != st.prev_ev_hash) ? 1u : 0u;
            uint32_t day_delta = d_ev * 4u + d_state * 2u;
            if (day_delta == 0u && cur.credits > st.prev_credits && cur.garage == st.prev_garage) {
                day_delta = 3u;
            }
            if (day_delta > 0u) {
                uint32_t old_d = st.game_day;
                uint32_t new_d = old_d + day_delta;
                uint32_t old_w = ((old_d - 1u) / 7u) % 100u + 1u;
                uint32_t new_w = ((new_d - 1u) / 7u) % 100u + 1u;
                for (int i = 0; i < 6; i++) {
                    uint32_t mw = MS_WEEKS[i];
                    if (old_w < mw && new_w > mw) {
                        new_d = (mw - 1u) * 7u + 1u;
                        break;
                    }
                }
                st.game_day = new_d;
            }
        }
    }

    if (have_save && (!have_disk || allow_advance)) {
        st.prev_ev_count     = cur.ev_count;
        st.prev_ev_state_sum = cur.ev_state_sum;
        st.prev_garage       = cur.garage;
        st.prev_credits      = cur.credits;
        st.prev_ev_hash      = cur.ev_hash;
        save_cal_disk(&st);
    }

    g_state.disk = st;
    rebuild_hud_strings();
    ensure_text_loaded();
}

void gt4_hook_on_save_written(const char *mount_dir) {
    gt7_save_milestones(mount_dir);
    sync_calendar_from_mount(mount_dir, 1);
}

CAVE2
void gt4_hook_on_save_load(const char *mount_dir, char *tmp_out, char *bin_out) {
    gt7_build_save_paths(mount_dir, tmp_out, bin_out);
    sync_calendar_from_mount(mount_dir, 0);
}

int gt4_hook_build_shop_catalog(void *unused, void *root) {
    (void)unused;
    ensure_initialized();
    uint32_t week = g_state.cur_week;
    if (week < 1u || week > 100u) week = 1u;

    char path[56];
    cat_str(path, "/SYSTEM_ROOT/data/gt7offline/gt4_weeks/w000.json");
    path[40] = (char)('0' + (week / 100u) % 10u);
    path[41] = (char)('0' + (week / 10u) % 10u);
    path[42] = (char)('0' + (week % 10u));

    int ok = 0;
    int fd = gt7_open(path + 12, 0, 0);
    if (fd >= 0) {
        gt7_close(fd);
        ok = gt7_pjson_parse_file(path, root);
    }
    if (!ok) ok = gt7_load_shop_fallback(root);
    if (!ok) return 0;

    void *lcd  = gt7_pjson_get_key(root, 0x28);
    void *ocs  = gt7_pjson_get_key(lcd,  0x3A);
    void *cars = gt7_pjson_get_key(ocs,  0x4A);
    if (cars) {
        gt7_rotate_cars(cars, 3, 12, (uint64_t)(week - 1u));
    }
    return 1;
}

/* ==================== #3 Live A-Spec Underdog Points & Credit Bonus ==================== */

CAVE2
static uint32_t gt4_lookup_event_pp(uint32_t code_hash) {
    const uint8_t *blob = g_state.text_blob;
    if (!blob) return 0u;
    const Gt4TextHeader *hdr = (const Gt4TextHeader *)blob;
    uint32_t n = hdr->event_pp_count;
    if (n == 0u) return 0u;
    const Gt4EventPP *arr = (const Gt4EventPP *)(blob + hdr->event_pp_off);
    uint32_t lo = 0u, hi = n;
    while (lo < hi) {
        uint32_t mid = lo + ((hi - lo) >> 1);
        uint32_t h = arr[mid].code_hash;
        if (h == code_hash) return (uint32_t)arr[mid].target_pp;
        if (h < code_hash) lo = mid + 1u;
        else hi = mid;
    }
    return 0u;
}

CAVE2
void gt4_process_race_result(int32_t rank, int32_t credits, const void *gp_shared) {
    if (!gp_shared || credits < 500 || credits > 5000000 || rank < 0 || rank > 2) return; /* rank is 0-based: 0 = 1st */
    ensure_initialized();

    const uint8_t *gp_inner = *(const uint8_t * const *)((const uint8_t *)gp_shared + 0x18);
    if (!gp_inner) return;
    /* SCE/Dinkumware std::string at gp_inner+0x08: +0x08 buf/ptr, +0x18 size, +0x20 cap */
    const uint8_t *str_obj = gp_inner + 0x08;
    uint64_t slen = *(const uint64_t *)(str_obj + 0x18);
    uint64_t scap = *(const uint64_t *)(str_obj + 0x20);
    if (slen == 0u || slen > 120u) return;
    const char *code = (scap >= 0x10u)
        ? *(const char * const *)(str_obj + 0x08)
        : (const char *)(str_obj + 0x08);
    if (!code) return;

    uint32_t target_pp = gt4_lookup_event_pp(fnv1a(code));
    if (target_pp == 0u) return;

    /* GetRidingCarPP already returns whole PP (502 for a 502.07 PP car). */
    int32_t riding_pp = gt7_get_riding_car_pp();
    if (riding_pp <= 0) return;
    uint32_t player_pp = (uint32_t)riding_pp;

    int32_t diff = (int32_t)target_pp - (int32_t)player_pp;
    int32_t raw_pts = 60 + (diff * 7) / 5;
    if (raw_pts < 10) raw_pts = 10;
    if (raw_pts > 200) raw_pts = 200;

    uint32_t pts = (uint32_t)raw_pts;
    if (rank == 1) pts = pts / 2u;
    else if (rank == 2) pts = (pts / 4u < 5u) ? 5u : (pts / 4u);

    uint32_t deficit = (diff > 0) ? (uint32_t)diff : 0u;
    uint32_t bonus_pct = (deficit >= 100u) ? 60u : (deficit * 60u) / 100u;
    uint32_t bonus_cr = (uint32_t)((((uint64_t)(uint32_t)credits * bonus_pct) / 10000u) * 100u);

    if (bonus_cr > 0u) {
        void *cm = gt7_get_credit_mgr();
        if (cm) {
            uint32_t cur_cr = 0u;
            gt7_get_free_credits(cm, &cur_cr);
            uint32_t next_cr = cur_cr + bonus_cr;
            if (next_cr > 100000000u || next_cr < cur_cr) next_cr = 100000000u;
            gt7_set_free_credits(cm, &next_cr);
        }
    }

    g_state.disk.a_spec_total   += pts;
    g_state.disk.last_aspec      = pts;
    g_state.disk.last_bonus_pct  = bonus_pct;
    g_state.disk.last_bonus_cr   = bonus_cr;
    save_cal_disk(&g_state.disk);
    rebuild_hud_strings();
}

__attribute__((section(".text.gt4c2"), naked))
void gt4_hook_on_race_result(void) {
    __asm__ volatile (
        "pushq %%rdi\n\t"
        "pushq %%rsi\n\t"
        "pushq %%rdx\n\t"
        "pushq %%rcx\n\t"
        "pushq %%r8\n\t"
        "pushq %%r9\n\t"
        "subq  $8, %%rsp\n\t"
        /* Before pushes: [rsp+0]=ret, [rsp+8]=arg7, [rsp+0x10]=arg8 (gp_shared).
           After 6 pushes (48) + sub 8 (56): gp_shared is at [rsp + 0x48]! */
        "movq  0x48(%%rsp), %%rdx\n\t"
        "movl  %%ecx, %%esi\n\t"
        /* edi already holds rank! */
        "call  gt4_process_race_result\n\t"
        "addq  $8, %%rsp\n\t"
        "popq  %%r9\n\t"
        "popq  %%r8\n\t"
        "popq  %%rcx\n\t"
        "popq  %%rdx\n\t"
        "popq  %%rsi\n\t"
        "popq  %%rdi\n\t"
        "jmp   gt7_notify_race_result\n\t"
        ::: "memory"
    );
}

/* ==================== #1, #2 & #4 Unified RText Interception ==================== */

#define H_PAGE_MAPVIEW   0x83255F8Cu /* "MapView" */
#define H_PAGE_UCDMENU   0x4ED05BB4u /* "UsedCarDealerMenu" */
#define H_MAP_PVN_UCD    0x623C9649u /* "MAP_PVN_DELDEALER" */
#define H_MAP_PVN_LCD    0x045F6408u /* "MAP_PVN_LEGENDCAR" */
#define H_MAP_PVN_QUEST  0xF321ADC7u /* "MAP_PVN_QUEST" */
#define H_MAP_TIP1_UCD   0x14C29DBBu /* "MAP_PVNTIPS_1_DELDEALER" */
#define H_MAP_TIP2_UCD   0x68BEEBEAu /* "MAP_PVNTIPS_2_DELDEALER" */
#define H_MAP_TIP1_LCD   0x0D21FFFEu /* "MAP_PVNTIPS_1_LEGENDCAR" */
#define H_MAP_TIP1_QST   0x6326FB09u /* "MAP_PVNTIPS_1_QUEST" */
#define H_MAP_TIP2_QST   0x7EF85730u /* "MAP_PVNTIPS_2_QUEST" */
#define H_MAP_TIP3_QST   0xC9EE750Fu /* "MAP_PVNTIPS_3_QUEST" */
#define H_MAP_TIP4_QST   0xABDF715Eu /* "MAP_PVNTIPS_4_QUEST" */
#define H_UCD_HDR_UCD    0xE6C51B0Eu /* "UCD_USED_CAR_DEALERSHIP" */
#define H_UCD_HDR_LCD    0x18D29712u /* "UCD_LEGEND_CAR_DEALERSHIP" */

CAVE2
static const Gt4TextEntry *bsearch_text(const uint8_t *blob, uint64_t key64) {
    const Gt4TextHeader *hdr = (const Gt4TextHeader *)blob;
    uint32_t n = hdr->text_count;
    if (n == 0u) return NULL;
    const Gt4TextEntry *arr = (const Gt4TextEntry *)(blob + hdr->text_entries_off);
    uint32_t lo = 0u, hi = n;
    while (lo < hi) {
        uint32_t mid = lo + ((hi - lo) >> 1);
        uint64_t k = arr[mid].key64;
        if (k == key64) return &arr[mid];
        if (k < key64) lo = mid + 1u;
        else hi = mid;
    }
    return NULL;
}

int gt4_rtext_try_override(RTextStr *out, const char *page, const char *key) {
    if (!page || !key || !out) return 0;

    uint32_t ph = fnv1a(page);
    uint32_t kh = fnv1a(key);

    /* 1. Fast path: dynamic live HUD slots (calendar + counters) */
    static const uint32_t HUD_KH[12] = {
        H_MAP_PVN_UCD, H_MAP_PVN_LCD, H_MAP_TIP1_UCD, H_MAP_TIP2_UCD,
        H_MAP_TIP1_LCD, H_MAP_PVN_QUEST, H_MAP_TIP1_QST, H_MAP_TIP2_QST,
        H_MAP_TIP3_QST, H_MAP_TIP4_QST, H_UCD_HDR_UCD, H_UCD_HDR_LCD
    };
    static const uint8_t HUD_SL[12] __attribute__((aligned(1))) = {
        0u, 1u, 2u, 2u, 3u, 6u, 7u, 7u, 7u, 7u, 4u, 5u
    };

    int slot = -1;
    if (ph == H_PAGE_MAPVIEW || ph == H_PAGE_UCDMENU) {
        int lo = (ph == H_PAGE_MAPVIEW) ? 0 : 10;
        int hi = (ph == H_PAGE_MAPVIEW) ? 10 : 12;
        for (int i = lo; i < hi; i++) {
            if (kh == HUD_KH[i]) { slot = (int)HUD_SL[i]; break; }
        }
    }

    if (slot >= 0) {
        ensure_initialized();
        const char *hit = g_state.hud[g_state.active_buf].s[slot];
        uint32_t n = 0u;
        while (hit[n]) n++;
        out->id          = -1;
        out->byte_length = (int32_t)(n + 1u);
        out->str         = hit;
        out->encrypted   = 0u;
        return 1;
    }

    /* 2. External static override table (/data/gt7offline/gt4_text.bin) */
    if (g_state.text_loaded == 0u) ensure_text_loaded();
    const uint8_t *blob = g_state.text_blob;
    if (!blob) return 0;

    const Gt4TextEntry *e = bsearch_text(blob, ((uint64_t)ph << 32) | (uint64_t)kh);
    if (!e && (key[0] == 'Q' || key[0] == 'C')) {
        e = bsearch_text(blob, (uint64_t)kh); /* wildcard page_hash == 0 */
    }
    if (!e) return 0;

    const Gt4TextHeader *hdr = (const Gt4TextHeader *)blob;
    out->id          = -1;
    out->byte_length = (int32_t)e->str_len;
    out->str         = (const char *)(blob + hdr->str_pool_off + e->str_off);
    out->encrypted   = 0u;
    return 1;
}

__attribute__((naked)) void gt4_hook_rtext_get(void) {
    __asm__ volatile (
        "pushq %%rdi\n\t"
        "pushq %%rsi\n\t"
        "pushq %%rdx\n\t"
        "pushq %%rcx\n\t"
        "subq  $8, %%rsp\n\t"
        "movq  %%rsi, %%rdi\n\t"
        "movq  %%rdx, %%rsi\n\t"
        "movq  %%rcx, %%rdx\n\t"
        "call  gt4_rtext_try_override\n\t"
        "addq  $8, %%rsp\n\t"
        "popq  %%rcx\n\t"
        "popq  %%rdx\n\t"
        "popq  %%rsi\n\t"
        "popq  %%rdi\n\t"
        "testl %%eax, %%eax\n\t"
        "jnz   1f\n\t"
        "pushq %%rbp\n\t"
        "movq  %%rsp, %%rbp\n\t"
        "pushq %%r15\n\t"
        "jmp   gt7_rtext_get_resume\n\t"
        "1:\n\t"
        "movl  $1, %%eax\n\t"
        "ret\n\t"
        ::: "memory"
    );
}
