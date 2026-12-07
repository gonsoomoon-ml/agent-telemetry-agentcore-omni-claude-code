/* Synthetic sample code, invented for this demo. */
/*
 * mac/proc_release.c - Releases the buffers of a finished HARQ process.
 * A release is prepared first and done at the end of the slot.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "common/event_loop.h"

#define REL_RING_SIZE 16u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t bucket;
} rel_event_t;

static rel_event_t g_rel_ring[REL_RING_SIZE];
static uint32_t g_rel_head;
static uint32_t g_rel_overflow;

static void rel_record(uint16_t rnti, uint8_t harq_id, uint32_t bucket)
{
    rel_event_t *e = &g_rel_ring[g_rel_head % REL_RING_SIZE];
    if (g_rel_head >= REL_RING_SIZE) {
        g_rel_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->bucket = bucket;
    g_rel_head++;
}

int proc_release_prepare(uint16_t rnti, uint8_t harq_id, uint32_t bucket)
{
    rel_record(rnti, harq_id, bucket);
    uint32_t release_slot = bucket + 1u;
    return event_loop_post(rnti, harq_id, release_slot);
}
