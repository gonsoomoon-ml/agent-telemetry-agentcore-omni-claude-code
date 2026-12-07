/* Synthetic sample code, invented for this demo. */
/*
 * oam/param_loader.c - Loads the HARQ parameter set of a configuration profile.
 * Profile 0 uses the built-in defaults; other profiles start from them.
 */
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

#include "config/harq_params.h"

#define LOADER_PROFILES 4u

typedef struct {
    bool          loaded;
    uint32_t      loads;
    harq_params_t params;
} loader_profile_t;

static loader_profile_t g_profiles[LOADER_PROFILES];

/* Read by the HARQ timers of the MAC layer. */
uint32_t g_harq_rtx_timer_slots;

static loader_profile_t *loader_profile_get(uint32_t profile)
{
    if (profile >= LOADER_PROFILES) {
        return NULL;
    }
    return &g_profiles[profile];
}

uint32_t param_loader_load_count(uint32_t profile)
{
    loader_profile_t *p = loader_profile_get(profile);
    return (p == NULL) ? 0u : p->loads;
}

int param_loader_load(uint16_t rnti, uint8_t harq_id, uint32_t profile)
{
    loader_profile_t *p = loader_profile_get(profile);
    if (p == NULL || rnti == 0u) {
        return -1;
    }
    if (!p->loaded) {
        memset(&p->params, 0, sizeof(p->params));
        harq_params_init_default(&p->params);
        p->loaded = true;
    }
    g_harq_rtx_timer_slots = harq_params_clamp_timer(p->params.rtx_timer_slots);
    p->loads++;
    (void)harq_id;
    return 0;
}

/* Operator console: counters of this module since the last reset. */
typedef struct {
    uint32_t calls;
    uint32_t errors;
    uint32_t last_rnti;
} pl26_console_t;

static pl26_console_t g_pl26_console;

static void pl26_console_note(uint16_t rnti, bool ok)
{
    g_pl26_console.calls++;
    if (!ok) {
        g_pl26_console.errors++;
    }
    g_pl26_console.last_rnti = rnti;
}

void pl26_console_reset(void)
{
    memset(&g_pl26_console, 0, sizeof(g_pl26_console));
}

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
