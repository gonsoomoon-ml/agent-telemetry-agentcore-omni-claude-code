/* Synthetic sample code, invented for this demo. */
/*
 * sched/ul_scheduler.c - Uplink scheduler: grants uplink resources.
 * Grants are given in round-robin order.
 */
#include <stdint.h>

#define UL_MAX_USERS 64u

static uint32_t g_next_user;
static uint32_t g_grants[UL_MAX_USERS];

uint32_t ul_scheduler_grant(uint32_t slot)
{
    uint32_t user = g_next_user % UL_MAX_USERS;
    g_grants[user]++;
    g_next_user++;
    (void)slot;
    return user;
}

uint32_t ul_scheduler_grants_of(uint32_t user)
{
    return (user < UL_MAX_USERS) ? g_grants[user] : 0u;
}
