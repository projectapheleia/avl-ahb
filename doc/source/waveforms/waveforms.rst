.. _waveforms:

Waveforms
=========

The waveforms are taken from the examples.

AHB-Lite Bursts
---------------

Bursts with BUSY transfers inserted by the requester and wait states inserted by the completer. \
The WRAP8 burst of halfwords wraps from 0xbc7e to 0xbc70, and is cancelled by the requester after an ERROR response.

.. image:: /images/ahb_lite_burst.png

AHB-Lite ERROR Response
-----------------------

The two-cycle ERROR response. The requester cancels the rest of the INCR16 burst by driving IDLE in the second cycle.

.. image:: /images/ahb_lite_error.png

AHB5 Exclusive Access
---------------------

An Exclusive read and write that succeed. A second Exclusive read succeeds, but its Exclusive write fails because HMASTER 2 \
writes the location in between.

.. image:: /images/ahb5_exclusive.png
