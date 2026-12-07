/* Synthetic sample code, invented for this demo. */
/*
 * phy/uci_demux.c - Splits the feedback field of an uplink control report into its bits.
 * Reports with an unknown layout are rejected before routing.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/feedback_router.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_bits;
} demux_stats_t;

static demux_stats_t g_demux_stats;

static bool demux_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t bits)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return bits <= 3u;
}

uint32_t demux_rejected_count(void)
{
    return g_demux_stats.rejected;
}

int uci_demux_split(uint16_t rnti, uint8_t harq_id, uint32_t bits)
{
    if (!demux_is_valid(rnti, harq_id, bits)) {
        g_demux_stats.rejected++;
        return -1;
    }
    g_demux_stats.accepted++;
    g_demux_stats.last_bits = bits;
    return feedback_route(rnti, harq_id, bits);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} ud3_console_t;

static ud3_console_t g_ud3_console;

static void ud3_console_note(uint16_t rnti, bool ok)
{
    g_ud3_console.calls++;
    if (!ok) {
        g_ud3_console.errors++;
    }
    g_ud3_console.last_rnti = rnti;
}

void ud3_console_reset(void)
{
    memset(&g_ud3_console, 0, sizeof(g_ud3_console));
}

uint32_t ud3_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_ud3_console.calls;
    case 1u:
        return g_ud3_console.errors;
    default:
        return g_ud3_console.last_rnti;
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
