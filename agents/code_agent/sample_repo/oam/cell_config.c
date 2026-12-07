/* Synthetic sample code, invented for this demo. */
/*
 * oam/cell_config.c - Applies operator configuration to a cell.
 * Settings that are not given fall back to the defaults.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "oam/param_loader.h"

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
    return param_loader_load(rnti, harq_id, profile);
}
