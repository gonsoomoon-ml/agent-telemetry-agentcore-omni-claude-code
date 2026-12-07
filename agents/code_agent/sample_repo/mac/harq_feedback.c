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

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} hf1_console_t;

static hf1_console_t g_hf1_console;

static void hf1_console_note(uint16_t rnti, bool ok)
{
    g_hf1_console.calls++;
    if (!ok) {
        g_hf1_console.errors++;
    }
    g_hf1_console.last_rnti = rnti;
}

void hf1_console_reset(void)
{
    memset(&g_hf1_console, 0, sizeof(g_hf1_console));
}

uint32_t hf1_console_read(uint32_t which)
{
    switch (which) {
    case 0u:
        return g_hf1_console.calls;
    case 1u:
        return g_hf1_console.errors;
    default:
        return g_hf1_console.last_rnti;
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
