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

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} pr15_console_t;

static pr15_console_t g_pr15_console;

static void pr15_console_note(uint16_t rnti, bool ok)
{
    g_pr15_console.calls++;
    if (!ok) {
        g_pr15_console.errors++;
    }
    g_pr15_console.last_rnti = rnti;
}

void pr15_console_reset(void)
{
    memset(&g_pr15_console, 0, sizeof(g_pr15_console));
}

uint32_t pr15_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_pr15_console.calls;
    case 1u:
        return g_pr15_console.errors;
    default:
        return g_pr15_console.last_rnti;
    }
}

/* Prints the counters on the operator console; does nothing without a printer. */
void pr15_console_dump(void (*print)(const char *line))
{
    if (print == NULL) {
        return;
    }
    print("console counters");
    print(g_pr15_console.errors == 0u ? "  no errors" : "  errors seen");
}

/*
 * Maintenance notes for this module.
 */
