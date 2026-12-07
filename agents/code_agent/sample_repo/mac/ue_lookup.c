/* Synthetic sample code, invented for this demo. */
/*
 * mac/ue_lookup.c - Finds the user context of a radio network temporary identifier.
 * A user seen for the first time gets a free entry.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/harq_proc_table.h"

#define UE_LK_SLOTS 32u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t bits;
    uint32_t ue_index;
    bool     in_use;
} ue_lk_slot_t;

static ue_lk_slot_t g_ue_lk_slots[UE_LK_SLOTS];

static ue_lk_slot_t *ue_lk_slot_get(uint16_t rnti, uint8_t harq_id)
{
    ue_lk_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < UE_LK_SLOTS; i++) {
        ue_lk_slot_t *s = &g_ue_lk_slots[i];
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

int ue_lookup_find(uint16_t rnti, uint8_t harq_id, uint32_t bits)
{
    ue_lk_slot_t *s = ue_lk_slot_get(rnti, harq_id);
    if (s == NULL) {
        return -1;
    }
    s->bits = bits;
    s->ue_index = (uint32_t)(rnti & 0x1Fu);
    return proc_table_lookup(rnti, harq_id, s->bits);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} ul5_console_t;

static ul5_console_t g_ul5_console;

static void ul5_console_note(uint16_t rnti, bool ok)
{
    g_ul5_console.calls++;
    if (!ok) {
        g_ul5_console.errors++;
    }
    g_ul5_console.last_rnti = rnti;
}

void ul5_console_reset(void)
{
    memset(&g_ul5_console, 0, sizeof(g_ul5_console));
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
