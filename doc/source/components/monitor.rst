.. _monitor:

AVL-AHB Monitor
===============

.. inheritance-diagram:: avl_ahb._monitor
    :parts: 2


The :any:`Monitor <avl_ahb._monitor.Monitor>` module is a passive component that observes the bus transfers and provides a way to collect and analyze the data.

Its behavior is as you would expect for any AVL or UVM monitor. It observes the bus signals and generates a :any:`SequenceItem` for each \
completed NONSEQ or SEQ transfer, passing it to the item_export for further processing.

.. code-block:: python

    avl.Factory.set_variable("*.agent.cfg.has_monitor", True)

Wait and Busy Cycles
--------------------

In addition to constructing the :any:`SequenceItem` from the observed bus activity, the monitor also counts:

- Wait cycles - the number of cycles in the data phase with HREADY LOW.
- Busy cycles - the number of BUSY transfers before the beat.

These can be used for coverage or latency analysis.

Protocol Checks
---------------

The monitor checks the bus against the rules of the specification (see :ref:`protocol`) on every rising edge of HCLK. \
Each violation is reported as an error, and the test is failed in the report phase if any were seen. \
Out of reset every signal must have a known value, including data and sideband signals outside a transfer. \
An X or Z is reported as a violation and the cycle is skipped. This is stricter than the specification, which leaves those signals undefined. \
With checks disabled no violation is reported, but a cycle with an unknown value is still skipped.

The checks can be disabled, and the number of violations reported before the rest are only counted can be changed:

.. code-block:: python

    avl.Factory.set_variable("*.agent.monitor.checks", False)
    avl.Factory.set_variable("*.agent.monitor.max_errors", 100)

The protocol-checks example shows the monitor detecting the violations of a faulty completer.
