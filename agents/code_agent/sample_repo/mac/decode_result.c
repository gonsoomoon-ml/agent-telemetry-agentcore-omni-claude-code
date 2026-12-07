/* Synthetic sample code, invented for this demo. */
/*
 * mac/decode_result.c - Notes whether the receiver decoded the block, as told by the process state.
 * Only the last few results are kept for the operator console.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/nack_policy.h"

#define DRES_RING_SIZE 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t state;
} dres_event_t;

static dres_event_t g_dres_ring[DRES_RING_SIZE];
static uint32_t g_dres_head;
static uint32_t g_dres_overflow;

static void dres_record(uint16_t rnti, uint8_t harq_id, uint32_t state)
{
    dres_event_t *e = &g_dres_ring[g_dres_head % DRES_RING_SIZE];
    if (g_dres_head >= DRES_RING_SIZE) {
        g_dres_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->state = state;
    g_dres_head++;
}

int decode_result_note(uint16_t rnti, uint8_t harq_id, uint32_t state)
{
    dres_record(rnti, harq_id, state);
    uint32_t decoded = (state == 0u) ? 1u : 0u;
    return nack_policy_decide(rnti, harq_id, state);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} dr8_console_t;

static dr8_console_t g_dr8_console;

static void dr8_console_note(uint16_t rnti, bool ok)
{
    g_dr8_console.calls++;
    if (!ok) {
        g_dr8_console.errors++;
    }
    g_dr8_console.last_rnti = rnti;
}

void dr8_console_reset(void)
{
    memset(&g_dr8_console, 0, sizeof(g_dr8_console));
}

uint32_t dr8_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_dr8_console.calls;
    case 1u:
        return g_dr8_console.errors;
    default:
        return g_dr8_console.last_rnti;
    }
}

/* Prints the counters on the operator console; does nothing without a printer. */
void dr8_console_dump(void (*print)(const char *line))
{
    if (print == NULL) {
        return;
    }
    print("console counters");
    print(g_dr8_console.errors == 0u ? "  no errors" : "  errors seen");
}

/*
 * Maintenance notes for this module.
 */
