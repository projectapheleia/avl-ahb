# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Requester Sequence

import random

import avl
from z3 import ULE, And

from ._item import SequenceItem
from ._types import HBurst, HTrans, active_lanes, burst_beats, next_address

_BURST_FIELDS = ["hsel", "hburst", "hsize", "hwrite", "hprot", "hmastlock", "hnonsec", "hmaster", "hauser"]


class ReqSequence(avl.Sequence):

    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize the sequence

        :param name: Name of the sequence
        :param parent: Parent component of the sequence
        """
        super().__init__(name, parent)

        self.i_f = avl.Factory.get_variable(f"{self.get_full_name()}.i_f", None)
        """Handle to interface - defines capabilities and parameters"""

        self.n_items = avl.Factory.get_variable(f"{self.get_full_name()}.n_items", 1)
        """Number of bursts in the sequence (default 1)"""

        self.ranges = avl.Factory.get_variable(f"{self.get_full_name()}.ranges", None)
        """Dictionary of {(hsel index, start, end) : weight} address ranges, end inclusive. start and end + 1 must be on a 1KB boundary (optional, default None)"""

        self.incr_beats = avl.Factory.get_variable(f"{self.get_full_name()}.incr_beats", lambda : random.randint(1, 16))
        """Number of beats in an undefined length (INCR) burst - callable, default a random 1 to 16. Limited to the 1KB boundary, and 1 for Exclusive Transfers"""

        if not callable(self.incr_beats):
            raise TypeError("incr_beats must be a callable (lambda function) that returns an int")

        if self.ranges is not None:
            for (_, lo, hi) in self.ranges.keys():
                if lo % 1024 or (hi + 1) % 1024:
                    raise ValueError(f"Range ({lo:#x}, {hi:#x}) must start and end on a 1KB boundary")

    async def _send_(self, item : SequenceItem, randomize : bool = True) -> SequenceItem:
        """
        Send an item to the driver

        Returns when the driver has accepted, or cancelled, the address phase of the item. Wait on
        the item's "response" event for the data phase to complete, and check cancelled before
        using the response.

        :param item: Item to send
        :param randomize: Randomize the item before sending (default True)
        :return: The item sent
        """

        await self.start_item(item)

        if randomize:
            item.randomize_request()

        await self.finish_item(item)

        return item

    def _beat_(self, first : SequenceItem, prev : SequenceItem) -> SequenceItem:
        """
        Create the next beat of a burst

        :param first: First beat of the burst
        :param prev: Previous beat of the burst
        :return: The next beat, with its address and control set
        """
        item = SequenceItem(f"from_{self.name}", self)
        for f in _BURST_FIELDS:
            item.set(f, first.get(f))
        item.set("htrans", HTrans.SEQ)
        item.set("haddr", next_address(int(prev.haddr), int(prev.hsize), prev.get_burst()))
        return item

    def _length_(self, first : SequenceItem) -> int:
        """
        Number of beats in the burst started by an item

        Undefined length bursts are limited so that they do not cross a 1KB boundary.

        :param first: First beat of the burst
        :return: Number of beats
        """
        beats = burst_beats(first.get_burst())
        if beats is not None:
            return beats
        if first.get("hexcl", 0):
            return 1
        nbytes = 1 << int(first.hsize)
        limit = (1024 - (int(first.haddr) & 0x3FF)) // nbytes
        return max(1, min(self.incr_beats(), limit))

    async def next(self) -> list[SequenceItem]:
        """
        Send the next burst in the sequence

        The first beat is randomized. The remaining beats follow its address and control, with
        random write data.

        :return: The beats sent
        """

        item = SequenceItem(f"from_{self.name}", self)
        item.add_constraint("_c_htrans_", lambda x: x == HTrans.NONSEQ, item.htrans)

        if self.ranges is not None:
            (hsel, lo, hi) = random.choices(list(self.ranges.keys()), weights=list(self.ranges.values()), k=1)[0]

            item.add_constraint("_c_hsel_", lambda x,y=hsel: x == int(1 << y), item.hsel)
            item.add_constraint("_c_haddr_", lambda x,y=lo,z=hi: And(ULE(y, x), ULE(x, z)), item.haddr)

        first = await self._send_(item, randomize=True)
        beats = [first]

        for _ in range(self._length_(first) - 1):
            beat = self._beat_(first, beats[-1])
            beat.randomize_data()
            beats.append(await self._send_(beat, randomize=False))

        return beats

    def _directed_(self, hwrite : int, haddr : int, **kwargs) -> SequenceItem:
        """
        Create the first beat of a directed transfer

        Fields not given take sensible defaults: the first select, a transfer the width of the
        data bus, HPROT of a privileged data access and the strobes of the active byte lanes.

        :param hwrite: Write (1) or read (0)
        :param haddr: Address
        :param kwargs: Keyword arguments to set on the item
        :return: The item
        """
        item = SequenceItem(f"from_{self.name}", self)
        item.set("hwrite", hwrite)
        item.set("haddr", haddr)
        item.set("hsel", 1)
        item.set("hsize", (self.i_f.STRB_WIDTH - 1).bit_length())
        item.set("hprot", 0b0011)
        item.set("htrans", HTrans.NONSEQ)

        for k,v in kwargs.items():
            if hasattr(item, k):
                item.set(k, v)

        if hwrite and "hwstrb" not in kwargs:
            item.set("hwstrb", active_lanes(haddr, int(item.hsize), self.i_f.STRB_WIDTH))
        return item

    async def _directed_burst_(self, hwrite : int, haddr : int, data : list[int], hburst : int | None, **kwargs) -> list[SequenceItem]:
        """
        Send a directed burst and wait for every beat to complete

        :param hwrite: Write (1) or read (0)
        :param haddr: Start address
        :param data: Write data for each beat (reads use the length only)
        :param hburst: Burst type, defaults to SINGLE, INCR4, INCR8 or INCR16 to match the length, otherwise INCR
        :param kwargs: Fields to set on the first beat. Later beats copy its address phase control, and hwstrb if given
        :return: The beats sent
        """
        if hburst is None:
            hburst = {1: HBurst.SINGLE, 4: HBurst.INCR4, 8: HBurst.INCR8, 16: HBurst.INCR16}.get(len(data), HBurst.INCR)

        first = self._directed_(hwrite, haddr, hburst=hburst, hwdata=data[0], **kwargs)
        beats = [await self._send_(first, randomize=False)]

        for d in data[1:]:
            beat = self._beat_(first, beats[-1])
            beat.set("hwdata", d)
            if hwrite:
                beat.set("hwstrb", kwargs.get("hwstrb", active_lanes(int(beat.haddr), int(beat.hsize), self.i_f.STRB_WIDTH)))
            beats.append(await self._send_(beat, randomize=False))

        for b in beats:
            await b.wait_on_event("response")
        return beats

    async def write(self, haddr : int, hwdata : int, **kwargs) -> SequenceItem:
        """
        Send a single write transfer and wait for it to complete

        :param haddr: Address
        :param hwdata: Write data
        :param kwargs: Keyword arguments to set on the item
        :return: The item sent
        """
        return (await self._directed_burst_(1, haddr, [hwdata], kwargs.pop("hburst", None), **kwargs))[0]

    async def read(self, haddr : int, **kwargs) -> SequenceItem:
        """
        Send a single read transfer and wait for it to complete

        :param haddr: Address
        :param kwargs: Keyword arguments to set on the item
        :return: The item sent, with the read data
        """
        return (await self._directed_burst_(0, haddr, [0], kwargs.pop("hburst", None), **kwargs))[0]

    async def write_burst(self, haddr : int, hwdata : list[int], hburst : int | None = None, **kwargs) -> list[SequenceItem]:
        """
        Send a write burst and wait for it to complete

        :param haddr: Start address
        :param hwdata: Write data for each beat
        :param hburst: Burst type, defaults to SINGLE, INCR4, INCR8 or INCR16 to match the length, otherwise INCR
        :param kwargs: Fields to set on the first beat. Later beats copy its address phase control, and hwstrb if given
        :return: The beats sent
        """
        return await self._directed_burst_(1, haddr, hwdata, hburst, **kwargs)

    async def read_burst(self, haddr : int, beats : int, hburst : int | None = None, **kwargs) -> list[SequenceItem]:
        """
        Send a read burst and wait for it to complete

        :param haddr: Start address
        :param beats: Number of beats
        :param hburst: Burst type, defaults to SINGLE, INCR4, INCR8 or INCR16 to match the length, otherwise INCR
        :param kwargs: Fields to set on the first beat. Later beats copy its address phase control, and hwstrb if given
        :return: The beats sent, with the read data
        """
        return await self._directed_burst_(0, haddr, [0] * beats, hburst, **kwargs)

    async def body(self) -> None:
        """
        Body of the sequence
        """

        self.info(f"Starting sequence {self.get_full_name()} with {self.n_items} bursts")
        for _ in range(self.n_items):
            await self.next()

__all__ = ["ReqSequence"]
