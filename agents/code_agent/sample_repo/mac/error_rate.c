/* Synthetic sample code, invented for this demo. */
/*
 * mac/error_rate.c - Keeps a sliding block error rate per user.
 * The link adaptation reads the rate when it picks a coding scheme.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/drop_counter.h"

#define ERATE_SLOTS 32u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t outcome;
    uint32_t window;
    bool     in_use;
} erate_slot_t;

static erate_slot_t g_erate_slots[ERATE_SLOTS];

static erate_slot_t *erate_slot_get(uint16_t rnti, uint8_t harq_id)
{
    erate_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < ERATE_SLOTS; i++) {
        erate_slot_t *s = &g_erate_slots[i];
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

int error_rate_update(uint16_t rnti, uint8_t harq_id, uint32_t outcome)
{
    erate_slot_t *s = erate_slot_get(rnti, harq_id);
    if (s == NULL) {
        return -1;
    }
    s->outcome = outcome;
    s->window = outcome * 100u;
    return drop_counter_note(rnti, harq_id, s->outcome);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} er27_console_t;

static er27_console_t g_er27_console;

static void er27_console_note(uint16_t rnti, bool ok)
{
    g_er27_console.calls++;
    if (!ok) {
        g_er27_console.errors++;
    }
    g_er27_console.last_rnti = rnti;
}

void er27_console_reset(void)
{
    memset(&g_er27_console, 0, sizeof(g_er27_console));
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
