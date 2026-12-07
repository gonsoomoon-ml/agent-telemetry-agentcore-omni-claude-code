/* Synthetic sample code, invented for this demo. */
/*
 * mac/rtx_expiry.c - Handles a retransmission timer that ran out.
 * Either schedules one more retransmission or gives up.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/ue_stats.h"

#define EXP_RING_SIZE 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t slot;
} exp_event_t;

static exp_event_t g_exp_ring[EXP_RING_SIZE];
static uint32_t g_exp_head;
static uint32_t g_exp_overflow;

static void exp_record(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    exp_event_t *e = &g_exp_ring[g_exp_head % EXP_RING_SIZE];
    if (g_exp_head >= EXP_RING_SIZE) {
        g_exp_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->slot = slot;
    g_exp_head++;
}

#define MAX_RETX 4u

static uint32_t g_retx_count[16];

/* Called when the retransmission timer expires without an acknowledgement. */
static uint32_t on_harq_rtx_timer_expiry(uint8_t harq_id)
{
    uint32_t *count = &g_retx_count[harq_id % 16u];
    if (*count >= MAX_RETX) {
        *count = 0u;
        return 1u; /* give up: the block is dropped */
    }
    (*count)++;
    return 0u; /* one more retransmission is queued */
}

int rtx_expiry_handle(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    exp_record(rnti, harq_id, slot);
    uint32_t outcome = on_harq_rtx_timer_expiry(harq_id);
    return ue_stats_add(rnti, harq_id, outcome);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} re19_console_t;

static re19_console_t g_re19_console;

static void re19_console_note(uint16_t rnti, bool ok)
{
    g_re19_console.calls++;
    if (!ok) {
        g_re19_console.errors++;
    }
    g_re19_console.last_rnti = rnti;
}

void re19_console_reset(void)
{
    memset(&g_re19_console, 0, sizeof(g_re19_console));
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
