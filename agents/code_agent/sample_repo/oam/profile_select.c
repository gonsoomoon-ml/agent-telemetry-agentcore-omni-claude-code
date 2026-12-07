/* Synthetic sample code, invented for this demo. */
/*
 * oam/profile_select.c - Picks the configuration profile that applies to a cell.
 * Cells without an operator choice use the default profile.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "oam/cell_config.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_cell_id;
} psel_stats_t;

static psel_stats_t g_psel_stats;

static bool psel_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t cell_id)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return cell_id <= 15u;
}

uint32_t psel_rejected_count(void)
{
    return g_psel_stats.rejected;
}

int profile_select_pick(uint16_t rnti, uint8_t harq_id, uint32_t cell_id)
{
    if (!psel_is_valid(rnti, harq_id, cell_id)) {
        g_psel_stats.rejected++;
        return -1;
    }
    g_psel_stats.accepted++;
    g_psel_stats.last_cell_id = cell_id;
    return cell_config_apply(rnti, harq_id, cell_id);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} ps23_console_t;

static ps23_console_t g_ps23_console;

static void ps23_console_note(uint16_t rnti, bool ok)
{
    g_ps23_console.calls++;
    if (!ok) {
        g_ps23_console.errors++;
    }
    g_ps23_console.last_rnti = rnti;
}

void ps23_console_reset(void)
{
    memset(&g_ps23_console, 0, sizeof(g_ps23_console));
}

uint32_t ps23_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_ps23_console.calls;
    case 1u:
        return g_ps23_console.errors;
    default:
        return g_ps23_console.last_rnti;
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
