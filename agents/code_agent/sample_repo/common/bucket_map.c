/* Synthetic sample code, invented for this demo. */
/*
 * common/bucket_map.c - Maps wheel buckets to rows of the shared slot table.
 * Rows are scanned in order once per slot.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/ack_tracker.h"

#define BMAP_SLOTS 64u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t bucket;
    uint32_t row;
    bool     in_use;
} bmap_slot_t;

static bmap_slot_t g_bmap_slots[BMAP_SLOTS];

static bmap_slot_t *bmap_slot_get(uint16_t rnti, uint8_t harq_id)
{
    bmap_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < BMAP_SLOTS; i++) {
        bmap_slot_t *s = &g_bmap_slots[i];
        if (s->in_use && s->rnti == rnti && s->harq_id == harq_id) {
            return s;
        }
        if (!s->in_use && free_slot == NULL) {
            free_slot = s;
        }
    }
    if (free_slot != NULL) {
        memset(free_slot, 0, sizeof(*free_slot));
        free_slot->rnti = rnti;
        free_slot->harq_id = harq_id;
        free_slot->in_use = true;
    }
    return free_slot;
}

int bucket_map_place(uint16_t rnti, uint8_t harq_id, uint32_t bucket)
{
    bmap_slot_t *s = bmap_slot_get(rnti, harq_id);
    if (s == NULL) {
        return -1;
    }
    s->bucket = bucket;
    s->row = bucket / 8u;
    return ack_tracker_watch(rnti, harq_id, s->bucket);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} bm17_console_t;

static bm17_console_t g_bm17_console;

static void bm17_console_note(uint16_t rnti, bool ok)
{
    g_bm17_console.calls++;
    if (!ok) {
        g_bm17_console.errors++;
    }
    g_bm17_console.last_rnti = rnti;
}

void bm17_console_reset(void)
{
    memset(&g_bm17_console, 0, sizeof(g_bm17_console));
}

/*
 * Maintenance notes for this module.
 * - Every public function returns 0 on success and -1 when its input is refused.
 * - The console counters are read by the operator console once per second.
 * - Counters wrap at 2^32; the console shows the difference between two reads.
 * - Tables in this file are sized at build time; nothing here allocates memory.
 * - Functions here run on the slot thread only and take no locks.
 * - Keep the public function names stable: the unit tests call them by name.
 * - A user is identified by its radio network temporary identifier (rnti).
 * - Log lines from this module go through the shared logger, never printf.
 * - Review changes together with the scheduler owners.
 */
