# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Coverage

from typing import Any

import avl

from ._item import SequenceItem
from ._types import HBurst, HTrans


class Coverage(avl.Component):

    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize Coverage

        :param name: Name of the coverage component.
        :type name: str
        :param parent: Parent component.
        :type parent: Component
        """
        super().__init__(name, parent)

        self.item_port = avl.List()
        self.item = SequenceItem("for_coverage", self)

        # Define coverage
        self.cg = avl.Covergroup("ahb", self)
        self.cg.set_comment("AHB Coverage")

        # HSEL
        self.cp_hsel = self.cg.add_coverpoint("hsel", lambda: self.item.hsel)
        self.cp_hsel.set_comment("HSEL (1-hot select)")
        for i in range(self.item.hsel.width):
            self.cp_hsel.add_bin(f"{i}", lambda x, y=i : x & (1<<y))

        # HADDR
        self.cp_haddr_bits = self.cg.add_coverpoint("haddr_bits", lambda: self.item.haddr)
        self.cp_haddr_bits.set_comment("HADDR (address bits)")
        self._add_bits_(self.cp_haddr_bits, self.item.haddr.width)

        # HTRANS
        self.cp_htrans = self.cg.add_coverpoint("htrans", lambda: self.item.htrans)
        self.cp_htrans.set_comment("HTRANS (transfer type)")
        for t in [HTrans.NONSEQ, HTrans.SEQ]:
            self.cp_htrans.add_bin(t.name, int(t))

        # HBURST
        if hasattr(self.item, "hburst"):
            self.cp_hburst = self.cg.add_coverpoint("hburst", lambda: self.item.hburst)
            self.cp_hburst.set_comment("HBURST (burst type)")
            for b in HBurst:
                self.cp_hburst.add_bin(b.name, int(b))

        # HSIZE
        max_hsize = (self.item.hwstrb.width if hasattr(self.item, "hwstrb") else self.item.hwdata.width // 8).bit_length() - 1
        self.cp_hsize = self.cg.add_coverpoint("hsize", lambda: self.item.hsize)
        self.cp_hsize.set_comment("HSIZE (transfer size)")
        for i in range(max_hsize + 1):
            self.cp_hsize.add_bin(f"{8 << i} bits", i)

        # HWRITE
        self.cp_hwrite = self.cg.add_coverpoint("hwrite", lambda: self.item.hwrite)
        self.cp_hwrite.set_comment("HWRITE (write enable)")
        for i in range(2):
            self.cp_hwrite.add_bin(f"{i}", i)

        if hasattr(self.item, "hburst"):
            self.cc_hburstXhsize = self.cg.add_covercross("hburstXhsize", self.cp_hburst, self.cp_hsize)
            self.cc_hburstXhsize.set_comment("Cross HBURST and HSIZE")

            self.cc_hburstXhwrite = self.cg.add_covercross("hburstXhwrite", self.cp_hburst, self.cp_hwrite)
            self.cc_hburstXhwrite.set_comment("Cross HBURST and HWRITE")

        # HWDATA
        self.cp_hwdata = self.cg.add_coverpoint("hwdata", lambda: self._write_(self.item.hwdata))
        self.cp_hwdata.set_comment("HWDATA (write data)")
        self._add_bits_(self.cp_hwdata, self.item.hwdata.width)

        # HRDATA
        self.cp_hrdata = self.cg.add_coverpoint("hrdata", lambda: self._read_(self.item.hrdata))
        self.cp_hrdata.set_comment("HRDATA (read data)")
        self._add_bits_(self.cp_hrdata, self.item.hrdata.width)

        # HRESP
        self.cp_hresp = self.cg.add_coverpoint("hresp", lambda: self.item.hresp)
        self.cp_hresp.set_comment("HRESP (response)")
        self.cp_hresp.add_bin("OKAY", 0)
        self.cp_hresp.add_bin("ERROR", 1)

        self.cc_hrespXhwrite = self.cg.add_covercross("hrespXhwrite", self.cp_hresp, self.cp_hwrite)
        self.cc_hrespXhwrite.set_comment("Cross HRESP and HWRITE")

        self.cc_hrespXhtrans = self.cg.add_covercross("hrespXhtrans", self.cp_hresp, self.cp_htrans)
        self.cc_hrespXhtrans.set_comment("Cross HRESP and HTRANS")

        # Wait cycles (HREADY)
        self.cp_wait_cycles = self.cg.add_coverpoint("wait_cycles", lambda: self.item.wait_cycles)
        self.cp_wait_cycles.set_comment("Wait cycles (number of cycles with HREADY LOW in the data phase)")
        for i in range(3):
            self.cp_wait_cycles.add_bin(f"{i}", i)
        self.cp_wait_cycles.add_bin("wait_cycles", lambda x : x >= 0, stats=True)

        # Busy cycles (HTRANS == BUSY)
        self.cp_busy_cycles = self.cg.add_coverpoint("busy_cycles", lambda: self.item.busy_cycles)
        self.cp_busy_cycles.set_comment("Busy cycles (number of BUSY transfers before the beat)")
        for i in range(3):
            self.cp_busy_cycles.add_bin(f"{i}", i)
        self.cp_busy_cycles.add_bin("busy_cycles", lambda x : x >= 0, stats=True)

        # HMASTLOCK
        self.cp_hmastlock = self.cg.add_coverpoint("hmastlock", lambda: self.item.hmastlock)
        self.cp_hmastlock.set_comment("HMASTLOCK (locked sequence)")
        for i in range(2):
            self.cp_hmastlock.add_bin(f"{i}", i)

        if hasattr(self.item, "hprot"):
            # HPROT
            self.cp_hprot = self.cg.add_coverpoint("hprot", lambda: self.item.hprot)
            self.cp_hprot.set_comment("HPROT (protection)")
            if self.item.hprot.width == 4:
                for i in range(16):
                    self.cp_hprot.add_bin(f"{i:#x}", i)
            else:
                # Memory types from HPROT[6:2] and access type from HPROT[1:0]
                memory_types = {
                    "Device-nE"                 : lambda x : (x & 0x7C) == 0x00,
                    "Device-E"                  : lambda x : (x & 0x7C) == 0x04,
                    "Normal Non-cacheable"      : lambda x : (x & 0x3C) == 0x08,
                    "Write-through"             : lambda x : (x & 0x1C) == 0x18,
                    "Write-back"                : lambda x : (x & 0x1C) == 0x1C,
                    "Shareable"                 : lambda x : (x & 0x48) == 0x48,
                    "Allocate"                  : lambda x : (x & 0x30) == 0x30,
                }
                for k, v in memory_types.items():
                    self.cp_hprot.add_bin(k, v)
                for i in range(4):
                    self.cp_hprot.add_bin(f"[1:0] == {i}", lambda x, y=i : (x & 0x3) == y)

            self.cc_hprotXhwrite = self.cg.add_covercross("hprotXhwrite", self.cp_hprot, self.cp_hwrite)
            self.cc_hprotXhwrite.set_comment("Cross HPROT and HWRITE")

        if hasattr(self.item, "hnonsec"):
            # HNONSEC
            self.cp_hnonsec = self.cg.add_coverpoint("hnonsec", lambda: self.item.hnonsec)
            self.cp_hnonsec.set_comment("HNONSEC (non-secure)")
            for i in range(2):
                self.cp_hnonsec.add_bin(f"{i}", i)

            self.cc_hnonsecXhwrite = self.cg.add_covercross("hnonsecXhwrite", self.cp_hnonsec, self.cp_hwrite)
            self.cc_hnonsecXhwrite.set_comment("Cross HNONSEC and HWRITE")

        if hasattr(self.item, "hexcl"):
            # HEXCL and HEXOKAY
            self.cp_hexcl = self.cg.add_coverpoint("hexcl", lambda: self.item.hexcl)
            self.cp_hexcl.set_comment("HEXCL (exclusive transfer)")
            for i in range(2):
                self.cp_hexcl.add_bin(f"{i}", i)

            self.cp_hexokay = self.cg.add_coverpoint("hexokay", lambda: self.item.hexokay)
            self.cp_hexokay.set_comment("HEXOKAY (exclusive okay)")
            for i in range(2):
                self.cp_hexokay.add_bin(f"{i}", i)

            self.cc_hexclXhexokayXhwrite = self.cg.add_covercross("hexclXhexokayXhwrite", self.cp_hexcl, self.cp_hexokay, self.cp_hwrite)
            self.cc_hexclXhexokayXhwrite.set_comment("Cross HEXCL, HEXOKAY and HWRITE")

        if hasattr(self.item, "hmaster"):
            # HMASTER
            self.cp_hmaster = self.cg.add_coverpoint("hmaster", lambda: self.item.hmaster)
            self.cp_hmaster.set_comment("HMASTER (manager identifier)")
            for i in range(self.item.hmaster.width):
                self.cp_hmaster.add_bin(f"[{i}] == 0", lambda x, y=i : 0 == (x & (1<<y)))
                self.cp_hmaster.add_bin(f"[{i}] == 1", lambda x, y=i : 0 != (x & (1<<y)))

        if hasattr(self.item, "hwstrb"):
            # HWSTRB
            self.cp_hwstrb = self.cg.add_coverpoint("hwstrb", lambda: self._write_(self.item.hwstrb))
            self.cp_hwstrb.set_comment("HWSTRB (write strobe)")
            for i in range(self.item.hwstrb.width):
                self.cp_hwstrb.add_bin(f"[{i}] == 0", lambda x, y=i : 0 == (x & (1<<y)))
                self.cp_hwstrb.add_bin(f"[{i}] == 1", lambda x, y=i : 0 != (x & (1<<y)))

            self.cp_hwstrb_size = self.cg.add_coverpoint("hwstrb_size", lambda: self._write_(int(self.item.hwstrb).bit_count()))
            self.cp_hwstrb_size.set_comment("HWSTRB (number of strobed bytes in a write)")
            for i in range(self.item.hwstrb.width+1):
                self.cp_hwstrb_size.add_bin(f"{i}", i)

        # User sideband - each sampled only when it is valid
        for name, comment, valid in [("hauser", "HAUSER (user request sideband)", lambda x : x),
                                     ("hwuser", "HWUSER (user write sideband)", self._write_),
                                     ("hruser", "HRUSER (user read sideband)", self._read_),
                                     ("hbuser", "HBUSER (user response sideband)", self._okay_)]:
            if hasattr(self.item, name):
                cp = self.cg.add_coverpoint(name, lambda n=name, v=valid: v(getattr(self.item, n)))
                cp.set_comment(comment)
                self._add_bits_(cp, getattr(self.item, name).width)
                setattr(self, f"cp_{name}", cp)

    def _write_(self, value : Any) -> Any:
        """
        A write data phase field, sampled only for writes.

        :param value: The value of the field
        :return: The value, or None (not sampled) for a read
        """
        return value if self.item.hwrite == 1 else None

    def _read_(self, value : Any) -> Any:
        """
        A read data phase field, sampled only for reads with an OKAY response.

        :param value: The value of the field
        :return: The value, or None (not sampled) for a write or an ERROR response
        """
        return value if self.item.hwrite == 0 and self.item.hresp == 0 else None

    def _okay_(self, value : Any) -> Any:
        """
        A response field, sampled only for an OKAY response.

        :param value: The value of the field
        :return: The value, or None (not sampled) for an ERROR response
        """
        return value if self.item.hresp == 0 else None

    def _add_bits_(self, cp : avl.Coverpoint, width : int) -> None:
        """
        Add a bin for each value of each bit of a field.

        :param cp: The coverpoint
        :type cp: Coverpoint
        :param width: Width of the field
        :type width: int
        """
        for i in range(width):
            cp.add_bin(f"[{i}] == 0", lambda x, y=i : 0 == (x & (1<<y)))
            cp.add_bin(f"[{i}] == 1", lambda x, y=i : 0 != (x & (1<<y)))

    async def run_phase(self) -> None:
        """
        Run phase for the coverage component.

        """

        while True:
            # Wait for an item to be available
            self.item = await self.item_port.blocking_get()

            # Sample
            self.cg.sample()

__all__ = ["Coverage"]
