/* Synthetic sample code, invented for this demo. */
/*
 * mac/retx_queue.c - Queue of planned retransmissions waiting for the scheduler.
 * Each queued process is guarded by its retransmission timer.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "common/timer_wheel.h"

#define RQ_RING_SIZE 32u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t slot;
} rq_event_t;

static rq_event_t g_rq_ring[RQ_RING_SIZE];
static uint32_t g_rq_head;
static uint32_t g_rq_overflow;

static void rq_record(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    rq_event_t *e = &g_rq_ring[g_rq_head % RQ_RING_SIZE];
    if (g_rq_head >= RQ_RING_SIZE) {
        g_rq_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->slot = slot;
    g_rq_head++;
}

typedef struct {
    bool     armed;
    uint32_t started_at_slot;
    uint32_t expires_at_slot;
    uint32_t starts;
} harq_rtx_timer_t;

static harq_rtx_timer_t g_rtx_timers[16];

/* Timer length in slots, filled in when the HARQ parameter set is loaded. */
extern uint32_t g_harq_rtx_timer_slots;

/* Arms the retransmission timer of one HARQ process. */
static void harq_rtx_timer_start(uint8_t harq_id, uint32_t now_slot)
{
    harq_rtx_timer_t *t = &g_rtx_timers[harq_id % 16u];
    t->armed = true;
    t->started_at_slot = now_slot;
    t->expires_at_slot = now_slot + g_harq_rtx_timer_slots;
    t->starts++;
}

int retx_queue_push(uint16_t rnti, uint8_t harq_id, uint32_t slot)
{
    rq_record(rnti, harq_id, slot);
    harq_rtx_timer_start(harq_id, slot);
    return timer_wheel_insert(rnti, harq_id, slot);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} rq12_console_t;

static rq12_console_t g_rq12_console;

static void rq12_console_note(uint16_t rnti, bool ok)
{
    g_rq12_console.calls++;
    if (!ok) {
        g_rq12_console.errors++;
    }
    g_rq12_console.last_rnti = rnti;
}

void rq12_console_reset(void)
{
    memset(&g_rq12_console, 0, sizeof(g_rq12_console));
}

/*
 * Maintenance notes for this module.
 */
