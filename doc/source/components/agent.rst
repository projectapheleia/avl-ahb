.. _agent:

AVL-AHB Agent
=============

.. inheritance-diagram:: avl_ahb._agent_cfg
    :parts: 1

.. inheritance-diagram:: avl_ahb._agent
    :parts: 1

Unlike many VIPs AVL-AHB does not contain an environment.

The AVL-AHB verification component is designed to be integrated easily into existing AVL environments, and \
as such an agent can be individually configured without a wider global environment.

The agent is composed of a requester and completer side, which can be used independently or together, and \
a number of non-directional passive components. The agent is configured by its :doc:`avl_ahb.AgentCfg </modules/avl_ahb._agent_cfg>`, \
set via the factory before the agent is created:

.. code-block:: python

    avl.Factory.set_variable("*.agent.cfg.has_requester", True)
    avl.Factory.set_variable("*.agent.cfg.num_completer", 1)
    avl.Factory.set_variable("*.agent.cfg.has_monitor", True)

Every option defaults to False, and num_completer to 0. Coverage, bandwidth and trace are only created with the monitor. \
num_completer must not be greater than HSEL_WIDTH.

.. note::

    The :doc:`avl_ahb.AgentCfg </modules/avl_ahb._agent_cfg>` does not configure the AHB bus itself, only the agent. \
    The bus configuration is done via the RTL interface (see :ref:`configuration` for more details.)

Sequence Items
--------------

A :any:`SequenceItem <avl_ahb._item.SequenceItem>` is a single AHB transfer - one beat of a burst. \
Only the fields of the signals present on the interface are created. Its constraints keep a randomized transfer legal: \
the address is aligned to the size, the size fits the data bus, fixed length incrementing bursts do not cross a 1KB boundary \
and HPROT is a permitted memory type. The order of the beats in a burst is the work of the sequence and the driver.

Sub-Components
--------------

.. toctree::
   :maxdepth: 1

   requester
   completer
   monitor
   bandwidth
   coverage
   trace
