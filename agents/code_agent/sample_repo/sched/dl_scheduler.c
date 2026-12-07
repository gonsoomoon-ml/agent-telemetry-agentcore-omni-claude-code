/* Synthetic sample code, invented for this demo. */
/*
 * sched/dl_scheduler.c - Downlink scheduler: picks users for each slot.
 * Retransmissions are served before new data.
 */
#include <stdint.h>
#include <stdbool.h>

#define SCHED_MAX_USERS 64u

typedef struct {
    uint16_t rnti;
    uint32_t queued_bytes;
    bool     has_retx;
} sched_user_t;

static sched_user_t g_users[SCHED_MAX_USERS];

int dl_scheduler_pick(uint32_t slot)
{
    int best = -1;
    for (uint32_t i = 0; i < SCHED_MAX_USERS; i++) {
        if (g_users[i].has_retx) {
            return (int)i;
        }
        if (g_users[i].queued_bytes > 0u && best < 0) {
            best = (int)i;
        }
    }
    (void)slot;
    return best;
}
