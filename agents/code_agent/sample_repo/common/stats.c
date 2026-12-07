/* Synthetic sample code, invented for this demo. */
/*
 * common/stats.c - Counters exported to the operator console.
 */
#include <stdint.h>

#define STATS_COUNTERS 32u

static uint64_t g_counters[STATS_COUNTERS];

void stats_add(uint32_t id, uint64_t value)
{
    if (id < STATS_COUNTERS) {
        g_counters[id] += value;
    }
}

uint64_t stats_get(uint32_t id)
{
    return (id < STATS_COUNTERS) ? g_counters[id] : 0u;
}
