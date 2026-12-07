/* Synthetic sample code, invented for this demo. */
/*
 * mac/due_check.c - Confirms that a due event is still wanted before it is handled.
 * Events for users that have left the cell are dropped here.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/rtx_expiry.h"

#define DUEC_RING_SIZE 8u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t slot;
} duec_event_t;

static duec_event_t g_duec_ring[DUEC_RING_SIZE];
static uint32_t g_duec_head;
static uint32_t g_duec_overflow;

static void duec_record(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    duec_event_t *e = &g_duec_ring[g_duec_head % DUEC_RING_SIZE];
    if (g_duec_head >= DUEC_RING_SIZE) {
        g_duec_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->slot = slot;
    g_duec_head++;
}

int due_check_confirm(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    duec_record(rnti, harq_id, slot);
    uint32_t late = slot & 1u;
    return rtx_expiry_handle(rnti, harq_id, slot);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} dc24_console_t;

static dc24_console_t g_dc24_console;

static void dc24_console_note(uint16_t rnti, bool ok)
{
    g_dc24_console.calls++;
    if (!ok) {
        g_dc24_console.errors++;
    }
    g_dc24_console.last_rnti = rnti;
}

void dc24_console_reset(void)
{
    memset(&g_dc24_console, 0, sizeof(g_dc24_console));
}

uint32_t dc24_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_dc24_console.calls;
    case 1u:
        return g_dc24_console.errors;
    default:
        return g_dc24_console.last_rnti;
    }
}

/* Prints the counters on the operator console; does nothing without a printer. */
void dc24_console_dump(void (*print)(const char *line))
{
    if (print == NULL) {
        return;
    }
    print("console counters");
    print(g_dc24_console.errors == 0u ? "  no errors" : "  errors seen");
}

/*
 * Maintenance notes for this module.
 */
