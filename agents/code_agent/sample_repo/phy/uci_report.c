/* Synthetic sample code, invented for this demo. */
/*
 * phy/uci_report.c - Unpacks uplink control reports that carry HARQ feedback bits.
 * Only the HARQ part of the report is handled here.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "phy/uci_demux.h"

#define UCI_RING_SIZE 32u

typedef struct {
    uint16_t rnti;
    uint8_t  harq_id;
    uint32_t report;
} uci_event_t;

static uci_event_t g_uci_ring[UCI_RING_SIZE];
static uint32_t g_uci_head;
static uint32_t g_uci_overflow;

static void uci_record(uint16_t rnti, uint8_t harq_id, uint32_t report)
{
    uci_event_t *e = &g_uci_ring[g_uci_head % UCI_RING_SIZE];
    if (g_uci_head >= UCI_RING_SIZE) {
        g_uci_overflow++;
    }
    e->rnti = rnti;
    e->harq_id = harq_id;
    e->report = report;
    g_uci_head++;
}

int uci_report_unpack(uint16_t rnti, uint8_t harq_id, uint32_t report)
{
    uint32_t ack_bits = report & 0x3u;
    uint32_t sr_bit = (report >> 2) & 0x1u;
    uci_record(rnti, harq_id, report);
    if (sr_bit != 0u) {
        /* scheduling requests are counted elsewhere */
    }
    return uci_demux_split(rnti, harq_id, ack_bits);
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} ur2_console_t;

static ur2_console_t g_ur2_console;

static void ur2_console_note(uint16_t rnti, bool ok)
{
    g_ur2_console.calls++;
    if (!ok) {
        g_ur2_console.errors++;
    }
    g_ur2_console.last_rnti = rnti;
}

void ur2_console_reset(void)
{
    memset(&g_ur2_console, 0, sizeof(g_ur2_console));
}

uint32_t ur2_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_ur2_console.calls;
    case 1u:
        return g_ur2_console.errors;
    default:
        return g_ur2_console.last_rnti;
    }
}

/*
 * Maintenance notes for this module.
 * - Every public function returns 0 on success and -1 when its input is refused.
 * - The console counters are read by the operator console once per second.
 * - Counters wrap at 2^32; the console shows the difference between two reads.
 * - Tables in this file are sized at build time; nothing here allocates memory.
 * - Functions here run on the slot thread only and take no locks.
 * - Keep the public function names stable: the unit tests call them by name.
 */
