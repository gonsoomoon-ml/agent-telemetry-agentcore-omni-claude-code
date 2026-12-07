/* Synthetic sample code, invented for this demo. */
/*
 * mac/rtx_expiry.c - Handles a retransmission timer that ran out.
 * Either schedules one more retransmission or gives up.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/drop_counter.h"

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
    return drop_counter_note(rnti, harq_id, outcome);
}
