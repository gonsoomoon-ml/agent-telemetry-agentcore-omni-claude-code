/* Synthetic sample code, invented for this demo. */
/*
 * mac/retx_planner.c - Builds the plan for one retransmission.
 * Picks the redundancy version and the earliest slot to use.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "sched/slot_budget.h"

#define RETX_PLAN_SLOTS 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t redundancy_version;
    uint32_t earliest_slot;
    bool     in_use;
} retx_plan_slot_t;

static retx_plan_slot_t g_retx_plan_slots[RETX_PLAN_SLOTS];

static retx_plan_slot_t *retx_plan_slot_get(uint16_t rnti, uint8_t harq_id)
{
    retx_plan_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < RETX_PLAN_SLOTS; i++) {
        retx_plan_slot_t *s = &g_retx_plan_slots[i];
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

int retx_plan_build(uint16_t rnti, uint8_t harq_id, uint32_t redundancy_version)
{
    retx_plan_slot_t *plan = retx_plan_slot_get(rnti, harq_id);
    if (plan == NULL) {
        return -1;
    }
    plan->redundancy_version = redundancy_version;
    plan->earliest_slot += 4u;
    return slot_budget_reserve(rnti, harq_id, plan->earliest_slot);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} rp10_console_t;

static rp10_console_t g_rp10_console;

static void rp10_console_note(uint16_t rnti, bool ok)
{
    g_rp10_console.calls++;
    if (!ok) {
        g_rp10_console.errors++;
    }
    g_rp10_console.last_rnti = rnti;
}

void rp10_console_reset(void)
{
    memset(&g_rp10_console, 0, sizeof(g_rp10_console));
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
