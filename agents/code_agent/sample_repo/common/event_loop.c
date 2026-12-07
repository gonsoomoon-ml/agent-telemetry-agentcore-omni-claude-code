/* Synthetic sample code, invented for this demo. */
/*
 * common/event_loop.c - Slot event loop of the MAC task.
 * Posted events run once their slot is reached.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "common/slot_clock.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_slot;
} evl_stats_t;

static evl_stats_t g_evl_stats;

static bool evl_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return slot <= 10240u;
}

uint32_t evl_rejected_count(void)
{
    return g_evl_stats.rejected;
}

int event_loop_post(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    if (!evl_is_valid(rnti, harq_id, slot)) {
        g_evl_stats.rejected++;
        return -1;
    }
    g_evl_stats.accepted++;
    g_evl_stats.last_slot = slot;
    return slot_clock_align(rnti, harq_id, slot);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} el16_console_t;

static el16_console_t g_el16_console;

static void el16_console_note(uint16_t rnti, bool ok)
{
    g_el16_console.calls++;
    if (!ok) {
        g_el16_console.errors++;
    }
    g_el16_console.last_rnti = rnti;
}

void el16_console_reset(void)
{
    memset(&g_el16_console, 0, sizeof(g_el16_console));
}

uint32_t el16_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_el16_console.calls;
    case 1u:
        return g_el16_console.errors;
    default:
        return g_el16_console.last_rnti;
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
