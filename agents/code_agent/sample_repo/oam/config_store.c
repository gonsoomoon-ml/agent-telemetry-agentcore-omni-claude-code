/* Synthetic sample code, invented for this demo. */
/*
 * oam/config_store.c - Keeps the configuration profiles the operator has sent.
 * A profile is fetched from here before its parameters are loaded.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "oam/param_loader.h"

#define CSTORE_SLOTS 4u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t profile;
    uint32_t version;
    bool     in_use;
} cstore_slot_t;

static cstore_slot_t g_cstore_slots[CSTORE_SLOTS];

static cstore_slot_t *cstore_slot_get(uint16_t rnti, uint8_t harq_id)
{
    cstore_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < CSTORE_SLOTS; i++) {
        cstore_slot_t *s = &g_cstore_slots[i];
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

int config_store_fetch(uint16_t rnti, uint8_t harq_id, uint32_t profile)
{
    cstore_slot_t *s = cstore_slot_get(rnti, harq_id);
    if (s == NULL) {
        return -1;
    }
    s->profile = profile;
    s->version = profile + 1u;
    return param_loader_load(rnti, harq_id, s->profile);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} cs25_console_t;

static cs25_console_t g_cs25_console;

static void cs25_console_note(uint16_t rnti, bool ok)
{
    g_cs25_console.calls++;
    if (!ok) {
        g_cs25_console.errors++;
    }
    g_cs25_console.last_rnti = rnti;
}

void cs25_console_reset(void)
{
    memset(&g_cs25_console, 0, sizeof(g_cs25_console));
}
