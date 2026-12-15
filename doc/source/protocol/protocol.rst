.. _protocol:

Protocol Support
================

AVL-AHB supports the AHB-Lite and AHB5 interfaces, as defined in Issue C of the AMBA AHB Protocol Specification, \
including all optional signals.

For full details see `AHB Documentation <https://developer.arm.com/documentation/ihi0033/latest/>`_.

.. note::

    Multi-Manager systems are built from an interconnect, which presents an AHB-Lite or AHB5 interface to each Manager. \
    The arbitration signals of the earlier AMBA 2 AHB are not part of the specification and are not supported.

.. list-table:: AHB Signal List
   :header-rows: 1
   :widths: 10 12 58 20

   * - Version
     - Signal Name
     - Description
     - Driven By
   * - AHB-Lite
     - HCLK
     - Bus clock; all signal timings are related to the rising edge.
     - Clock source
   * - AHB-Lite
     - HRESETn
     - Active-low bus reset.
     - Reset controller
   * - AHB-Lite
     - HADDR
     - Byte address of the transfer (ADDR_WIDTH bits).
     - Requester
   * - AHB-Lite
     - HBURST
     - Burst type: SINGLE, INCR, WRAP4/8/16 or INCR4/8/16. Optional (HBURST_WIDTH 0 or 3).
     - Requester
   * - AHB-Lite
     - HMASTLOCK
     - The transfer is part of a locked sequence.
     - Requester
   * - AHB-Lite
     - HPROT
     - Protection control. Optional: 4 bits, or 7 bits with Extended_Memory_Types (AHB5).
     - Requester
   * - AHB-Lite
     - HSIZE
     - Transfer size, 2^HSIZE bytes.
     - Requester
   * - AHB-Lite
     - HTRANS
     - Transfer type: IDLE, BUSY, NONSEQ or SEQ.
     - Requester
   * - AHB-Lite
     - HWDATA
     - Write data bus (DATA_WIDTH bits).
     - Requester
   * - AHB-Lite
     - HWRITE
     - Transfer direction; HIGH for write, LOW for read.
     - Requester
   * - AHB-Lite
     - HSELx
     - Subordinate select, one per Subordinate (HSEL_WIDTH bits).
     - Requester (decoder)
   * - AHB-Lite
     - HRDATA
     - Read data bus (DATA_WIDTH bits).
     - Completer
   * - AHB-Lite
     - HREADYOUT
     - Subordinate ready; driven LOW to insert wait states.
     - Completer
   * - AHB-Lite
     - HRESP
     - Transfer response; LOW for OKAY, HIGH for ERROR.
     - Completer
   * - AHB-Lite
     - HREADY
     - The previous transfer is complete. Combined from HREADYOUT by the multiplexor.
     - Testbench (multiplexor)
   * - AHB5
     - HNONSEC
     - Optional; the transfer is Non-secure (Secure_Transfers).
     - Requester
   * - AHB5
     - HEXCL
     - Optional; the transfer is part of an Exclusive access sequence (Exclusive_Transfers).
     - Requester
   * - AHB5
     - HMASTER
     - Optional; Manager identifier (Exclusive_Transfers, HMASTER_WIDTH bits).
     - Requester
   * - AHB5
     - HEXOKAY
     - Optional; the Exclusive Transfer succeeded (Exclusive_Transfers).
     - Completer
   * - AHB5
     - HWSTRB
     - Optional; write strobe, one bit per byte lane (Write_Strobes).
     - Requester
   * - AHB5
     - HAUSER
     - Optional; user-defined request attribute (USER_REQ_WIDTH bits).
     - Requester
   * - AHB5
     - HWUSER
     - Optional; user-defined write data attribute (USER_DATA_WIDTH bits).
     - Requester
   * - AHB5
     - HRUSER
     - Optional; user-defined read data attribute (USER_DATA_WIDTH bits).
     - Completer
   * - AHB5
     - HBUSER
     - Optional; user-defined response attribute (USER_RESP_WIDTH bits).
     - Completer
   * - AHB5
     - \*CHK
     - Optional; odd parity check signals for each signal group (Check_Type).
     - Driver of the covered signals

Properties
----------

AHB5 features are selected by interface properties. AVL-AHB uses the property names of the specification as interface parameters, \
see :ref:`configuration`.

.. list-table:: AHB5 Properties
   :header-rows: 1
   :widths: 25 75

   * - Property
     - Effect
   * - Extended_Memory_Types
     - HPROT is 7 bits wide. Selected by HPROT_WIDTH = 7.
   * - Secure_Transfers
     - Adds HNONSEC.
   * - Exclusive_Transfers
     - Adds HEXCL and HEXOKAY, and HMASTER when HMASTER_WIDTH is not 0.
   * - Write_Strobes
     - Adds HWSTRB.
   * - Check_Type
     - Odd_Parity_Byte_All adds the parity check signals.
   * - Endian, Stable_Between_Clock, Multi_Copy_Atomicity
     - No signals are added. These describe the system and do not change the behaviour of the VIP. \
       The memory completer is little-endian.

Protocol Checks
---------------

The :doc:`monitor </components/monitor>` checks the bus against the rules of the specification, including:

- Alignment of HADDR to HSIZE, and HSIZE no wider than the data bus.
- Burst addressing, constant control signals within a burst, burst length and the 1KB boundary.
- BUSY only within a burst, and the transfer type and address changes permitted during wait states.
- The two-cycle ERROR response, and a zero wait state OKAY response to IDLE and BUSY transfers.
- Exclusive Transfer restrictions and HEXOKAY signaling.
- Permitted HPROT memory types (Extended_Memory_Types).
- HTRANS IDLE and HREADYOUT HIGH during reset.
- Parity of every check signal while its check enable is true.
