.. _requester:

AVL-AHB Requester
=================


The requester side of the AVL-AHB agent follows the standard AVL / UVM structure of sequence, sequencer and driver.

Request Sequence
----------------

.. inheritance-diagram:: avl_ahb._rsequence
    :parts: 1

A simple sequence is provided that generates a stream of random bursts.

The first beat of each burst is a randomized :any:`SequenceItem` with HTRANS of NONSEQ. \
The remaining beats are SEQ transfers that follow its address and control, with random write data. \
The length of an undefined length (INCR) burst is set by the incr_beats variable, a callable that defaults to a random length of 1 to 16 beats. \
It is limited so the burst does not cross a 1KB boundary, and Exclusive Transfers are always a single beat.

.. code-block:: python

    avl.Factory.set_variable("*.agent.rsqr.rseq.incr_beats", lambda: 8)

The number of bursts is defined by the n_items variable, which defaults to 1, but is expected to be overridden by the factory.

In addition a dictionary of ranges can be provided to define the address space for the sequence, weighted by the value of each entry. \
Each range selects a Subordinate (hsel index) and an address range, with the end address inclusive. \
The range must start and end on a 1KB boundary (start and end + 1 are multiples of 1024), as the specification requires of a Subordinate's address region. \
If not provided, the sequence will randomize the address along with all other variables of the item.

.. code-block:: python

    req_ranges = {
        (0, 0x0000, 0x03FF): 0.5,
        (1, 0x0400, 0x07FF): 0.5,
    }
    avl.Factory.set_variable("*.agent.rsqr.rseq.ranges", req_ranges)

As the item is parameterized, only the request side attributes present will be randomized.

For directed testcases the sequence provides :any:`ReqSequence.write`, :any:`ReqSequence.read`, :any:`ReqSequence.write_burst` \
and :any:`ReqSequence.read_burst`.

.. list-table:: Sequence Methods
   :header-rows: 1
   :widths: 25 25 50

   * - Method
     - Returns
     - Returns when
   * - next()
     - list of beats
     - The address phase of the last beat is accepted. Responses may still be outstanding - wait on each beat's "response" event.
   * - write(), read()
     - one item
     - The transfer has completed, with its response filled in.
   * - write_burst(), read_burst()
     - list of beats
     - Every beat has completed, with its response filled in.

A beat that was cancelled has cancelled set to True, and its response fields are not valid.

Fields not given to a directed method take these defaults: the first select (hsel of 1), a transfer the width of the data bus, \
HPROT of 0b0011 (privileged data access) and, for writes, the strobes of the active byte lanes. \
The values given are not randomized or checked, so use aligned addresses, keep incrementing bursts within 1KB and match the length \
of a fixed length burst. Data is positioned on the byte lanes of the full data bus, including for narrow transfers.

.. literalinclude:: ../../../examples/ahb/directed/cocotb/example.py
    :language: python
    :pyobject: DirectedSequence

The user is expected to extend the sequence for custom behavior.

Request driver
--------------

.. inheritance-diagram:: avl_ahb._rdriver
    :parts: 2

The request driver is pipelined. The address phase of each transfer is driven during the data phase of the previous one, \
so bursts and back-to-back transfers run without gaps.

An item is marked "done" when its address phase is accepted, which lets the sequence provide the next item, \
and "response" when its data phase completes and the response fields have been filled in. \
A cancelled item has both events set and cancelled set to True; its response fields are not valid.

The idle behaviour of the bus can be changed by overriding 2 methods:

- :any:`ReqDriver.reset` Action to be taken on bus reset. By default HTRANS is IDLE and all other request signals are set to 0.
- :any:`ReqDriver.quiesce` Action to be taken when there is no transfer to drive. By default an IDLE transfer with the address and control signals set to 0.

The driver also implements the following behaviour:

- A locked sequence is followed by an IDLE transfer, as the specification recommends.
- An Exclusive Transfer is not issued during the data phase of an earlier Exclusive Transfer from the same HMASTER.
- A fixed length burst that the sequence has not yet continued is held with BUSY transfers.
- Transfers in flight when the bus is reset are abandoned with the rest of their burst, and marked as cancelled.
- If a custom sequence stops providing the beats of an undefined length burst, the burst is ended with an IDLE after 16 BUSY transfers. \
  A later SEQ beat is driven as NONSEQ, with a warning.

Rate Control
~~~~~~~~~~~~

By setting the rate_limit variable in the :any:`ReqDriver` class, \
using a lambda function that returns a value between 0.0 and 1.0 the user can control the rate of starting bursts, i.e. the IDLE transfers between bursts.

The burst_rate variable controls the rate of beats within a burst. Each cycle the next beat is delayed by a BUSY transfer with a probability of 1 - burst_rate. \
Both default to 1.0.

.. code-block:: python

    avl.Factory.set_variable("*.agent.rdrv.rate_limit", lambda: 0.1)
    avl.Factory.set_variable("*.agent.rdrv.burst_rate", lambda: 0.8)

Error Response
~~~~~~~~~~~~~~

When a transfer is given an ERROR response the requester may cancel the remaining beats of the burst, \
driving IDLE during the two-cycle response, or continue the burst. Both are permitted by the specification. \
The choice is made by the cancel_on_error variable, a lambda function returning a bool, which defaults to cancelling.

.. code-block:: python

    avl.Factory.set_variable("*.agent.rdrv.cancel_on_error", lambda: False)

Cancelled beats are marked as cancelled. The next beat may already have been in its address phase when it was cancelled.
