/* Synthetic sample code, invented for this demo. */
/*
 * phy/uci_report.c - Unpacks uplink control reports that carry HARQ feedback bits.
 * Only the HARQ part of the report is handled here.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "mac/feedback_router.h"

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
    return feedback_route(rnti, harq_id, ack_bits);
}
