# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Driver

import random

import avl
import cocotb
from cocotb.triggers import FallingEdge, ReadWrite, RisingEdge

from ._driver import Driver
from ._item import SequenceItem
from ._types import HResp, HTrans, burst_beats, next_address

_ADDRESS_FIELDS = ["hsel", "haddr", "hburst", "hsize", "hwrite", "hprot", "hmastlock", "hnonsec", "hexcl", "hmaster", "hauser"]
_RESPONSE_FIELDS = ["hrdata", "hresp", "hexokay", "hruser", "hbuser"]


class ReqDriver(Driver):

    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize the Requester Driver for the AHB agent.

        The driver is pipelined: the address phase of a transfer is driven during the data phase
        of the previous one. An item is marked "done" when its address phase is accepted, which
        lets the sequence provide the next item, and "response" when its data phase completes.
        A cancelled item has both events set and cancelled set to True.

        :param name: Name of the driver instance
        :type name: str
        :param parent: Parent component
        :type parent: Component
        """
        super().__init__(name, parent)

        self.burst_rate = avl.Factory.get_variable(f"{self.get_full_name()}.burst_rate", lambda : 1.0)
        """Rate of beats within a burst - callable returning a probability (0.0 - 1.0), default 1.0. Each cycle a BUSY is inserted with probability 1 - rate"""

        self.cancel_on_error = avl.Factory.get_variable(f"{self.get_full_name()}.cancel_on_error", lambda : True)
        """Cancel the remainder of a burst after an ERROR response - callable returning a bool, default True"""

        if not callable(self.burst_rate):
            raise TypeError("burst_rate must be a callable (lambda function) that returns a float between 0.0 and 1.0")

        if not callable(self.cancel_on_error):
            raise TypeError("cancel_on_error must be a callable (lambda function) that returns a bool")

        # Pipeline state
        self._addr_item_ = None
        """Transfer in the address phase (None for IDLE or BUSY)"""
        self._addr_trans_ = HTrans.IDLE
        """Transfer type currently driven"""
        self._data_item_ = None
        """Transfer in the data phase"""
        self._pending_ = None
        """Item taken from the sequencer but not yet driven"""
        self._last_ = None
        """Last transfer driven in the current burst (None when no burst is open)"""
        self._beats_ = 0
        """Beats driven in the current burst"""
        self._busy_ = 0
        """Consecutive BUSY cycles driven while waiting for the sequence"""
        self._locked_ = False
        """The last transfer driven was part of a locked sequence"""
        self._cancel_ = False
        """Discard the remaining beats of a cancelled burst"""
        self._error_ = False
        """First cycle of an ERROR response has been seen"""

    def idle(self) -> bool:
        """
        Is the requester idle

        :return: True when no transfer is in flight and none is waiting to be driven
        :rtype: bool
        """
        return self._addr_item_ is None and self._data_item_ is None and self._pending_ is None and not len(self.seq_item_port)

    async def reset(self) -> None:
        """
        Reset the driver by setting all signals to their default values.

        By default drives IDLE and 0's all other signals - can be overridden in subclasses to add randomization or other behavior.
        """

        for f in [*_ADDRESS_FIELDS, "hwdata", "hwstrb", "hwuser"]:
            self.i_f.set(f, 0)
        self.i_f.set("htrans", HTrans.IDLE)

    async def quiesce(self) -> None:
        """
        Quiesce the driver by driving an IDLE transfer.
        This method is called whenever there is no transfer to drive.

        By default 0's all address and control signals.
        Can be overridden in subclasses to add randomization or other behavior.
        """

        for f in _ADDRESS_FIELDS:
            self.i_f.set(f, 0)
        self.i_f.set("htrans", HTrans.IDLE)

    def _drive_address_(self, item : SequenceItem, htrans : int, haddr : int | None = None) -> None:
        """
        Drive the address and control signals of a transfer.

        :param item: The item providing the address and control
        :type item: SequenceItem
        :param htrans: The transfer type to drive
        :type htrans: int
        :param haddr: Address to drive in place of the item address
        :type haddr: int, optional
        """
        for f in _ADDRESS_FIELDS:
            self.i_f.set(f, item.get(f))
        if haddr is not None:
            self.i_f.set("haddr", haddr)
        self.i_f.set("htrans", htrans)
        self._addr_trans_ = htrans

    async def _idle_(self) -> None:
        """
        Drive an IDLE transfer and close any open burst.
        """
        await self.quiesce()
        self._addr_trans_ = HTrans.IDLE
        self._last_ = None
        self._locked_ = False

    def _drop_(self, item : SequenceItem, reason : str) -> None:
        """
        Abandon a transfer, releasing the sequence waiting on it.

        :param item: The item to abandon
        :type item: SequenceItem
        :param reason: Reason reported in the log
        :type reason: str
        """
        item.cancelled = True
        item.set_event("done")
        item.set_event("response")
        self.debug(f"Requester transfer cancelled by {reason}:\n{item}")

    def _flush_(self, reason : str) -> None:
        """
        Abandon all transfers in flight and discard the rest of their burst.

        :param reason: Reason reported in the log
        :type reason: str
        """
        for item in [self._addr_item_, self._data_item_]:
            if item is not None:
                self._drop_(item, reason)
        self._addr_item_ = None
        self._data_item_ = None
        self._addr_trans_ = HTrans.IDLE
        self._last_ = None
        self._locked_ = False
        self._error_ = False

        # Beats not yet driven are discarded until the next NONSEQ
        self._cancel_ = True
        if self._pending_ is not None and int(self._pending_.htrans) == HTrans.SEQ:
            self._drop_(self._pending_, reason)
            self._pending_ = None

    def _fetch_(self) -> SequenceItem | None:
        """
        Get the next item without waiting.

        Items left over from a cancelled burst are discarded.

        :return: The next item, or None if the sequence has not provided one
        :rtype: SequenceItem or None
        """
        while True:
            if self._pending_ is None and len(self.seq_item_port):
                self._pending_ = self.seq_item_port.pop(0)

            if self._pending_ is None:
                return None

            if self._cancel_ and int(self._pending_.htrans) == HTrans.SEQ:
                self._drop_(self._pending_, "an earlier ERROR response or reset")
                self._pending_ = None
                continue

            self._cancel_ = False
            return self._pending_

    def _burst_open_(self) -> bool:
        """
        Is a burst in progress that must, or may, continue

        :return: True if the next transfer may be BUSY
        :rtype: bool
        """
        if self._last_ is None:
            return False
        beats = burst_beats(self._last_.get_burst())
        return beats is None or self._beats_ < beats

    def _issue_(self, item : SequenceItem) -> None:
        """
        Drive the address phase of a transfer from the sequence.

        :param item: The item to drive
        :type item: SequenceItem
        """
        htrans = int(item.htrans)
        if htrans == HTrans.SEQ and self._last_ is None:
            # The undefined length burst this beat belonged to has been closed - restart it
            self.warning(f"SEQ transfer outside a burst - driven as NONSEQ:\n{item}")
            item.htrans.value = HTrans.NONSEQ
            htrans = HTrans.NONSEQ

        self._drive_address_(item, htrans)
        self._addr_item_ = item
        self._pending_ = None
        self._last_ = item
        self._beats_ = 1 if htrans == HTrans.NONSEQ else self._beats_ + 1
        self._busy_ = 0
        self._locked_ = bool(item.get("hmastlock", 0))

    async def _next_address_(self, waited : bool) -> None:
        """
        Decide what to drive in the address phase.

        Called when the address phase is free (HREADY HIGH), or while an IDLE or BUSY is being
        driven during wait states. It can start a transfer from IDLE, continue a burst from BUSY,
        or close an undefined length burst that the sequence has stopped continuing.

        :param waited: The previous transfer is still in its data phase (HREADY LOW)
        :type waited: bool
        """
        item = self._fetch_()

        if item is None:
            if self._burst_open_():
                # Keep the burst open while waiting for the sequence. Undefined length bursts are
                # closed after a few cycles, fixed length bursts must be completed.
                beats = burst_beats(self._last_.get_burst())
                if beats is None and self._busy_ >= 16:
                    await self._idle_()
                elif not waited or self._addr_trans_ == HTrans.BUSY:
                    last = self._last_
                    self._drive_address_(last, HTrans.BUSY, next_address(int(last.haddr), int(last.hsize), last.get_burst()))
                    self._busy_ += 1
            elif not waited:
                await self._idle_()
            return

        if int(item.htrans) == HTrans.SEQ and self._last_ is not None:
            # Next beat of the current burst - insert BUSY transfers at the burst rate
            if random.random() > self.burst_rate():
                if not waited or self._addr_trans_ == HTrans.BUSY:
                    self._drive_address_(item, HTrans.BUSY)
                return
            self._issue_(item)
            return

        # First beat of a new burst
        if waited and self._addr_trans_ == HTrans.BUSY and self._last_ is not None and burst_beats(self._last_.get_burst()) is not None:
            # A fixed length burst cannot be left from BUSY
            return

        # It is recommended a locked sequence is followed by an IDLE transfer
        blocked = self._locked_

        if item.get("hexcl", 0) and self._data_item_ is not None and self._data_item_.get("hexcl", 0) \
                and item.get("hmaster", 0) == self._data_item_.get("hmaster", 0):
            # An Exclusive Transfer must not be issued during the data phase of an earlier one
            blocked = True

        if blocked or random.random() > self.rate_limit():
            if not waited or self._addr_trans_ == HTrans.BUSY:
                await self._idle_()
            return

        self._issue_(item)

    def _drive_data_(self) -> None:
        """
        Drive the write data for the transfer entering its data phase.
        """
        item = self._data_item_
        if item is not None and item.get("hwrite"):
            self.i_f.set("hwdata", item.get("hwdata"))
            self.i_f.set("hwstrb", item.get("hwstrb"))
            self.i_f.set("hwuser", item.get("hwuser"))
        else:
            self.i_f.set("hwdata", 0)
            self.i_f.set("hwstrb", 0)
            self.i_f.set("hwuser", 0)

    async def cycle(self) -> None:
        """
        Advance the pipeline by one clock cycle.

        Called after each rising edge of HCLK out of reset. The response is sampled before any
        signal is changed, the item events are set and the next address and data phases are
        driven once the sequence has had the chance to provide its next item.
        """
        hready = self.i_f.get("hready")
        hresp = self.i_f.get("hresp")

        if hready:
            # Data phase complete
            if self._data_item_ is not None:
                for f in _RESPONSE_FIELDS:
                    self._data_item_.set(f, self.i_f.get(f))
                self._data_item_.set_event("response")
                self._data_item_ = None
            self._error_ = False

            # Address phase accepted
            if self._addr_trans_ in (HTrans.NONSEQ, HTrans.SEQ):
                self._data_item_ = self._addr_item_
                self._data_item_.set_event("done")
            self._addr_item_ = None

            # Let the sequence provide the next item
            await ReadWrite()

            self._drive_data_()
            await self._next_address_(waited=False)

        elif hresp == HResp.ERROR:
            # First cycle of an ERROR response - optionally cancel the rest of the burst
            if not self._error_:
                self._error_ = True
                if self._addr_trans_ != HTrans.NONSEQ and self._burst_open_() and self.cancel_on_error():
                    if self._addr_item_ is not None:
                        self._drop_(self._addr_item_, "an ERROR response")
                        self._addr_item_ = None
                    self._cancel_ = True
                    await self._idle_()

        elif self._addr_trans_ in (HTrans.IDLE, HTrans.BUSY):
            await ReadWrite()
            await self._next_address_(waited=True)

    async def run_phase(self):
        """
        Run phase for the Requester Driver.

        Advances the pipeline every clock cycle. Transfers in flight when the bus is reset are
        abandoned along with the rest of their burst.
        """

        async def reset_on_falling_edge() -> None:
            while True:
                await FallingEdge(self.i_f.hresetn)
                await self.reset()

        await self.reset()
        cocotb.start_soon(reset_on_falling_edge())

        while True:
            await RisingEdge(self.i_f.hclk)
            if self.in_reset():
                self._flush_("reset")
                await self.reset()
                continue
            await self.cycle()

__all__ = ["ReqDriver"]
