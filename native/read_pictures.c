/* Runs once while the installer has GT7 open to read its tables (gt4gt7/extractor.py): GT7 itself reads the pictures the
 * installer needs from its own files and writes them, one after the other, into /data/gt7offline/gt4_pictures.bin. The
 * mod brings no pictures of GT7, it makes its own ones from these on the player's PC (gt4gt7/pictures.py).
 *
 * The file: for every path a u32 size (0 = not read) and the bytes; 0xffffffff at the end. This early in
 * its start GT7 froze on one it probably doesn't have, so only ask for ones that are there. The installer
 * appends the paths behind this code: each ends with a zero byte, an empty one ends the list.
 *
 * Build: native/build_read_pictures.py. Called at the end of the gp preload stub, in the game's start.
 */
#include <stdint.h>

typedef struct { int32_t error; uint32_t pad; uint32_t size; uint32_t pad2; uint64_t x; uint8_t *data; uint64_t more[14]; } File;

extern int  g_open(const char *path, int flags, int mode);
extern int  g_close(int fd);
extern int  g_write_all(int fd, const void *buf, uint64_t len);
extern void g_load(File *out, const char *path, int priority, const void *allocator, const void *range);
extern void g_free(void *p);
extern const char paths[];

__attribute__((section(".text.entry"), visibility("default"))) void read_pictures(void)
{
    static const _Alignas(16) uint64_t none[4];
    int fd = g_open("/data/gt7offline/gt4_pictures.bin", 0x601, 0777);
    if (fd < 0)
        return;
    for (const char *p = paths; *p; p++) {
        File f;
        for (unsigned i = 0; i < sizeof f / 8; i++)
            ((volatile uint64_t *)&f)[i] = 0;
        g_load(&f, p, 1, none, none);
        uint32_t size = f.error || !f.data ? 0 : f.size;
        g_write_all(fd, &size, sizeof size);
        if (size)
            g_write_all(fd, f.data, size);
        if (f.data)
            g_free(f.data);
        while (*p)
            p++;
    }
    static const uint32_t end = 0xffffffff;
    g_write_all(fd, &end, sizeof end);
    g_close(fd);
}
