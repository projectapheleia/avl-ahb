.. _completer:

AVL-AHB Completer
=================

.. inheritance-diagram:: avl_ahb._cdriver
    :parts: 2

The completer is a single reactive driver rather than a sequence, sequencer and driver. \
Override :any:`CplDriver.get_next_item` to choose the response and :any:`CplDriver.commit` to process completed writes.

The driver implements the legal protocol for the bus via 3 overridable methods:

- :any:`CplDriver.reset` Action to be taken on bus reset. By default HREADYOUT is HIGH, as the specification requires, and all other completion signals are set to 0.
- :any:`Driver.quiesce` Action to be taken between transfers. By default the same as reset.
- :any:`CplDriver.drive` Action of driving the data phase - wait states, then an OKAY or two-cycle ERROR response.

A single method is used to decide how to complete the request:

- :any:`CplDriver.get_next_item`

This method returns the transfer whose address phase has just been accepted, with the request side of the item already populated \
so that a decision can be made.

Write data is only on the bus in the data phase, so it is sampled when the transfer completes and passed to :any:`CplDriver.commit`.

Each :any:`CplDriver` must be configured with an index :any:`CplDriver.idx` that corresponds to the hsel signal of the AHB interface.
With one completer the agent creates cdrv with an index of 0. With more, it creates cdrv_0, cdrv_1 and so on, and assigns each the matching index. \
These are the names used in factory paths. The completers share the response signals; only the completer that owns the data phase drives them.

3 drivers are provided:

- :any:`CplDriver` - The default driver that completes the request with an OKAY response (protocol only - data values are left 0).
- :any:`CplRandomDriver` - Fully randomize the completion based on the :any:`SequenceItem` attributes, with ERROR responses at the error_rate.
- :any:`CplMemoryDriver` - Completes the request behaving as a memory device.

Rate Control
~~~~~~~~~~~~

By setting the rate_limit variable in the :any:`CplDriver` class, \
using a lambda function that returns a value between 0.0 and 1.0 the user can control the rate of driving HREADYOUT, i.e. the wait states. \
It defaults to 1.0, no wait states.

.. code-block:: python

    avl.Factory.set_variable("*.agent.cdrv.rate_limit", lambda: 0.1)

Random Completion Driver
------------------------

The random completion driver gives an ERROR response with the probability set by the error_rate variable, which defaults to 0.1.

.. code-block:: python

    avl.Factory.set_variable("*.agent.cdrv.error_rate", lambda: 0.05)

Memory Completion Driver
------------------------

The memory completion driver must be configured to support one or more address ranges. \
This is done by setting the ranges variable to a list of address ranges. \
The ranges are defined as tuples of (start, end) addresses, where end is exclusive.

.. code-block:: python

    avl.Factory.set_variable("*.agent.cdrv.ranges", [(0x0000, 0x1000), (0x4000, 0x5000)])

If the request is accessing a region supported by the memory driver:

- Writes will update the memory. Only the active byte lanes of the transfer are written, further masked by HWSTRB if supported.
- Reads will return the value stored in the memory on the active byte lanes.

If the request is accessing a region not supported by the memory driver, the driver will:

- Ignore writes.
- Randomize the completion fields.
- Return an ERROR response, during which the response data is driven to zero.

Memory that has not been written reads as zero. The memory, and any reservations, persist across a bus reset.

If Exclusive Transfers are supported the driver models an Exclusive Access Monitor, holding a reservation for each HMASTER (0 if HMASTER is not present):

- An Exclusive read sets the reservation and is given HEXOKAY.
- An Exclusive write succeeds, with HEXOKAY, only if its address and size match the reservation. A failed Exclusive write does not update the memory.
- A stored write clears every reservation that overlaps its address and size, whatever HWSTRB. A failed or ERROR write clears none.

This is easy to override in the :any:`CplMemoryDriver.get_next_item` and :any:`CplMemoryDriver.commit` methods.

Example
~~~~~~~

.. literalinclude:: ../../../examples/ahb/multi-completer/cocotb/example.py
    :language: python
