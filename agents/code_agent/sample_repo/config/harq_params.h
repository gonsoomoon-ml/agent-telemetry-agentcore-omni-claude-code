/* Synthetic sample code, invented for this demo. */
/*
 * config/harq_params.h - HARQ parameters of the MAC layer and their defaults.
 * Operators may override these per profile; the values below apply otherwise.
 */
#ifndef HARQ_PARAMS_H
#define HARQ_PARAMS_H

#include <stdint.h>

/* Number of HARQ processes per user in the downlink. */
#define HARQ_NUM_PROCESSES        16u

/* Retransmissions allowed before a transport block is dropped. */
#define HARQ_MAX_RETX             4u

/* Duration of the HARQ retransmission timer, in slots. */
#define HARQ_RTX_TIMER_SLOTS      8u

/* Limits accepted from operator configuration. */
#define HARQ_RTX_TIMER_SLOTS_MIN  2u
#define HARQ_RTX_TIMER_SLOTS_MAX  32u

/* Delay between the transport block and its feedback, in slots. */
#define HARQ_FEEDBACK_DELAY       4u

typedef struct {
    uint32_t num_processes;
    uint32_t max_retx;
    uint32_t rtx_timer_slots;
    uint32_t feedback_delay;
} harq_params_t;

static inline void harq_params_init_default(harq_params_t *p)
{
    p->num_processes = HARQ_NUM_PROCESSES;
    p->max_retx = HARQ_MAX_RETX;
    p->rtx_timer_slots = HARQ_RTX_TIMER_SLOTS;
    p->feedback_delay = HARQ_FEEDBACK_DELAY;
}

static inline uint32_t harq_params_clamp_timer(uint32_t slots)
{
    if (slots < HARQ_RTX_TIMER_SLOTS_MIN) {
        return HARQ_RTX_TIMER_SLOTS_MIN;
    }
    if (slots > HARQ_RTX_TIMER_SLOTS_MAX) {
        return HARQ_RTX_TIMER_SLOTS_MAX;
    }
    return slots;
}

/* Soft buffer kept per HARQ process, in kilobytes. */
#define HARQ_SOFT_BUFFER_KB       64u

/* Redundancy versions are sent in this order. */
#define HARQ_RV_SEQUENCE_LEN      4u

/* Blocks larger than this are split before they are sent, in bytes. */
#define HARQ_MAX_TB_BYTES         8448u

/* Feedback words older than this many slots are ignored. */
#define HARQ_FEEDBACK_MAX_AGE     16u

/* Users served by one HARQ entity. */
#define HARQ_MAX_USERS            64u

/* Profiles the operator may define for HARQ parameters. */
#define HARQ_MAX_PROFILES         4u

/*
 * Maintenance notes for this module.
 * - Every public function returns 0 on success and -1 when its input is refused.
 * - The console counters are read by the operator console once per second.
 * - Counters wrap at 2^32; the console shows the difference between two reads.
 * - Tables in this file are sized at build time; nothing here allocates memory.
 * - Functions here run on the slot thread only and take no locks.
 * - Keep the public function names stable: the unit tests call them by name.
 * - A user is identified by its radio network temporary identifier (rnti).
 * - Log lines from this module go through the shared logger, never printf.
 * - Review changes together with the scheduler owners.
 */

#endif /* HARQ_PARAMS_H */
