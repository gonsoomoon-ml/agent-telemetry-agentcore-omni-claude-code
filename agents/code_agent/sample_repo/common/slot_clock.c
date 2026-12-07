/* Synthetic sample code, invented for this demo. */
/*
 * common/slot_clock.c - Aligns an event to the slot boundary of the cell.
 * Events posted between two boundaries run at the earlier one.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/timeout_dispatch.h"

#define SCLK_RING_SIZE 8u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t slot;
} sclk_event_t;

static sclk_event_t g_sclk_ring[SCLK_RING_SIZE];
static uint32_t g_sclk_head;
static uint32_t g_sclk_overflow;

static void sclk_record(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    sclk_event_t *e = &g_sclk_ring[g_sclk_head % SCLK_RING_SIZE];
    if (g_sclk_head >= SCLK_RING_SIZE) {
        g_sclk_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->slot = slot;
    g_sclk_head++;
}

int slot_clock_align(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    sclk_record(rnti, harq_id, slot);
    uint32_t aligned = slot - (slot % 2u);
    return timeout_dispatch_run(rnti, harq_id, aligned);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} sc17_console_t;

static sc17_console_t g_sc17_console;

static void sc17_console_note(uint16_t rnti, bool ok)
{
    g_sc17_console.calls++;
    if (!ok) {
        g_sc17_console.errors++;
    }
    g_sc17_console.last_rnti = rnti;
}

void sc17_console_reset(void)
{
    memset(&g_sc17_console, 0, sizeof(g_sc17_console));
}

uint32_t sc17_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_sc17_console.calls;
    case 1u:
        return g_sc17_console.errors;
    default:
        return g_sc17_console.last_rnti;
    }
}

/* Prints the counters on the operator console; does nothing without a printer. */
void sc17_console_dump(void (*print)(const char *line))
{
    if (print == NULL) {
        return;
    }
    print("console counters");
    print(g_sc17_console.errors == 0u ? "  no errors" : "  errors seen");
}

/*
 * Maintenance notes for this module.
 */
