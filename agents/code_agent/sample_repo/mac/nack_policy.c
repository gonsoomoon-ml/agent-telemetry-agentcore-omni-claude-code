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
