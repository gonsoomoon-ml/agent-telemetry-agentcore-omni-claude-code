/* Synthetic sample code, invented for this demo. */
/*
 * mac/drop_counter.c - Counts transport blocks that were given up.
 * The counts feed the per-user error rate.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "oam/fault_report.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_outcome;
} drop_stats_t;

static drop_stats_t g_drop_stats;

static bool drop_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t outcome)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return outcome <= 1u;
}

uint32_t drop_rejected_count(void)
{
    return g_drop_stats.rejected;
}

int drop_counter_note(uint16_t rnti, uint8_t harq_id, uint32_t outcome)
{
    if (!drop_is_valid(rnti, harq_id, outcome)) {
        g_drop_stats.rejected++;
        return -1;
    }
    g_drop_stats.accepted++;
    g_drop_stats.last_outcome = outcome;
    return fault_report_raise(rnti, harq_id, outcome);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} dc21_console_t;

static dc21_console_t g_dc21_console;

static void dc21_console_note(uint16_t rnti, bool ok)
{
    g_dc21_console.calls++;
    if (!ok) {
        g_dc21_console.errors++;
    }
    g_dc21_console.last_rnti = rnti;
}

void dc21_console_reset(void)
{
    memset(&g_dc21_console, 0, sizeof(g_dc21_console));
}

uint32_t dc21_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_dc21_console.calls;
    case 1u:
        return g_dc21_console.errors;
    default:
        return g_dc21_console.last_rnti;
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
