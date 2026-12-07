/* Synthetic sample code, invented for this demo. */
/*
 * oam/fault_report.c - Raises an operator fault when a user loses too many blocks.
 * Faults are cleared by the operator console.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/cell_context.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_outcome;
} fault_stats_t;

static fault_stats_t g_fault_stats;

static bool fault_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t outcome)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return outcome <= 1u;
}

uint32_t fault_rejected_count(void)
{
    return g_fault_stats.rejected;
}

int fault_report_raise(uint16_t rnti, uint8_t harq_id, uint32_t outcome)
{
    if (!fault_is_valid(rnti, harq_id, outcome)) {
        g_fault_stats.rejected++;
        return -1;
    }
    g_fault_stats.accepted++;
    g_fault_stats.last_outcome = outcome;
    return cell_context_get(rnti, harq_id, outcome);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} fr29_console_t;

static fr29_console_t g_fr29_console;

static void fr29_console_note(uint16_t rnti, bool ok)
{
    g_fr29_console.calls++;
    if (!ok) {
        g_fr29_console.errors++;
    }
    g_fr29_console.last_rnti = rnti;
}

void fr29_console_reset(void)
{
    memset(&g_fr29_console, 0, sizeof(g_fr29_console));
}

uint32_t fr29_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_fr29_console.calls;
    case 1u:
        return g_fr29_console.errors;
    default:
        return g_fr29_console.last_rnti;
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
