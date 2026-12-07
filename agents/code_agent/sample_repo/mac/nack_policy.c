/* Synthetic sample code, invented for this demo. */
/*
 * mac/nack_policy.c - Decides what to do after a negative acknowledgement.
 * Chooses between a retransmission and a fresh transmission.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/retx_planner.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_state;
} nack_pol_stats_t;

static nack_pol_stats_t g_nack_pol_stats;

static bool nack_pol_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t state)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return state <= 3u;
}

uint32_t nack_pol_rejected_count(void)
{
    return g_nack_pol_stats.rejected;
}

int nack_policy_decide(uint16_t rnti, uint8_t harq_id, uint32_t state)
{
    if (!nack_pol_is_valid(rnti, harq_id, state)) {
        g_nack_pol_stats.rejected++;
        return -1;
    }
    g_nack_pol_stats.accepted++;
    g_nack_pol_stats.last_state = state;
    uint32_t redundancy_version = (state == 2u) ? 2u : 0u;
    return retx_plan_build(rnti, harq_id, redundancy_version);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} np9_console_t;

static np9_console_t g_np9_console;

static void np9_console_note(uint16_t rnti, bool ok)
{
    g_np9_console.calls++;
    if (!ok) {
        g_np9_console.errors++;
    }
    g_np9_console.last_rnti = rnti;
}

void np9_console_reset(void)
{
    memset(&g_np9_console, 0, sizeof(g_np9_console));
}

uint32_t np9_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_np9_console.calls;
    case 1u:
        return g_np9_console.errors;
    default:
        return g_np9_console.last_rnti;
    }
}

/*
 * Maintenance notes for this module.
 * - Every public function returns 0 on success and -1 when its input is refused.
 * - The console counters are read by the operator console once per second.
 * - Counters wrap at 2^32; the console shows the difference between two reads.
 * - Tables in this file are sized at build time; nothing here allocates memory.
 * - Functions here run on the slot thread only and take no locks.
 */
