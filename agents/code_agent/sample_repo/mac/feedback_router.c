/* Synthetic sample code, invented for this demo. */
/*
 * mac/feedback_router.c - Routes decoded ACK/NACK bits to the owning HARQ process.
 * Feedback for unknown users is dropped and counted.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/harq_proc_table.h"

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
    return proc_table_lookup(rnti, harq_id, ack_bits);
}
