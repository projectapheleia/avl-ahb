Quickstart Guide
================

This guide will help you get started with the AVL AHB library. It will show you how to install the library, compile and run the examples, \
and how to use the library in your own projects.

Before you start this guide, you should have a basic understanding of `AVL <https://avl-core.readthedocs.io/en/latest/>`_.

In order to run the examples you will need to have installed:

- `Python <https://www.python.org/downloads/>`_

- An HDL simulator
    - If you haven't licensed a commercial HDL simulator `Verilator <https://www.veripool.org/verilator/>`_ is available as an open-source alternative.

- A waveform viewer
    - If you haven't licensed a commercial waveform viewer `GTKWave <https://gtkwave.sourceforge.net/>`_ is a popular open-source alternative.

It's also recommended that you have a basic understanding of the `cocotb <https://docs.cocotb.org/en/stable/>`_ framework.

AVL-AHB requires cocotb 2.0 or later.

Installing From pip
-------------------

.. code-block:: bash

    # Standard build
    pip install avl-ahb

    # Development build
    pip install avl-ahb[dev]

This will install the latest version of the library and all required dependencies.
If you want to install a specific version, you can specify the version number:

.. code-block:: bash

    pip install avl-ahb==0.1.0

Installing From Source
----------------------

AVL-AHB is available via `GitHub <https://github.com/projectapheleia/avl-ahb>`_.

All required libraries including cocotb are included in the pyproject.toml file.

.. code-block:: bash

    git clone https://github.com/projectapheleia/avl-ahb.git
    cd avl-ahb

    # Standard build
    pip install .

    # Development build
    pip install .[dev]

Or if you plan on editing the source code, you can install in editable mode:

.. code-block:: bash

    git clone https://github.com/projectapheleia/avl-ahb.git
    cd avl-ahb
    pip install --editable .[dev]

A script is provided to set up a Python virtual environment and install all dependencies for development.

.. code-block:: bash

    git clone https://github.com/projectapheleia/avl-ahb.git
    cd avl-ahb
    source avl-ahb.sh

This assumes you have a simulator and `Graphviz <https://graphviz.org/download/>`_ installed, to ensure all examples and documentation can be built out of the box.

Integration Notes
-----------------

Three things to know before connecting AVL-AHB to a design:

- **HREADY is connected by the testbench.** The completers drive HREADYOUT; HREADY is the multiplexor output. \
  With a single Subordinate connect it to HREADYOUT (see :ref:`configuration`).
- **The bus is sampled on the falling edge of HCLK.** The agent uses those values on the next rising edge. \
  Signals must settle before the falling edge and be stable until the rising edge, as they are when every output changes just after the rising edge.
- **Out of reset every signal must have a known value**, including data and sideband signals outside a transfer. \
  The monitor reports an X or Z as a violation and skips that cycle (see :ref:`monitor`).

Building The Docs
-----------------

.. code-block:: bash

    cd doc
    make html
    <browser> build/html/index.html

Running the Examples
--------------------

The examples are located in the examples directory. To run the examples, you will need to have an HDL simulator installed. \
avl-ahb.sh selects `Verilator <https://www.veripool.org/verilator/>`_ unless SIM is already set; otherwise set it with make sim SIM=verilator.

To run all examples:

.. code-block:: bash

    cd examples
    make sim

To clean up the examples:

.. code-block:: bash

    cd examples
    make clean

Alternatively, you can run each example individually:

.. code-block:: bash

    cd examples/ahb/ahb-lite
    make sim

All examples run with a fixed random seed, so a run can be repeated. To run with a different seed:

.. code-block:: bash

    make sim COCOTB_RANDOM_SEED=42

If using Verilator all examples generate `vcd <https://en.wikipedia.org/wiki/Value_change_dump>`_ files.

.. list-table:: Examples
   :header-rows: 1
   :widths: 25 75

   * - Example
     - Description
   * - ahb-lite
     - AHB-Lite random bursts with BUSY transfers, wait states and ERROR responses
   * - ahb-lite-minimal
     - AHB-Lite on an 8-bit bus without HBURST or HPROT, so every burst is undefined length
   * - ahb-lite-sram
     - The requester driving an RTL SRAM Subordinate, with read data checked by a scoreboard
   * - ahb5
     - AHB5 with every optional signal enabled, including exclusive transfers and parity
   * - directed
     - Directed reads, writes and bursts against the memory completer, including exclusive access sequences
   * - multi-completer
     - Three memory completers, each selected by its own HSEL
   * - ahb_dut_reset
     - Reset driven from the HDL, in time step 0 and in the middle of traffic
   * - protocol-checks
     - A faulty completer, showing the monitor detecting protocol and parity violations
