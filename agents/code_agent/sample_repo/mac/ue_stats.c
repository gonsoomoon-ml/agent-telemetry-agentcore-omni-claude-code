/* Synthetic sample code, invented for this demo. */
/*
 * mac/ue_stats.c - Per-user statistics of delivered and lost blocks.
 * The operator console reads them once per second.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/drop_counter.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_outcome;
} ues_stats_t;

static ues_stats_t g_ues_stats;

static bool ues_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t outcome)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return outcome <= 1u;
}

uint32_t ues_rejected_count(void)
{
    return g_ues_stats.rejected;
}

int ue_stats_add(uint16_t rnti, uint8_t harq_id, uint32_t outcome)
{
    if (!ues_is_valid(rnti, harq_id, outcome)) {
        g_ues_stats.rejected++;
        return -1;
    }
    g_ues_stats.accepted++;
    g_ues_stats.last_outcome = outcome;
    return drop_counter_note(rnti, harq_id, outcome);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} us20_console_t;

static us20_console_t g_us20_console;

static void us20_console_note(uint16_t rnti, bool ok)
{
    g_us20_console.calls++;
    if (!ok) {
        g_us20_console.errors++;
    }
    g_us20_console.last_rnti = rnti;
}

void us20_console_reset(void)
{
    memset(&g_us20_console, 0, sizeof(g_us20_console));
}

uint32_t us20_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_us20_console.calls;
    case 1u:
        return g_us20_console.errors;
    default:
        return g_us20_console.last_rnti;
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
