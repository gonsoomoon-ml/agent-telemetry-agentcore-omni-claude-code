/* Synthetic sample code, invented for this demo. */
/*
 * mac/proc_state.c - State machine of one HARQ process: idle, waiting, retransmitting.
 * Moves the process to its next state on each feedback.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/nack_policy.h"

#define PSTATE_RING_SIZE 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t ack_bits;
} pstate_event_t;

static pstate_event_t g_pstate_ring[PSTATE_RING_SIZE];
static uint32_t g_pstate_head;
static uint32_t g_pstate_overflow;

static void pstate_record(uint16_t rnti, uint8_t harq_id, uint32_t ack_bits)
{
    pstate_event_t *e = &g_pstate_ring[g_pstate_head % PSTATE_RING_SIZE];
    if (g_pstate_head >= PSTATE_RING_SIZE) {
        g_pstate_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->ack_bits = ack_bits;
    g_pstate_head++;
}

int proc_state_advance(uint16_t rnti, uint8_t harq_id, uint32_t ack_bits)
{
    pstate_record(rnti, harq_id, ack_bits);
    uint32_t next_state = (ack_bits == 0x1u) ? 0u : 2u;
    if (next_state == 0u) {
        /* the process goes back to idle once its feedback is cleared */
    }
    return nack_policy_decide(rnti, harq_id, next_state);
}
