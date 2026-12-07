/* Synthetic sample code, invented for this demo. */
/*
 * mac/proc_owner.c - Records which user owns each HARQ process entry.
 * An entry is claimed on the first feedback of a user.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/proc_state.h"

#define POWNER_SLOTS 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t bits;
    uint32_t owner;
    bool     in_use;
} powner_slot_t;

static powner_slot_t g_powner_slots[POWNER_SLOTS];

static powner_slot_t *powner_slot_get(uint16_t rnti, uint8_t harq_id)
{
    powner_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < POWNER_SLOTS; i++) {
        powner_slot_t *s = &g_powner_slots[i];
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

int proc_owner_claim(uint16_t rnti, uint8_t harq_id, uint32_t bits)
{
    powner_slot_t *s = powner_slot_get(rnti, harq_id);
    if (s == NULL) {
        return -1;
    }
    s->bits = bits;
    s->owner = (uint32_t)rnti;
    return proc_state_advance(rnti, harq_id, s->bits);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} po8_console_t;

static po8_console_t g_po8_console;

static void po8_console_note(uint16_t rnti, bool ok)
{
    g_po8_console.calls++;
    if (!ok) {
        g_po8_console.errors++;
    }
    g_po8_console.last_rnti = rnti;
}

void po8_console_reset(void)
{
    memset(&g_po8_console, 0, sizeof(g_po8_console));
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
