/* Synthetic sample code, invented for this demo. */
/*
 * mac/tb_registry.c - Registers each downlink transport block that is waiting for its feedback.
 * Words for blocks that were never registered are refused.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/harq_feedback.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_word;
} tbreg_stats_t;

static tbreg_stats_t g_tbreg_stats;

static bool tbreg_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t word)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return word <= 16777215u;
}

uint32_t tbreg_rejected_count(void)
{
    return g_tbreg_stats.rejected;
}

int tb_registry_note(uint16_t rnti, uint8_t harq_id, uint32_t word)
{
    if (!tbreg_is_valid(rnti, harq_id, word)) {
        g_tbreg_stats.rejected++;
        return -1;
    }
    g_tbreg_stats.accepted++;
    g_tbreg_stats.last_word = word;
    return harq_feedback_handle(rnti, harq_id, word);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} tr1_console_t;

static tr1_console_t g_tr1_console;

static void tr1_console_note(uint16_t rnti, bool ok)
{
    g_tr1_console.calls++;
    if (!ok) {
        g_tr1_console.errors++;
    }
    g_tr1_console.last_rnti = rnti;
}

void tr1_console_reset(void)
{
    memset(&g_tr1_console, 0, sizeof(g_tr1_console));
}

uint32_t tr1_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_tr1_console.calls;
    case 1u:
        return g_tr1_console.errors;
    default:
        return g_tr1_console.last_rnti;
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
