.. _configuration:

AVL-AHB Configuration
=====================

AVL-AHB is configured via the provided RTL interface.

The default interface does not contain any modports or clocking blocks to remain compatible with \
the majority of simulators.

If the user wishes to add directionality or timing to the interface, they can do so by \
modifying the avl_ahb.sv file.

Connecting the interface to the AHB bus should be done with standard assign statements.

All signals are included in the interface. HBURST and a 4-bit HPROT are enabled by default, the optional AHB5 signals are disabled. \
To enable or remove optional signals, the user must set the appropriate parameters in the interface. \
The property names of the AMBA specification have been used for the parameters.

.. list-table:: Interface Parameters
   :header-rows: 1
   :widths: 25 15 60

   * - Parameter
     - Default
     - Description
   * - VERSION
     - 3
     - 3 for AHB-Lite, 5 for AHB5. The optional AHB5 signals require 5.
   * - HSEL_WIDTH
     - 1
     - Number of Subordinate select signals.
   * - ADDR_WIDTH
     - 32
     - Width of HADDR.
   * - DATA_WIDTH
     - 32
     - Width of HWDATA and HRDATA: 8, 16, 32, 64, 128, 256, 512 or 1024.
   * - HBURST_WIDTH
     - 3
     - 3, or 0 to remove HBURST. Without HBURST every burst is undefined length (INCR).
   * - HPROT_WIDTH
     - 4
     - 4, 0 to remove HPROT, or 7 for Extended_Memory_Types (AHB5).
   * - HMASTER_WIDTH
     - 0
     - Width of HMASTER, 0 for none (requires Exclusive_Transfers).
   * - Secure_Transfers
     - 0
     - Adds HNONSEC.
   * - Exclusive_Transfers
     - 0
     - Adds HEXCL and HEXOKAY, and HMASTER when HMASTER_WIDTH is not 0.
   * - Write_Strobes
     - 0
     - Adds HWSTRB.
   * - Check_Type
     - "False"
     - "Odd_Parity_Byte_All" adds the parity check signals.
   * - USER_REQ_WIDTH
     - 0
     - Width of HAUSER.
   * - USER_DATA_WIDTH
     - 0
     - Width of HWUSER and HRUSER.
   * - USER_RESP_WIDTH
     - 0
     - Width of HBUSER.

Assertion checks for optional signals that are not included ensure they remain unchanged during simulation and therefore can \
be ignored by the user.

These assertion checks are deliberately implemented as initial blocks with $fatals in order to be supported on \
the widest range of simulators.


.. literalinclude:: ../../../avl_ahb/rtl/avl_ahb.sv
    :language: verilog

HREADY and HREADYOUT
--------------------

As in the specification, each completer drives HREADYOUT and the requester and completers observe HREADY. \
HREADY is the output of the multiplexor, so it must be connected by the testbench. \
When the interface connects a single subordinate, or the subordinates of an agent, HREADY is HREADYOUT:

.. code-block:: verilog

    assign ahb_if.hready = ahb_if.hreadyout;

    // With parity enabled
    assign ahb_if.hreadychk = ahb_if.hreadyoutchk;

Integrating with a Build Environment
------------------------------------

AVL-AHB comes with a tools utility :func:`avl_ahb._tools.get_verilog` to help integrate the library into your build environment.

This is exposed to the environment as the command line tool `avl-ahb-get-verilog` which prints the path of the RTL interface \
for use in a build.

An example of integrating with the cocotb build environment is shown below:

.. code-block:: makefile

    # HDL source files
    VERILOG_SOURCES      += $(shell avl-ahb-get-verilog)

    # include cocotb's make rules to take care of the simulator setup
    include $(shell cocotb-config --makefiles)/Makefile.sim


Connecting to the AVL Environment
---------------------------------

The recommended way to connect to the AVL environment is via the factory.

.. code-block:: python

    avl.Factory.set_variable("*.hdl", dut.ahb_if)

When the agent is created it will automatically use this factory setting to connect to the AHB interface.

Parameterization
----------------

The AVL environment automatically picks up the parameters (version, features and width) from the RTL interface. \
This ensures the AVL environment and HDL environment are always in sync.

Once connected the agent creates an internal :doc:`avl_ahb.Interface </modules/avl_ahb._interface>` object which is used to \
act as the physical interface to the AHB bus and share the parameters with the rest of the environment.

This internal interface is generated to serve 3 purposes:

    1. It looks up parameters and signals explicitly, as some simulators do not enumerate every member of an interface.
    2. It provides :any:`Interface.get` and :any:`Interface.set` methods to access the HDL with knowledge of which signals are present based on the configuration of the bus. \
       When parity is enabled :any:`Interface.set` also drives the check signal covering each signal.
    3. It samples the bus on the falling edge of HCLK and :any:`Interface.get` returns the sampled value, which the agent uses on the next rising edge. \
       This keeps the agent independent of the order in which a simulator updates signals at the rising edge. \
       It assumes signals settle before the falling edge and are stable until the rising edge, as they are when every output changes just after the rising edge.
