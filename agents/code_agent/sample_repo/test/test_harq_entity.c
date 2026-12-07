/* Synthetic sample code, invented for this demo. */
/*
 * test/test_harq_entity.c - Unit tests for the downlink HARQ entity.
 */
#include <assert.h>
#include <stdint.h>

int dl_harq_on_feedback(uint16_t rnti, uint8_t harq_id, uint32_t feedback_word);

static void test_unknown_user_is_rejected(void)
{
    assert(dl_harq_on_feedback(0u, 0u, 1u) != 0);
}

static void test_ack_is_accepted(void)
{
    assert(dl_harq_on_feedback(100u, 1u, 1u) == 0);
}

int main(void)
{
    test_unknown_user_is_rejected();
    test_ack_is_accepted();
    return 0;
}
