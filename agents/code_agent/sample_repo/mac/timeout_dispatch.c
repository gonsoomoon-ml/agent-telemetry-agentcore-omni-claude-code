/* Synthetic sample code, invented for this demo. */
/*
 * mac/timeout_dispatch.c - Dispatches timeouts that fall due in the current slot.
 * Each due entry goes to the handler of its timer kind.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/rtx_expiry.h"

#define TMO_SLOTS 32u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t slot;
    uint32_t kind;
    bool     in_use;
} tmo_slot_t;

static tmo_slot_t g_tmo_slots[TMO_SLOTS];

static tmo_slot_t *tmo_slot_get(uint16_t rnti, uint8_t harq_id)
{
    tmo_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < TMO_SLOTS; i++) {
        tmo_slot_t *s = &g_tmo_slots[i];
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

int timeout_dispatch_run(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    tmo_slot_t *due = tmo_slot_get(rnti, harq_id);
    if (due == NULL) {
        return -1;
    }
    due->slot = slot;
    due->kind = 1u;
    return rtx_expiry_handle(rnti, harq_id, due->slot);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} td18_console_t;

static td18_console_t g_td18_console;

static void td18_console_note(uint16_t rnti, bool ok)
{
    g_td18_console.calls++;
    if (!ok) {
        g_td18_console.errors++;
    }
    g_td18_console.last_rnti = rnti;
}

void td18_console_reset(void)
{
    memset(&g_td18_console, 0, sizeof(g_td18_console));
}
