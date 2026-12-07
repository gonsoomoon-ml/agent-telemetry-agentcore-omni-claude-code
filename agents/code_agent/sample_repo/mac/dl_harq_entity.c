/* Synthetic sample code, invented for this demo. */
/*
 * mac/dl_harq_entity.c - Downlink HARQ entity of the MAC layer.
 * Receives HARQ feedback for a downlink transport block and hands it on.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/harq_feedback.h"

#define DL_HARQ_SLOTS 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t last_feedback;
    uint32_t tb_bytes;
    bool     in_use;
} dl_harq_slot_t;

static dl_harq_slot_t g_dl_harq_slots[DL_HARQ_SLOTS];

static dl_harq_slot_t *dl_harq_slot_get(uint16_t rnti, uint8_t harq_id)
{
    dl_harq_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < DL_HARQ_SLOTS; i++) {
        dl_harq_slot_t *s = &g_dl_harq_slots[i];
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

int dl_harq_on_feedback(uint16_t rnti, uint8_t harq_id, uint32_t feedback_word)
{
    dl_harq_slot_t *slot = dl_harq_slot_get(rnti, harq_id);
    if (slot == NULL) {
        return -1;
    }
    slot->last_feedback = feedback_word;
    return harq_feedback_handle(rnti, harq_id, feedback_word);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} dhe0_console_t;

static dhe0_console_t g_dhe0_console;

static void dhe0_console_note(uint16_t rnti, bool ok)
{
    g_dhe0_console.calls++;
    if (!ok) {
        g_dhe0_console.errors++;
    }
    g_dhe0_console.last_rnti = rnti;
}

void dhe0_console_reset(void)
{
    memset(&g_dhe0_console, 0, sizeof(g_dhe0_console));
}

uint32_t dhe0_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_dhe0_console.calls;
    case 1u:
        return g_dhe0_console.errors;
    default:
        return g_dhe0_console.last_rnti;
    }
}
