/* Synthetic sample code, invented for this demo. */
/*
 * oam/cell_config.c - Applies operator configuration to a cell.
 * Settings that are not given fall back to the defaults.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "oam/config_store.h"

#define CFG_RING_SIZE 8u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t cell_id;
} cfg_event_t;

static cfg_event_t g_cfg_ring[CFG_RING_SIZE];
static uint32_t g_cfg_head;
static uint32_t g_cfg_overflow;

static void cfg_record(uint16_t rnti, uint8_t harq_id, uint32_t cell_id)
{
    cfg_event_t *e = &g_cfg_ring[g_cfg_head % CFG_RING_SIZE];
    if (g_cfg_head >= CFG_RING_SIZE) {
        g_cfg_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->cell_id = cell_id;
    g_cfg_head++;
}

int cell_config_apply(uint16_t rnti, uint8_t harq_id, uint32_t cell_id)
{
    cfg_record(rnti, harq_id, cell_id);
    uint32_t profile = (cell_id == 0u) ? 0u : 1u;
    return config_store_fetch(rnti, harq_id, profile);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} cc24_console_t;

static cc24_console_t g_cc24_console;

static void cc24_console_note(uint16_t rnti, bool ok)
{
    g_cc24_console.calls++;
    if (!ok) {
        g_cc24_console.errors++;
    }
    g_cc24_console.last_rnti = rnti;
}

void cc24_console_reset(void)
{
    memset(&g_cc24_console, 0, sizeof(g_cc24_console));
}

uint32_t cc24_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_cc24_console.calls;
    case 1u:
        return g_cc24_console.errors;
    default:
        return g_cc24_console.last_rnti;
    }
}

/* Prints the counters on the operator console; does nothing without a printer. */
void cc24_console_dump(void (*print)(const char *line))
{
    if (print == NULL) {
        return;
    }
    print("console counters");
    print(g_cc24_console.errors == 0u ? "  no errors" : "  errors seen");
}

/*
 * Maintenance notes for this module.
 */
