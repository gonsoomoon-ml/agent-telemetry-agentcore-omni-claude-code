/* Synthetic sample code, invented for this demo. */
/*
 * mac/rv_select.c - Selects the redundancy version of the next transmission of a block.
 * Versions follow the fixed sequence of the cell.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/retx_planner.h"

#define RVS_RING_SIZE 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t rv;
} rvs_event_t;

static rvs_event_t g_rvs_ring[RVS_RING_SIZE];
static uint32_t g_rvs_head;
static uint32_t g_rvs_overflow;

static void rvs_record(uint16_t rnti, uint8_t harq_id, uint32_t rv)
{
    rvs_event_t *e = &g_rvs_ring[g_rvs_head % RVS_RING_SIZE];
    if (g_rvs_head >= RVS_RING_SIZE) {
        g_rvs_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->rv = rv;
    g_rvs_head++;
}

int rv_select_next(uint16_t rnti, uint8_t harq_id, uint32_t rv)
{
    rvs_record(rnti, harq_id, rv);
    uint32_t next_rv = (rv + 1u) % 4u;
    return retx_plan_build(rnti, harq_id, next_rv);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} rs12_console_t;

static rs12_console_t g_rs12_console;

static void rs12_console_note(uint16_t rnti, bool ok)
{
    g_rs12_console.calls++;
    if (!ok) {
        g_rs12_console.errors++;
    }
    g_rs12_console.last_rnti = rnti;
}

void rs12_console_reset(void)
{
    memset(&g_rs12_console, 0, sizeof(g_rs12_console));
}

uint32_t rs12_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_rs12_console.calls;
    case 1u:
        return g_rs12_console.errors;
    default:
        return g_rs12_console.last_rnti;
    }
}

/* Prints the counters on the operator console; does nothing without a printer. */
void rs12_console_dump(void (*print)(const char *line))
{
    if (print == NULL) {
        return;
    }
    print("console counters");
    print(g_rs12_console.errors == 0u ? "  no errors" : "  errors seen");
}

/*
 * Maintenance notes for this module.
 */
