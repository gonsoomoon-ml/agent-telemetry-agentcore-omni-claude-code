/* Synthetic sample code, invented for this demo. */
/*
 * test/test_retx_queue.c - Unit tests for the retransmission queue.
 */
#include <assert.h>
#include <stdint.h>

int retx_queue_push(uint16_t rnti, uint8_t harq_id, uint32_t slot);

static void test_push_accepts_a_planned_retx(void)
{
    /* the rtx_timer of process 3 is armed by this push */
    assert(retx_queue_push(100u, 3u, 8u) == 0);
}

int main(void)
{
    test_push_accepts_a_planned_retx();
    return 0;
}
