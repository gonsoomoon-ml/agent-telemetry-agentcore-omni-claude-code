/* Synthetic sample code, invented for this demo. */
/*
 * sched/slot_budget.c - Reserves room in a future slot before a block is queued for it.
 * The scheduler reads the reservations when it builds the slot.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/retx_queue.h"

#define SBUD_SLOTS 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t slot;
    uint32_t reserved_prbs;
    bool     in_use;
} sbud_slot_t;

static sbud_slot_t g_sbud_slots[SBUD_SLOTS];

static sbud_slot_t *sbud_slot_get(uint16_t rnti, uint8_t harq_id)
{
    sbud_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < SBUD_SLOTS; i++) {
        sbud_slot_t *s = &g_sbud_slots[i];
        if (s->in_use && s->rnti == rnti && s->harq_id == harq_id) {
            return s;
        }
        if (!s->in_use && free_slot == NULL) {
            free_slot = s;
        }
    }
    if (free_slot != NULL) {
        memset(free_slot, 0, sizeof(*free_slot));
        free_slot->rnti = rnti;
        free_slot->harq_id = harq_id;
        free_slot->in_use = true;
    }
    return free_slot;
}

int slot_budget_reserve(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    sbud_slot_t *s = sbud_slot_get(rnti, harq_id);
    if (s == NULL) {
        return -1;
    }
    s->slot = slot;
    s->reserved_prbs = 12u;
    return retx_queue_push(rnti, harq_id, s->slot);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} sb11_console_t;

static sb11_console_t g_sb11_console;

static void sb11_console_note(uint16_t rnti, bool ok)
{
    g_sb11_console.calls++;
    if (!ok) {
        g_sb11_console.errors++;
    }
    g_sb11_console.last_rnti = rnti;
}

void sb11_console_reset(void)
{
    memset(&g_sb11_console, 0, sizeof(g_sb11_console));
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
 * - Log lines from this module go through the shared logger, never printf.
 * - Review changes together with the scheduler owners.
 */
