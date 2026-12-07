"""A small invented standard. Every text is made up for this demo and is not taken from any real standard."""

_NOTE = "SYNTHETIC-STD (invented for this demo, not a real standard). "

SPEC = {
    "retransmission timer": _NOTE
    + "Section 4.2. After a transmitter sends a block on a HARQ process, it starts the retransmission timer for that process. "
    "If an acknowledgement arrives before the timer runs out, the timer is stopped and the process is freed. "
    "If the timer expires, the transmitter treats the block as lost and schedules a retransmission. "
    "The timer duration is a configured number of slots, 8 by default, and may be set from 4 to 32.",
    "harq process count": _NOTE
    + "Section 4.1. A downlink entity keeps up to 16 HARQ processes. Each process holds one block at a time. "
    "A new block may use a process only after its previous block is acknowledged or dropped.",
    "acknowledgement feedback": _NOTE
    + "Section 4.3. The receiver answers each block with one acknowledgement bit: 1 for decoded, 0 for not decoded. "
    "Feedback is expected a fixed number of slots after the block, and a missing feedback counts as 0.",
    "maximum retransmissions": _NOTE
    + "Section 4.4. A block is retransmitted at most 4 times. After the last retransmission fails, the process drops "
    "the block, frees itself and reports the loss to the upper layer.",
    "soft combining": _NOTE
    + "Section 5.1. The receiver keeps the soft values of a block that failed to decode and combines them with the "
    "next retransmission of the same block. Combining stops when the block is decoded or dropped.",
    "new data indicator": _NOTE
    + "Section 5.2. Each grant carries a one-bit new data indicator. A toggled bit means a new block; "
    "an unchanged bit means a retransmission of the previous block on that process.",
    "scheduling grant": _NOTE
    + "Section 6.1. The scheduler sends a downlink grant that names the HARQ process, the resource blocks and the "
    "new data indicator. A retransmission uses the same resource size as the first transmission.",
}
