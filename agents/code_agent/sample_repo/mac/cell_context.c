/* Synthetic sample code, invented for this demo. */
/*
 * mac/cell_context.c - Per-cell context of the MAC layer.
 * Holds the settings every HARQ process of the cell shares.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "oam/profile_select.h"

#define CELL_CTX_SLOTS 4u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t outcome;
    uint32_t cell_id;
    bool     in_use;
} cell_ctx_slot_t;

static cell_ctx_slot_t g_cell_ctx_slots[CELL_CTX_SLOTS];

static cell_ctx_slot_t *cell_ctx_slot_get(uint16_t rnti, uint8_t harq_id)
{
    cell_ctx_slot_t *free_slot = NULL;
    for (uint32_t i = 0; i < CELL_CTX_SLOTS; i++) {
        cell_ctx_slot_t *s = &g_cell_ctx_slots[i];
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

int cell_context_get(uint16_t rnti, uint8_t harq_id, uint32_t outcome)
{
    cell_ctx_slot_t *ctx = cell_ctx_slot_get(rnti, harq_id);
    if (ctx == NULL) {
        return -1;
    }
    ctx->outcome = outcome;
    ctx->cell_id = (uint32_t)(rnti >> 12);
    return profile_select_pick(rnti, harq_id, ctx->cell_id);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} cc22_console_t;

static cc22_console_t g_cc22_console;

static void cc22_console_note(uint16_t rnti, bool ok)
{
    g_cc22_console.calls++;
    if (!ok) {
        g_cc22_console.errors++;
    }
    g_cc22_console.last_rnti = rnti;
}

void cc22_console_reset(void)
{
    memset(&g_cc22_console, 0, sizeof(g_cc22_console));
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
