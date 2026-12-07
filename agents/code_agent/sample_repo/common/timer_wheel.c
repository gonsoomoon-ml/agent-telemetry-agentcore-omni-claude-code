/* Synthetic sample code, invented for this demo. */
/*
 * common/timer_wheel.c - Hashed timer wheel shared by the MAC timers.
 * Entries are placed in the bucket of their due slot.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "common/bucket_map.h"

#define WHEEL_SLOTS 64u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t due_slot;
    uint32_t bucket;
    bool     in_use;
} wheel_slot_t;

static wheel_slot_t g_wheel_slots[WHEEL_SLOTS];

static wheel_slot_t *wheel_slot_get(uint16_t rnti, uint8_t harq_id)
{
    wheel_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < WHEEL_SLOTS; i++) {
        wheel_slot_t *s = &g_wheel_slots[i];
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

int timer_wheel_insert(uint16_t rnti, uint8_t harq_id, uint32_t due_slot)
{
    wheel_slot_t *entry = wheel_slot_get(rnti, harq_id);
    if (entry == NULL) {
        return -1;
    }
    entry->due_slot = due_slot;
    entry->bucket = due_slot % WHEEL_SLOTS;
    return bucket_map_place(rnti, harq_id, entry->bucket);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} tw13_console_t;

static tw13_console_t g_tw13_console;

static void tw13_console_note(uint16_t rnti, bool ok)
{
    g_tw13_console.calls++;
    if (!ok) {
        g_tw13_console.errors++;
    }
    g_tw13_console.last_rnti = rnti;
}

void tw13_console_reset(void)
{
    memset(&g_tw13_console, 0, sizeof(g_tw13_console));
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
