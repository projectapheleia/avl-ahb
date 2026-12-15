# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Monitor

import avl
from cocotb.triggers import RisingEdge

from ._interface import parity, signals
from ._item import SequenceItem
from ._types import HBurst, HResp, HTrans, burst_beats, hprot_legal, next_address

_REQUEST_FIELDS = ["hsel", "haddr", "htrans", "hburst", "hsize", "hwrite", "hprot", "hmastlock", "hnonsec", "hexcl", "hmaster", "hauser"]
_WRITE_FIELDS = ["hwdata", "hwstrb", "hwuser"]
_RESPONSE_FIELDS = ["hrdata", "hresp", "hexokay", "hruser", "hbuser"]
_CONTROL_FIELDS = ["hburst", "hsize", "hwrite", "hprot", "hmastlock", "hnonsec", "hexcl", "hmaster", "hauser"]


class Monitor(avl.Monitor):
    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize the AMBA Monitor for the AHB agent.

        The monitor follows the pipeline on every rising edge of HCLK and exports one item per
        completed NONSEQ or SEQ transfer. Unless disabled, it also checks the bus against the
        protocol rules (and parity, if present) and fails the test in the report phase if any
        are broken.

        :param name: Name of the monitor instance
        :type name: str
        :param parent: Parent component
        :type parent: Component
        """
        super().__init__(name, parent)

        self.i_f = avl.Factory.get_variable(f"{self.get_full_name()}.i_f", None)

        self.checks = avl.Factory.get_variable(f"{self.get_full_name()}.checks", True)
        """Check the bus against the protocol rules (default True)"""

        self.max_errors = avl.Factory.get_variable(f"{self.get_full_name()}.max_errors", 10)
        """Number of protocol violations reported before the rest are only counted (default 10)"""

        self.violations = 0
        """Number of protocol violations seen"""

        self._reset_ = False
        """The bus was in reset on the previous rising edge"""

        self.max_hsize = (self.i_f.STRB_WIDTH - 1).bit_length()
        self._names_ = [s for s in [*signals, *parity.keys()] if hasattr(self.i_f, s)]

        self._clear_()

    def _clear_(self) -> None:
        """
        Clear the pipeline state, as on reset.
        """
        self._data_ = None
        """Transfer in the data phase"""
        self._wait_ = 0
        """Wait cycles of the transfer in the data phase"""
        self._busy_ = 0
        """BUSY transfers since the last beat"""
        self._prev_ = None
        """Signal values sampled for the previous rising edge"""
        self._burst_ = None
        """First beat of the current burst"""
        self._last_ = None
        """Last beat of the current burst"""
        self._beats_ = 0
        """Beats in the current burst"""
        self._burst_error_ = False
        """An ERROR response has been given in the current burst"""

    def violation(self, msg : str) -> None:
        """
        Report a protocol violation.

        :param msg: Description of the violation
        :type msg: str
        """
        self.violations += 1
        if self.violations <= self.max_errors:
            self.error(f"AHB protocol violation: {msg}")

    def _sample_(self) -> dict[str, int] | None:
        """
        Values of every signal on the bus, as sampled for this rising edge.

        :return: Signal values, or None if any is unknown (X or Z)
        :rtype: dict or None
        """
        try:
            return {s : self.i_f.get(s) for s in self._names_}
        except ValueError:
            return None

    def _check_parity_(self, s : dict[str, int]) -> None:
        """
        Check every parity signal whose check enable is true.

        :param s: Signal values sampled for this rising edge
        :type s: dict
        """
        data = self._data_
        enables = {
            "reset":      True,
            "active":     s["htrans"] != HTrans.IDLE,
            "write":      data is not None and bool(data.get("hwrite")),
            "read_ready": data is not None and not data.get("hwrite") and bool(s["hready"]),
            "data":       data is not None,
            "data_ready": data is not None and bool(s["hready"]),
        }

        for chk, (_, _, enable) in parity.items():
            if chk in s and enables[enable]:
                expected = self.i_f.parity(chk, s)
                if s[chk] != expected:
                    self.violation(f"{chk.upper()} is {s[chk]:#x}, expected {expected:#x}")

    def _check_response_(self, s : dict[str, int]) -> None:
        """
        Check the response signals.

        :param s: Signal values sampled for this rising edge
        :type s: dict
        """
        p = self._prev_
        first_error = p is not None and p["hresp"] == HResp.ERROR and not p["hready"]

        if first_error and not (s["hresp"] == HResp.ERROR and s["hready"]):
            self.violation("ERROR response must be two cycles - HRESP HIGH with HREADY LOW, then HRESP HIGH with HREADY HIGH")

        if s["hresp"] == HResp.ERROR and s["hready"] and not first_error:
            self.violation("ERROR response completed without a first cycle with HREADY LOW")

        if self._data_ is None and (not s["hready"] or s["hresp"] != HResp.OKAY):
            self.violation("IDLE and BUSY transfers must be given a zero wait state OKAY response")

        if s.get("hexokay", 0):
            if not s["hready"] or s["hresp"] != HResp.OKAY:
                self.violation("HEXOKAY must only be asserted with HREADY HIGH and HRESP OKAY")
            if self._data_ is None or not self._data_.get("hexcl", 0):
                self.violation("HEXOKAY must only be asserted in response to an Exclusive Transfer")

    def _check_wait_(self, s : dict[str, int]) -> None:
        """
        Check the changes made to the address phase during wait states.

        :param s: Signal values sampled for this rising edge
        :type s: dict
        """
        p = self._prev_
        if p is None or p["hready"] or p["hresp"] == HResp.ERROR:
            return

        pt, st = p["htrans"], s["htrans"]
        if pt in (HTrans.NONSEQ, HTrans.SEQ):
            changed = [f for f in ["htrans", "haddr", *_CONTROL_FIELDS] if p.get(f) != s.get(f)]
            if changed:
                self.violation(f"{', '.join(changed).upper()} changed during wait states of a {HTrans(pt).name} transfer")
        elif pt == HTrans.IDLE and st not in (HTrans.IDLE, HTrans.NONSEQ):
            self.violation(f"Transfer type changed from IDLE to {HTrans(st).name} during wait states")
        elif pt == HTrans.BUSY and self._last_ is not None and burst_beats(self._last_.get_burst()) is not None \
                and st not in (HTrans.BUSY, HTrans.SEQ):
            self.violation(f"Transfer type changed from BUSY to {HTrans(st).name} during wait states of a fixed length burst")

    def _check_reset_(self) -> None:
        """
        Check the bus while in reset.
        """
        try:
            if self.i_f.get("htrans") != HTrans.IDLE:
                self.violation("HTRANS must be IDLE during reset")
            if self.i_f.get("hreadyout") != 1:
                self.violation("HREADYOUT must be HIGH during reset")
        except ValueError:
            pass

    def _check_beat_(self, s : dict[str, int]) -> None:
        """
        Check a NONSEQ, SEQ or BUSY transfer against the burst it belongs to.

        :param s: Signal values sampled for this rising edge
        :type s: dict
        """
        t = s["htrans"]
        haddr, hsize = s["haddr"], s["hsize"]
        hburst = s.get("hburst", HBurst.INCR)
        beats = burst_beats(hburst)

        if hsize > self.max_hsize:
            self.violation(f"HSIZE {hsize} is wider than the data bus")
        if haddr & ((1 << hsize) - 1):
            self.violation(f"HADDR {haddr:#x} is not aligned to HSIZE {hsize}")
        if "hprot" in s and len(self.i_f.hprot) == 7 and not hprot_legal(s["hprot"]):
            self.violation(f"HPROT {s['hprot']:#x} is not a permitted memory type")

        last = self._last_
        incomplete = last is not None and burst_beats(last.get_burst()) is not None and self._beats_ < burst_beats(last.get_burst())

        if t == HTrans.NONSEQ:
            if incomplete and not self._burst_error_:
                self.violation(f"{HBurst(last.get_burst()).name} burst terminated after {self._beats_} beats")
            if beats is not None and hburst in (HBurst.INCR4, HBurst.INCR8, HBurst.INCR16) and (haddr & 0x3FF) + beats * (1 << hsize) > 1024:
                self.violation(f"{HBurst(hburst).name} burst from {haddr:#x} crosses a 1KB boundary")
            if s.get("hexcl", 0) and hburst not in (HBurst.SINGLE, HBurst.INCR):
                self.violation(f"Exclusive Transfer must be SINGLE or INCR, not {HBurst(hburst).name}")
            if s.get("hexcl", 0) and self._data_ is not None and self._data_.get("hexcl", 0) \
                    and s.get("hmaster", 0) == self._data_.get("hmaster", 0):
                self.violation("Exclusive Transfer issued during the data phase of an earlier Exclusive Transfer")
            return

        # SEQ and BUSY continue the current burst
        if last is None or (not incomplete and burst_beats(last.get_burst()) is not None):
            self.violation(f"{HTrans(t).name} transfer outside a burst")
            return

        if last.get("hexcl", 0):
            self.violation(f"Exclusive Transfer must be a single beat - followed by {HTrans(t).name}")

        expected = next_address(int(last.haddr), int(last.hsize), last.get_burst())
        if haddr != expected:
            self.violation(f"{HTrans(t).name} address {haddr:#x}, expected {expected:#x}")

        changed = [f for f in _CONTROL_FIELDS if f in s and s[f] != int(last.get(f))]
        if changed:
            self.violation(f"{', '.join(changed).upper()} changed within a burst")

        if beats is None and (haddr >> 10) != (int(self._burst_.haddr) >> 10):
            self.violation(f"INCR burst from {int(self._burst_.haddr):#x} crosses a 1KB boundary")

    def _accept_(self, s : dict[str, int]) -> None:
        """
        Handle the address phase accepted on this rising edge (HREADY HIGH).

        :param s: Signal values sampled for this rising edge
        :type s: dict
        """
        t = s["htrans"]

        if t in (HTrans.NONSEQ, HTrans.SEQ, HTrans.BUSY) and self.checks:
            self._check_beat_(s)

        if t == HTrans.BUSY:
            self._busy_ += 1
            return

        if t == HTrans.IDLE:
            last = self._last_
            if self.checks and last is not None and not self._burst_error_:
                beats = burst_beats(last.get_burst())
                if beats is not None and self._beats_ < beats:
                    self.violation(f"{HBurst(last.get_burst()).name} burst terminated after {self._beats_} beats")
            self._last_ = None
            self._busy_ = 0
            return

        item = SequenceItem(f"from_{self.name}", self)
        for f in _REQUEST_FIELDS:
            item.set(f, s.get(f, 0))
        item.busy_cycles = self._busy_
        self._busy_ = 0

        if t == HTrans.NONSEQ:
            self._burst_ = item
            self._beats_ = 1
            self._burst_error_ = False
        else:
            self._beats_ += 1
        self._last_ = item

        self._data_ = item
        self._wait_ = 0

    async def run_phase(self):
        """
        Run phase for the Monitor.

        Processes the bus, as sampled by the interface, on every rising edge of HCLK. Transfers in
        flight when the bus is reset are discarded. Any unknown (X or Z) value out of reset is a
        violation and the cycle is skipped.
        """

        while True:
            await RisingEdge(self.i_f.hclk)

            try:
                in_reset = self.i_f.get("hresetn") != 1
            except ValueError:
                in_reset = True

            if in_reset:
                # Outputs need not reach their reset values until reset has been seen on a rising edge
                if self.checks and self._reset_:
                    self._check_reset_()
                self._reset_ = True
                self._clear_()
                continue
            self._reset_ = False

            s = self._sample_()
            if s is None:
                if self.checks:
                    self.violation("Unknown (X or Z) value on the bus out of reset")
                self._prev_ = None
                continue

            if self.checks:
                if self.i_f.has_parity:
                    self._check_parity_(s)
                self._check_response_(s)
                self._check_wait_(s)

            if s["hresp"] == HResp.ERROR and self._data_ is not None:
                self._burst_error_ = True

            if s["hready"]:
                # Data phase complete
                if self._data_ is not None:
                    item = self._data_
                    for f in _RESPONSE_FIELDS:
                        item.set(f, s.get(f, 0))
                    if item.get("hwrite"):
                        for f in _WRITE_FIELDS:
                            item.set(f, s.get(f, 0))
                    item.wait_cycles = self._wait_
                    self.item_export.write(item)
                    self._data_ = None

                # Address phase accepted
                self._accept_(s)

            elif self._data_ is not None:
                self._wait_ += 1

            self._prev_ = s

    async def report_phase(self) -> None:
        """
        Report phase for the Monitor.

        Fails the test if any protocol violation was seen.
        """
        if self.violations:
            self.fatal(f"{self.violations} AHB protocol violation(s) seen")

__all__ = ["Monitor"]
