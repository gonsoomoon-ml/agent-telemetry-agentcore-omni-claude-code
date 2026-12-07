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

#endif /* HARQ_PARAMS_H */
