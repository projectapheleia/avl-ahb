# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Driver

import asyncio
import random

import avl
from cocotb.triggers import RisingEdge

from ._driver import Driver
from ._item import SequenceItem
from ._types import HResp, HTrans, active_lanes, lane_mask

_REQUEST_FIELDS = ["hsel", "haddr", "htrans", "hburst", "hsize", "hwrite", "hprot", "hmastlock", "hnonsec", "hexcl", "hmaster", "hauser"]
_RESPONSE_FIELDS = ["hrdata", "hexokay", "hruser", "hbuser"]


class CplDriver(Driver):

    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize the Completer Driver for the AHB agent.

        :param name: Name of the driver instance
        :type name: str
        :param parent: Parent component
        :type parent: Component
        """
        super().__init__(name, parent)

        self.idx = avl.Factory.get_variable(f"{self.get_full_name()}.idx", 0)
        """Index of the driver in the AHB interface (hsel), used to select the correct signals."""

        self._at_edge_ = False
        """The last drive() returned on the rising edge that ended its data phase"""

    async def reset(self) -> None:
        """
        Reset the driver by setting all signals to their default values.

        By default drives HREADYOUT HIGH, as required during reset, and 0's all other signals -
        can be overridden in subclasses to add randomization or other behavior.
        """

        self.i_f.set("hreadyout", 1)
        self.i_f.set("hresp", HResp.OKAY)
        for f in _RESPONSE_FIELDS:
            self.i_f.set(f, 0)

    def _claimed_(self) -> bool:
        """
        Has a transfer to another completer started its data phase on this rising edge

        The completers share the response signals, so only the completer that owns the data
        phase may drive them.

        :return: True if a transfer to a different hsel started its data phase
        :rtype: bool
        """
        try:
            if not self.i_f.get("hready") or self.i_f.get("htrans") not in (HTrans.NONSEQ, HTrans.SEQ):
                return False
            return bool(self.i_f.get("hsel") & ~(1 << self.idx))
        except ValueError:
            return False

    async def drive(self, item : SequenceItem) -> None:
        """
        Drive the data phase of a transfer.

        Wait states are inserted at the rate limit, then the transfer is completed with an
        OKAY or a two-cycle ERROR response. The write data is sampled when the transfer completes.

        :param item: The sequence item containing the values to drive
        :type item: SequenceItem
        """
        try:
            # Rate Limiter
            rate = self.rate_limit()
            while random.random() > rate:
                self.i_f.set("hreadyout", 0)
                self.i_f.set("hresp", HResp.OKAY)
                await RisingEdge(self.i_f.hclk)

            if item.get("hresp") == HResp.ERROR:
                # Two-cycle ERROR response - HRDATA is driven to zero as recommended
                self.i_f.set("hreadyout", 0)
                self.i_f.set("hresp", HResp.ERROR)
                for f in _RESPONSE_FIELDS:
                    self.i_f.set(f, 0)
                await RisingEdge(self.i_f.hclk)
                self.i_f.set("hreadyout", 1)
            else:
                self.i_f.set("hreadyout", 1)
                self.i_f.set("hresp", HResp.OKAY)
                self.i_f.set("hexokay", item.get("hexokay"))
                self.i_f.set("hbuser", item.get("hbuser"))
                if item.get("hwrite"):
                    self.i_f.set("hrdata", 0)
                    self.i_f.set("hruser", 0)
                else:
                    self.i_f.set("hrdata", item.get("hrdata"))
                    self.i_f.set("hruser", item.get("hruser"))

            # Wait for the clock edge that completes the transfer
            await RisingEdge(self.i_f.hclk)
            self._at_edge_ = True

            if item.get("hwrite"):
                item.set("hwdata", self.i_f.get("hwdata"))
                item.set("hwstrb", self.i_f.get("hwstrb"))
                item.set("hwuser", self.i_f.get("hwuser"))
            await self.commit(item)

            # Clear the bus unless the next data phase belongs to another completer
            if not self._claimed_():
                await self.quiesce()

        except asyncio.CancelledError:
            raise
        except Exception:
            self.debug(f"Completer drive task for item was cancelled by reset:\n{item}")

    async def commit(self, item : SequenceItem) -> None:
        """
        Called when a transfer completes, once its write data has been sampled.

        Does nothing by default - overridden by completers that store write data.

        :param item: The completed transfer
        :type item: SequenceItem
        """
        pass

    def _selected_(self) -> bool:
        """
        Is a transfer to this completer starting its data phase on this rising edge

        :return: True if HREADY is HIGH, HTRANS is NONSEQ or SEQ and this completer is selected
        :rtype: bool
        """
        try:
            return bool(self.i_f.get("hready")) \
                and self.i_f.get("htrans") in (HTrans.NONSEQ, HTrans.SEQ) \
                and bool(self.i_f.get("hsel") & (1 << self.idx))
        except ValueError:
            return False

    async def get_next_item(self, item : SequenceItem = None) -> SequenceItem:
        """
        Get the next sequence item.

        Waits for an address phase selecting this completer to be accepted and returns it with
        an OKAY response and all response data 0. The address phase sampled on the edge that ended
        the previous data phase is checked before waiting for another edge.

        :param item: The previously interrupted item - not used by the completer
        :type item: SequenceItem, optional
        :return: The next sequence item
        :rtype: SequenceItem
        """

        at_edge = self._at_edge_
        self._at_edge_ = False

        while True:
            if not at_edge:
                await RisingEdge(self.i_f.hclk)
            at_edge = False

            if self.in_reset() or not self._selected_():
                continue

            next_item = SequenceItem(f"from_{self.name}", self)
            for f in _REQUEST_FIELDS:
                next_item.set(f, self.i_f.get(f))
            next_item.set("hresp", HResp.OKAY)
            for f in _RESPONSE_FIELDS:
                next_item.set(f, 0)

            return next_item


class CplRandomDriver(CplDriver):
    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize the Random Driver for the AHB agent.

        :param name: Name of the driver instance
        :type name: str
        :param parent: Parent component
        :type parent: Component
        """
        super().__init__(name, parent)

        self.error_rate = avl.Factory.get_variable(f"{self.get_full_name()}.error_rate", lambda : 0.1)
        """Probability of an ERROR response. lambda function (0.0 - 1.0)"""

        if not callable(self.error_rate):
            raise TypeError("error_rate must be a callable (lambda function) that returns a float between 0.0 and 1.0")

    async def get_next_item(self, item : SequenceItem = None) -> SequenceItem:
        """
        Get the next sequence item with randomization.

        In the random driver implementation, the item fields are randomized
        based on constraints from the sequence item. HRESP is ERROR at the error rate.
        """
        item = await super().get_next_item(item)

        hresp = int(random.random() < self.error_rate())
        item.add_constraint("_c_hresp_", lambda x, y=hresp : x == y, item.hresp)
        item.randomize_completion()

        return item

class CplMemoryDriver(CplDriver):
    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize the Memory Driver for the AHB agent.

        This driver completes transfers from a memory model, as a memory-mapped device would.

        By default accesses which miss the allocated range randomize the completion fields
        and are given an ERROR response. Memory contents persist across a bus reset.

        If Exclusive Transfers are supported an Exclusive Access Monitor is modelled, holding
        one reservation per HMASTER value.

        :param name: Name of the driver instance
        :type name: str
        :param parent: Parent component
        :type parent: Component
        """
        super().__init__(name, parent)
        self.memory = avl.Memory(width=self.i_f.DATA_WIDTH)
        self.memory.miss = lambda address : None

        # Add ranges to the memory if specified in the configuration
        self.ranges = avl.Factory.get_variable(f"{self.get_full_name()}.ranges", None)
        if self.ranges is not None:
            for r in self.ranges:
                self.memory.add_range(r[0], r[1])

        self.reservations = {}
        """Exclusive Access Monitor - (address, size) reserved by each HMASTER (0 when HMASTER is not present)"""

    def _line_(self, item : SequenceItem) -> tuple[int, int]:
        """
        Data bus aligned address and active byte lanes of a transfer

        :param item: The transfer
        :type item: SequenceItem
        :return: Aligned address and lane mask
        :rtype: tuple
        """
        haddr = int(item.get("haddr"))
        hsize = int(item.get("hsize"))
        return (self.memory._align_address_(haddr), active_lanes(haddr, hsize, self.i_f.STRB_WIDTH))

    async def get_next_item(self, item : SequenceItem = None) -> SequenceItem:
        """
        Get the next sequence item as if targeting a memory.

        In the memory driver implementation, reads return data from the memory if the address
        is valid. Writes are stored when the transfer completes (see commit()).

        In the event the address is not valid, the completion fields are randomized and an ERROR
        response is given, during which the response data is driven to zero.
        """
        item = await super().get_next_item(item)

        address, lanes = self._line_(item)

        if self.memory._check_address_(address):
            if item.get("hexcl", 0):
                key = item.get("hmaster", 0)
                target = (int(item.get("haddr")), int(item.get("hsize")))
                if item.get("hwrite"):
                    item.set("hexokay", int(self.reservations.get(key) == target))
                else:
                    self.reservations[key] = target
                    item.set("hexokay", 1)

            if not item.get("hwrite"):
                item.set("hrdata", self.memory.read(address) & lane_mask(lanes, self.i_f.STRB_WIDTH))
        else:
            item.add_constraint("_c_hresp_", lambda x: x == HResp.ERROR, item.hresp)
            item.randomize_completion()
        return item

    async def commit(self, item : SequenceItem) -> None:
        """
        Store the write data of a completed transfer.

        Only the active byte lanes are written, further masked by HWSTRB if present. A failed
        Exclusive write is not stored. A stored write clears every reservation overlapping its
        address and size, whatever HWSTRB.

        :param item: The completed transfer
        :type item: SequenceItem
        """
        if not item.get("hwrite") or item.get("hresp") == HResp.ERROR:
            return

        if item.get("hexcl", 0) and not item.get("hexokay", 0):
            return

        address, lanes = self._line_(item)
        strobe = lanes & item.get("hwstrb", lanes)
        self.memory.write(address, int(item.get("hwdata")), strobe=strobe)

        # Clear the reservations overlapping the address and size of the transfer
        haddr = int(item.get("haddr"))
        nbytes = 1 << int(item.get("hsize"))
        for key, (raddr, rsize) in list(self.reservations.items()):
            if raddr < haddr + nbytes and haddr < raddr + (1 << rsize):
                del self.reservations[key]

__all__ = ["CplDriver", "CplRandomDriver", "CplMemoryDriver"]
