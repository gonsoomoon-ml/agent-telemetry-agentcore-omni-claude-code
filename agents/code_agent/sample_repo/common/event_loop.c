/* Synthetic sample code, invented for this demo. */
/*
 * common/event_loop.c - Slot event loop of the MAC task.
 * Posted events run once their slot is reached.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/timeout_dispatch.h"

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
    return timeout_dispatch_run(rnti, harq_id, slot);
}
