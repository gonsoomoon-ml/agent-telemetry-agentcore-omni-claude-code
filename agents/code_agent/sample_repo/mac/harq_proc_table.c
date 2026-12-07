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

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} hpt6_console_t;

static hpt6_console_t g_hpt6_console;

static void hpt6_console_note(uint16_t rnti, bool ok)
{
    g_hpt6_console.calls++;
    if (!ok) {
        g_hpt6_console.errors++;
    }
    g_hpt6_console.last_rnti = rnti;
}

void hpt6_console_reset(void)
{
    memset(&g_hpt6_console, 0, sizeof(g_hpt6_console));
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
