/* Synthetic sample code, invented for this demo. */
/*
 * common/timer_wheel.c - Hashed timer wheel shared by the MAC timers.
 * Entries are placed in the bucket of their due slot.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/ack_tracker.h"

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
    return ack_tracker_watch(rnti, harq_id, entry->bucket);
}
