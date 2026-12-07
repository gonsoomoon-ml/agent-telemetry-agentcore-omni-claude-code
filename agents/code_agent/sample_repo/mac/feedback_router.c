/* Synthetic sample code, invented for this demo. */
/*
 * mac/feedback_router.c - Routes decoded ACK/NACK bits to the owning HARQ process.
 * Feedback for unknown users is dropped and counted.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/ue_lookup.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_ack_bits;
} fb_route_stats_t;

static fb_route_stats_t g_fb_route_stats;

static bool fb_route_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t ack_bits)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return ack_bits <= 3u;
}

uint32_t fb_route_rejected_count(void)
{
    return g_fb_route_stats.rejected;
}

int feedback_route(uint16_t rnti, uint8_t harq_id, uint32_t ack_bits)
{
    if (!fb_route_is_valid(rnti, harq_id, ack_bits)) {
        g_fb_route_stats.rejected++;
        return -1;
    }
    g_fb_route_stats.accepted++;
    g_fb_route_stats.last_ack_bits = ack_bits;
    return ue_lookup_find(rnti, harq_id, ack_bits);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} fr4_console_t;

static fr4_console_t g_fr4_console;

static void fr4_console_note(uint16_t rnti, bool ok)
{
    g_fr4_console.calls++;
    if (!ok) {
        g_fr4_console.errors++;
    }
    g_fr4_console.last_rnti = rnti;
}

void fr4_console_reset(void)
{
    memset(&g_fr4_console, 0, sizeof(g_fr4_console));
}

uint32_t fr4_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_fr4_console.calls;
    case 1u:
        return g_fr4_console.errors;
    default:
        return g_fr4_console.last_rnti;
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
