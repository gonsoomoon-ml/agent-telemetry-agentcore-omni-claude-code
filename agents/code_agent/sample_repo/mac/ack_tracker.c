/* Synthetic sample code, invented for this demo. */
/*
 * mac/ack_tracker.c - Tracks which HARQ processes still wait for an acknowledgement.
 * A positive acknowledgement ends the wait.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/proc_release.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_bucket;
} ack_trk_stats_t;

static ack_trk_stats_t g_ack_trk_stats;

static bool ack_trk_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t bucket)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return bucket <= 63u;
}

uint32_t ack_trk_rejected_count(void)
{
    return g_ack_trk_stats.rejected;
}

static bool g_waiting[16];
static bool g_acked[16];

void ack_tracker_mark_ack(uint8_t harq_id)
{
    g_acked[harq_id % 16u] = true;
}

/* Disarms the retransmission timer when the process is acknowledged. */
static void harq_rtx_timer_stop(uint8_t harq_id)
{
    g_waiting[harq_id % 16u] = false;
    g_acked[harq_id % 16u] = false;
}

int ack_tracker_watch(uint16_t rnti, uint8_t harq_id, uint32_t bucket)
{
    if (!ack_trk_is_valid(rnti, harq_id, bucket)) {
        g_ack_trk_stats.rejected++;
        return -1;
    }
    g_ack_trk_stats.accepted++;
    g_ack_trk_stats.last_bucket = bucket;
    g_waiting[harq_id % 16u] = true;
    if (g_acked[harq_id % 16u]) {
        harq_rtx_timer_stop(harq_id);
    }
    return proc_release_prepare(rnti, harq_id, bucket);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} at14_console_t;

static at14_console_t g_at14_console;

static void at14_console_note(uint16_t rnti, bool ok)
{
    g_at14_console.calls++;
    if (!ok) {
        g_at14_console.errors++;
    }
    g_at14_console.last_rnti = rnti;
}

void at14_console_reset(void)
{
    memset(&g_at14_console, 0, sizeof(g_at14_console));
}
