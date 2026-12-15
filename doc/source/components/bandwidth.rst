.. _bandwidth:

AVL-AHB Bandwidth Monitor
=========================

.. inheritance-diagram:: avl_ahb._bandwidth
    :parts: 2


The :any:`Bandwidth <avl_ahb._bandwidth.Bandwidth>` module is a passive component connected to the :any:`Monitor <avl_ahb._monitor.Monitor>` item_export.

The user defines a time window, 1000 ns by default. During each window the bandwidth monitor tallies the number of bytes transferred during that period. \
Each transfer counts the bytes of its active byte lanes; writes with HWSTRB count only the strobed bytes. \
Transfers given an ERROR response are counted, as the measure is of bus activity.

.. code-block:: python

    avl.Factory.set_variable("*.agent.bandwidth.window_ns", 1000)

In the :any:`report_phase <avl_ahb._bandwidth.Bandwidth.report_phase>` a bar plot of the bandwidth over time is generated.

.. code-block:: python

    avl.Factory.set_variable("*.agent.cfg.has_bandwidth", True)

.. image:: /images/bandwidth.png
