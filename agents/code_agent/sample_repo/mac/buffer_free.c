/* Synthetic sample code, invented for this demo. */
/*
 * mac/buffer_free.c - Marks the soft buffer of a process as free from a given slot.
 * The buffer is reused by the next block of the same process.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "common/event_loop.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_slot;
} bfree_stats_t;

static bfree_stats_t g_bfree_stats;

static bool bfree_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return slot <= 1048575u;
}

uint32_t bfree_rejected_count(void)
{
    return g_bfree_stats.rejected;
}

int buffer_free_mark(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    if (!bfree_is_valid(rnti, harq_id, slot)) {
        g_bfree_stats.rejected++;
        return -1;
    }
    g_bfree_stats.accepted++;
    g_bfree_stats.last_slot = slot;
    return event_loop_post(rnti, harq_id, slot);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} bf20_console_t;

static bf20_console_t g_bf20_console;

static void bf20_console_note(uint16_t rnti, bool ok)
{
    g_bf20_console.calls++;
    if (!ok) {
        g_bf20_console.errors++;
    }
    g_bf20_console.last_rnti = rnti;
}

void bf20_console_reset(void)
{
    memset(&g_bf20_console, 0, sizeof(g_bf20_console));
}

uint32_t bf20_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_bf20_console.calls;
    case 1u:
        return g_bf20_console.errors;
    default:
        return g_bf20_console.last_rnti;
    }
}

/*
 * Maintenance notes for this module.
 * - Every public function returns 0 on success and -1 when its input is refused.
 * - The console counters are read by the operator console once per second.
 * - Counters wrap at 2^32; the console shows the difference between two reads.
 * - Tables in this file are sized at build time; nothing here allocates memory.
 * - Functions here run on the slot thread only and take no locks.
 * - Keep the public function names stable: the unit tests call them by name.
 */
