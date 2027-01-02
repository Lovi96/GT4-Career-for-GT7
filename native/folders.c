/*
 * GT4 Career: a folder of its own for every event in the directory of World Circuits.
 *
 * GT7 has 48 types of folders, one for each of its own. The mod adds more (gt4_halls.py: FOLDER_TYPES). The game only offers the races
 * of types that the save has as opened; the new ones are added to what it reads from the save, never to the save itself.
 *
 * A folder's page and tile find their races by the number of the picture on them. GT7's races all have a picture of their
 * own, but ours share some, and then the first race with that picture took the place of the right one. So the list of a folder's
 * pictures gives the places of its races in the table instead (ROW + place), and the search for a picture understands these
 * (hook_frame and hook_by_frame in endurance_resume.S).
 */
#include <stdint.h>

typedef struct { void *allocator; char *begin, *end, *room; } List; /* a std::vector */

#pragma GCC visibility push(hidden)
extern void g_push(List *list, const int32_t *value);

/* the types of folders that the save has as opened, on their way to the list of open races. A finished book opens the folder of
 * its event, so some of ours can be among them. */
void fd_types(List *types) {
    for (int32_t type = 49; type <= FOLDER_LAST; type++) {
        const int32_t *at = (const int32_t *)types->begin, *end = (const int32_t *)types->end;
        while (at != end && *at != type) at++;
        if (at == end)
            g_push(types, &type);
    }
}
