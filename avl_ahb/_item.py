# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Sequence Item

from typing import Any

import avl
from z3 import ULE, And, BitVecRef, BoolRef, Extract, Implies, Or, ZeroExt

from ._types import HBurst, HTrans, burst_beats, hprot_legal


def _low_bits(x : Any, bits : int) -> Any:
    """
    Low bits of an address, widened so arithmetic on them cannot overflow

    :param x: Address, as an integer or a z3 bit vector
    :param bits: Number of low bits to keep
    :return: The low bits, as an integer or a 32-bit z3 bit vector
    """
    if isinstance(x, BitVecRef):
        if x.size() < 32:
            x = ZeroExt(32 - x.size(), x)
        else:
            x = Extract(31, 0, x)
    return x & ((1 << bits) - 1)


def _ule(x : Any, y : Any) -> Any:
    """
    Unsigned less than or equal - z3 compares bit vectors as signed with <=

    :param x: Left hand side, as an integer or a z3 bit vector
    :param y: Right hand side, as an integer or a z3 bit vector
    :return: The comparison
    """
    if isinstance(x, BitVecRef) or isinstance(y, BitVecRef):
        return ULE(x, y)
    return x <= y


def _c_hprot(x : Any) -> Any:
    """
    HPROT[6:2] must be one of the permitted memory types (Extended_Memory_Types)

    :param x: HPROT, as an integer or a z3 bit vector
    :return: The constraint
    """
    if not isinstance(x, BitVecRef):
        return hprot_legal(int(x))
    return Or(*[Extract(6, 2, x) == v for v in range(32) if hprot_legal(v << 2)])


class SequenceItem(avl.SequenceItem):
    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize the sequence item

        An item is a single AHB transfer (one beat of a burst). The address and control fields
        are sampled when the address phase is accepted, the write data and response fields when
        the data phase completes.

        :param name: Name of the sequence item
        :param parent: Parent component of the sequence item
        """
        super().__init__(name, parent)

        # Handle to interface - defines capabilities and parameters
        i_f = avl.Factory.get_variable(f"{self.get_full_name()}.i_f", None)

        self.hsel = avl.Logic(0, width=len(i_f.hsel), fmt=hex)
        """Select (1-hot)"""

        self.haddr = avl.Logic(0, width=len(i_f.haddr), fmt=hex)
        """Address"""

        self.htrans = avl.Logic(HTrans.NONSEQ, width=len(i_f.htrans), fmt=lambda x: HTrans(int(x)).name)
        """Transfer type (NONSEQ or SEQ)"""

        if hasattr(i_f, "hburst"):
            self.hburst = avl.Logic(HBurst.SINGLE, width=len(i_f.hburst), fmt=lambda x: HBurst(int(x)).name)
            """Burst type (optional - INCR when not present)"""

        self.hsize = avl.Logic(0, width=len(i_f.hsize), fmt=str)
        """Transfer size (2**hsize bytes)"""

        self.hwrite = avl.Logic(0, width=len(i_f.hwrite), fmt=str)
        """Write enable"""

        if hasattr(i_f, "hprot"):
            self.hprot = avl.Logic(0, width=len(i_f.hprot), fmt=hex)
            """Protection control (optional - 4 bits, or 7 bits with Extended_Memory_Types)"""

        self.hmastlock = avl.Logic(0, width=len(i_f.hmastlock), fmt=str)
        """Locked sequence"""

        if hasattr(i_f, "hnonsec"):
            self.hnonsec = avl.Logic(0, width=len(i_f.hnonsec), fmt=str)
            """Non-secure (optional AHB5 Secure_Transfers)"""

        if hasattr(i_f, "hexcl"):
            self.hexcl = avl.Logic(0, width=len(i_f.hexcl), fmt=str)
            """Exclusive transfer (optional AHB5 Exclusive_Transfers)"""

        if hasattr(i_f, "hmaster"):
            self.hmaster = avl.Logic(0, width=len(i_f.hmaster), fmt=hex)
            """Manager identifier (optional AHB5 Exclusive_Transfers)"""

        if hasattr(i_f, "hauser"):
            self.hauser = avl.Logic(0, width=len(i_f.hauser), fmt=hex)
            """User Request Sideband (optional AHB5)"""

        self.hwdata = avl.Logic(0, width=len(i_f.hwdata), fmt=hex)
        """Write data"""

        if hasattr(i_f, "hwstrb"):
            self.hwstrb = avl.Logic(0, width=len(i_f.hwstrb), fmt=hex)
            """Write strobe (optional AHB5 Write_Strobes)"""

        if hasattr(i_f, "hwuser"):
            self.hwuser = avl.Logic(0, width=len(i_f.hwuser), fmt=hex)
            """User Write Sideband (optional AHB5)"""

        self.hrdata = avl.Logic(0, width=len(i_f.hrdata), fmt=hex)
        """Read data"""

        self.hresp = avl.Logic(0, width=len(i_f.hresp), fmt=str)
        """Response (0 = OKAY, 1 = ERROR)"""

        if hasattr(i_f, "hexokay"):
            self.hexokay = avl.Logic(0, width=len(i_f.hexokay), fmt=str)
            """Exclusive okay (optional AHB5 Exclusive_Transfers)"""

        if hasattr(i_f, "hruser"):
            self.hruser = avl.Logic(0, width=len(i_f.hruser), fmt=hex)
            """User Read Sideband (optional AHB5)"""

        if hasattr(i_f, "hbuser"):
            self.hbuser = avl.Logic(0, width=len(i_f.hbuser), fmt=hex)
            """User Response Sideband (optional AHB5)"""

        # Constraints
        self.add_constraint("c_hsel_valid", lambda x : x != 0, self.hsel)
        self.add_constraint("c_hsel_1hot", lambda x : (x & (x-1) == 0), self.hsel)
        self.add_constraint("c_htrans", lambda x : Or(x == HTrans.NONSEQ, x == HTrans.SEQ), self.htrans)

        # Transfer size no wider than the data bus, address aligned to the size
        max_hsize = (i_f.STRB_WIDTH - 1).bit_length()
        self.add_constraint("c_hsize", lambda x : _ule(x, max_hsize), self.hsize)
        self.add_constraint("c_haddr_align",
                            lambda x, y : And(*[Implies(y == s, _low_bits(x, s) == 0) for s in range(max_hsize + 1)]),
                            self.haddr, self.hsize)

        if hasattr(self, "hburst"):
            # Incrementing bursts must not cross a 1KB boundary
            def c_1kb(x, y, z):
                terms = []
                for b in [HBurst.INCR4, HBurst.INCR8, HBurst.INCR16]:
                    for s in range(max_hsize + 1):
                        terms.append(Implies(And(y == b, z == s), _ule(_low_bits(x, 10) + burst_beats(b) * (1 << s), 1024)))
                return And(*terms)
            self.add_constraint("c_1kb", c_1kb, self.haddr, self.hburst, self.hsize)

        if hasattr(self, "hprot") and self.hprot.width == 7:
            self.add_constraint("c_hprot", _c_hprot, self.hprot)

        if hasattr(self, "hexcl"):
            if hasattr(self, "hburst"):
                self.add_constraint("c_hexcl_burst", lambda x, y : Implies(x == 1, Or(y == HBurst.SINGLE, y == HBurst.INCR)), self.hexcl, self.hburst)
            self.add_constraint("c_hexokay_hexcl", lambda x, y : Implies(x == 0, y == 0), self.hexcl, self.hexokay)
            self.add_constraint("c_hexokay_hresp", lambda x, y : Implies(x == 1, y == 0), self.hresp, self.hexokay)

        # Monitor only attributes used for debug and coverage
        self.wait_cycles = 0
        """Wait cycles - cycles in the data phase with HREADY low (monitor only)"""
        self.set_field_attributes("wait_cycles", compare=False)

        self.busy_cycles = 0
        """Busy cycles - BUSY transfers inserted before this beat (monitor only)"""
        self.set_field_attributes("busy_cycles", compare=False)

        # Requester only attributes
        self.cancelled = False
        """Cancelled - the transfer was abandoned after an ERROR response or a reset (requester only)"""
        self.set_field_attributes("cancelled", compare=False)

        # By default transpose to make more readable
        self.set_table_fmt(transpose=True)

    def set(self, name : str, value : int) -> None:
        """
        Set the value of a field in the sequence item - if it exists.

        :param name: Name of the field to set
        :param value: Value to set for the field
        """
        signal = getattr(self, name, None)
        if signal is not None:
            signal.value = value

    def get(self, name : str, default : Any = None) -> int:
        """
        Get the value of a field in the sequence item - if it exists.

        :param name: Name of the field to get
        :param default: Default value to return if the field does not exist
        :return: Value of the field or default value
        """
        signal = getattr(self, name, None)
        if signal is not None:
            return signal.value
        return default

    def post_randomize(self) -> None:
        """
        Clear the write strobes of a read, as the specification recommends.

        Done after randomization rather than as a constraint, which would bias the solver
        towards writes. Strobes of the inactive byte lanes of a write are left random,
        which the specification permits.
        """
        super().post_randomize()
        if hasattr(self, "hwstrb") and not self.hwrite:
            self.hwstrb.value = 0

    def get_burst(self) -> int:
        """
        Burst type of the transfer

        Interfaces without HBURST perform undefined length (INCR) bursts.

        :return: Burst type
        :rtype: int
        """
        return int(self.get("hburst", HBurst.INCR))

    def randomize_request(self, hard: list[BoolRef] = None, soft: list[BoolRef] = None) -> None:
        """
        Randomize the request fields of the sequence item.
        """
        for f in ["hrdata", "hresp", "hexokay", "hruser", "hbuser"]:
            if hasattr(self, f):
                getattr(self, f)._auto_random_ = False

        self.randomize(hard=hard, soft=soft)

        for f in ["hrdata", "hresp", "hexokay", "hruser", "hbuser"]:
            if hasattr(self, f):
                getattr(self, f)._auto_random_ = True

    def randomize_data(self, hard: list[BoolRef] = None, soft: list[BoolRef] = None) -> None:
        """
        Randomize only the write data fields of the sequence item.

        Used for the beats of a burst that follow the first, whose address and control are fixed
        by the first beat.
        """
        fields = ["hwdata", "hwstrb", "hwuser"]
        saved = {}
        for k, v in self.__dict__.items():
            if isinstance(v, avl.Logic) and k not in fields:
                saved[k] = v._auto_random_
                v._auto_random_ = False

        self.randomize(hard=hard, soft=soft)

        for k, v in saved.items():
            getattr(self, k)._auto_random_ = v

    def randomize_completion(self, hard: list[BoolRef] = None, soft: list[BoolRef] = None) -> None:
        """
        Randomize the completion fields of the sequence item.
        """
        fields = ["hsel", "haddr", "htrans", "hburst", "hsize", "hwrite", "hprot", "hmastlock",
                  "hnonsec", "hexcl", "hmaster", "hauser", "hwdata", "hwstrb", "hwuser"]

        for f in fields:
            if hasattr(self, f):
                getattr(self, f)._auto_random_ = False

        self.randomize(hard=hard, soft=soft)

        for f in fields:
            if hasattr(self, f):
                getattr(self, f)._auto_random_ = True

__all__ = ["SequenceItem"]
