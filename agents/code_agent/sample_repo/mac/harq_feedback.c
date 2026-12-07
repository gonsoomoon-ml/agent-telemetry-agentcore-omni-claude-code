/* Synthetic sample code, invented for this demo. */
/*
 * mac/harq_feedback.c - Entry point for HARQ feedback words from the physical layer.
 * Checks the word and passes it to the report decoder.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "phy/uci_report.h"

typedef struct {
    uint32_t accepted;
    uint32_t rejected;
    uint32_t last_feedback_word;
} harq_fb_stats_t;

static harq_fb_stats_t g_harq_fb_stats;

static bool harq_fb_is_valid(uint16_t rnti, uint8_t harq_id, uint32_t feedback_word)
{
    if (rnti == 0u || rnti > 0xFFF0u) {
        return false;
    }
    if (harq_id >= 16u) {
        return false;
    }
    return feedback_word <= 16777215u;
}

uint32_t harq_fb_rejected_count(void)
{
    return g_harq_fb_stats.rejected;
}

int harq_feedback_handle(uint16_t rnti, uint8_t harq_id, uint32_t feedback_word)
{
    if (!harq_fb_is_valid(rnti, harq_id, feedback_word)) {
        g_harq_fb_stats.rejected++;
        return -1;
    }
    g_harq_fb_stats.accepted++;
    g_harq_fb_stats.last_feedback_word = feedback_word;
    return uci_report_unpack(rnti, harq_id, feedback_word);
}
