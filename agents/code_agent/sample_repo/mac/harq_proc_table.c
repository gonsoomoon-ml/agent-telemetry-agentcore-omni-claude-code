/* Synthetic sample code, invented for this demo. */
/*
 * mac/harq_proc_table.c - Table of active HARQ processes per user.
 * Finds or creates the entry for one process id.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/proc_state.h"

#define PROC_TAB_SLOTS 64u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t ack_bits;
    uint32_t uses;
    bool     in_use;
} proc_tab_slot_t;

static proc_tab_slot_t g_proc_tab_slots[PROC_TAB_SLOTS];

static proc_tab_slot_t *proc_tab_slot_get(uint16_t rnti, uint8_t harq_id)
{
    proc_tab_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < PROC_TAB_SLOTS; i++) {
        proc_tab_slot_t *s = &g_proc_tab_slots[i];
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

int proc_table_lookup(uint16_t rnti, uint8_t harq_id, uint32_t ack_bits)
{
    proc_tab_slot_t *slot = proc_tab_slot_get(rnti, harq_id);
    if (slot == NULL) {
        return -1;
    }
    slot->ack_bits = ack_bits;
    slot->uses++;
    return proc_state_advance(rnti, harq_id, ack_bits);
}
