/* Synthetic sample code, invented for this demo. */
/*
 * mac/proc_state.c - State machine of one HARQ process: idle, waiting, retransmitting.
 * Moves the process to its next state on each feedback.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/decode_result.h"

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
    return decode_result_note(rnti, harq_id, next_state);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} ps7_console_t;

static ps7_console_t g_ps7_console;

static void ps7_console_note(uint16_t rnti, bool ok)
{
    g_ps7_console.calls++;
    if (!ok) {
        g_ps7_console.errors++;
    }
    g_ps7_console.last_rnti = rnti;
}

void ps7_console_reset(void)
{
    memset(&g_ps7_console, 0, sizeof(g_ps7_console));
}

uint32_t ps7_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_ps7_console.calls;
    case 1u:
        return g_ps7_console.errors;
    default:
        return g_ps7_console.last_rnti;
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
 * - A user is identified by its radio network temporary identifier (rnti).
 */
