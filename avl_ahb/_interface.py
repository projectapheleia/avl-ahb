# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Interface

from typing import Any

from cocotb.handle import HierarchyObject
from cocotb.triggers import FallingEdge

parameters = [
    "CLASSIFICATION",
    "VERSION",
    "HSEL_WIDTH",
    "ADDR_WIDTH",
    "DATA_WIDTH",
    "HBURST_WIDTH",
    "HPROT_WIDTH",
    "HMASTER_WIDTH",
    "Secure_Transfers",
    "Exclusive_Transfers",
    "Write_Strobes",
    "Check_Type",
    "USER_REQ_WIDTH",
    "USER_DATA_WIDTH",
    "USER_RESP_WIDTH",
    "STRB_WIDTH",
]

signals = [
    "haddr",
    "hauser",
    "hbuser",
    "hburst",
    "hclk",
    "hexcl",
    "hexokay",
    "hmaster",
    "hmastlock",
    "hnonsec",
    "hprot",
    "hrdata",
    "hready",
    "hreadyout",
    "hresetn",
    "hresp",
    "hruser",
    "hsel",
    "hsize",
    "htrans",
    "hwdata",
    "hwrite",
    "hwstrb",
    "hwuser",
]

parity = {
    # check signal : (signals covered, bits per check bit (None for all), check enable)
    "htranschk":    (["htrans"], None, "reset"),
    "haddrchk":     (["haddr"], 8, "reset"),
    "hctrlchk1":    (["hburst", "hmastlock", "hwrite", "hsize", "hnonsec"], None, "active"),
    "hctrlchk2":    (["hexcl", "hmaster"], None, "active"),
    "hprotchk":     (["hprot"], None, "active"),
    "hwstrbchk":    (["hwstrb"], 8, "write"),
    "hwdatachk":    (["hwdata"], 8, "write"),
    "hrdatachk":    (["hrdata"], 8, "read_ready"),
    "hreadyoutchk": (["hreadyout"], None, "reset"),
    "hreadychk":    (["hready"], None, "reset"),
    "hrespchk":     (["hresp", "hexokay"], None, "data"),
    "hselchk":      (["hsel"], 1, "reset"),
    "hauserchk":    (["hauser"], 8, "active"),
    "hwuserchk":    (["hwuser"], 8, "write"),
    "hruserchk":    (["hruser"], 8, "read_ready"),
    "hbuserchk":    (["hbuser"], 8, "data_ready"),
}
"""Parity check signals (Check_Type == "Odd_Parity_Byte_All") and the signals each covers"""

class Interface:
    def __init__(self, hdl : HierarchyObject) -> None:
        """
        Bind the RTL interface, validate its configuration and expose the signals it enables.
        Parameters and signals are looked up explicitly, as some simulators do not enumerate every interface member.
        """
        # Parameters
        for p in parameters:
            # Parameters not exposed by list() in some simulators - look up explicitly
            v = getattr(hdl, p)
            if isinstance(v.value, bytes):
                setattr(self, p, str(v.value.decode("utf-8")))
            else:
                setattr(self, p, int(v.value))

        # Signals
        for s in [*signals, *parity.keys()]:
            # Some simulators do not expose signals inside interfaces through list(hdl).
            # Populate the _sub_handle cache explicitly.
            child = getattr(hdl, s)
            setattr(self, child._name, child)

        if self.CLASSIFICATION != "AHB":
            raise TypeError(f"Expected AHB classification, got {self.CLASSIFICATION}")

        if self.VERSION not in [3, 5]:
            raise ValueError(f"Unsupported AHB version: {self.VERSION} (3 = AHB-Lite, 5 = AHB5)")

        if self.HSEL_WIDTH < 1:
            raise ValueError(f"Invalid HSEL_WIDTH: {self.HSEL_WIDTH}")

        if self.DATA_WIDTH not in [8, 16, 32, 64, 128, 256, 512, 1024]:
            raise ValueError(f"Invalid DATA_WIDTH: {self.DATA_WIDTH}")

        if self.HBURST_WIDTH not in [0, 3]:
            raise ValueError(f"Invalid HBURST_WIDTH: {self.HBURST_WIDTH} (must be 0 or 3)")

        if self.HPROT_WIDTH not in [0, 4, 7]:
            raise ValueError(f"Invalid HPROT_WIDTH: {self.HPROT_WIDTH} (must be 0, 4 or 7)")

        if self.HPROT_WIDTH == 7 and self.VERSION < 5:
            raise ValueError("HPROT_WIDTH of 7 (Extended_Memory_Types) requires AHB5")

        if self.Check_Type not in ["False", "Odd_Parity_Byte_All"]:
            raise ValueError(f"Unsupported Check_Type: {self.Check_Type}")

        # Remove un-configured signals
        if self.HBURST_WIDTH == 0:
            delattr(self, "hburst")

        if self.HPROT_WIDTH == 0:
            delattr(self, "hprot")

        if self.VERSION < 5 or self.Secure_Transfers == 0:
            delattr(self, "hnonsec")

        if self.VERSION < 5 or self.Exclusive_Transfers == 0:
            delattr(self, "hexcl")
            delattr(self, "hexokay")

        if self.VERSION < 5 or self.Exclusive_Transfers == 0 or self.HMASTER_WIDTH == 0:
            delattr(self, "hmaster")

        if self.VERSION < 5 or self.Write_Strobes == 0:
            delattr(self, "hwstrb")

        if self.VERSION < 5 or self.USER_REQ_WIDTH == 0:
            delattr(self, "hauser")

        if self.VERSION < 5 or self.USER_DATA_WIDTH == 0:
            delattr(self, "hwuser")
            delattr(self, "hruser")

        if self.VERSION < 5 or self.USER_RESP_WIDTH == 0:
            delattr(self, "hbuser")

        # A check signal is present only when parity is enabled and it covers a present signal
        self.has_parity = self.VERSION >= 5 and self.Check_Type == "Odd_Parity_Byte_All"
        for chk, (covered, _, _) in parity.items():
            if not self.has_parity or not any(hasattr(self, s) for s in covered):
                delattr(self, chk)

        # Values driven by this side of the bus, used to generate parity
        self._driven_ = {}

        # Values sampled on the last falling edge of HCLK
        self._present_ = [s for s in [*signals, *parity.keys()] if s != "hclk" and hasattr(self, s)]
        self._sampled_ = {}

    def sample(self) -> None:
        """
        Sample every signal on the bus.

        The values are used on the next rising edge. This assumes signals settle before the falling
        edge and are stable until the rising edge, as they are when every output changes just after
        the rising edge. It keeps the result independent of the order in which a simulator updates
        signals at the rising edge.
        """
        self._sampled_ = {s : getattr(self, s).value for s in self._present_}

    async def run(self) -> None:
        """
        Sample the bus on every falling edge of HCLK.
        """
        while True:
            await FallingEdge(self.hclk)
            self.sample()

    def set(self, name : str, value : int) -> None:
        """
        Set the value of a signal (if signal exists)

        When parity is enabled the check signal covering the signal is updated with it.

        :param name: The name of the signal
        :type name: str
        :param value: The value to set
        :type value: int
        :return: None
        """
        signal = getattr(self, name, None)
        if signal is not None:
            signal.value = value

            if self.has_parity:
                self._driven_[name] = value
                for chk, (covered, _, _) in parity.items():
                    if name in covered and hasattr(self, chk):
                        getattr(self, chk).value = self.parity(chk, self._driven_)

    def get(self, name : str, default : Any = None) -> int:
        """
        Get the value of a signal (if signal exists)

        The value is the one sampled on the last falling edge of HCLK (see sample()). Before the
        first falling edge the current value is returned.

        :param name: The name of the signal
        :type name: str
        :param default: The default value to return if signal does not exist
        :type default: Any
        :return: The value of the signal or the default value
        :rtype: int
        """
        if name in self._sampled_:
            return int(self._sampled_[name])
        signal = getattr(self, name, None)
        if signal is not None:
            return int(signal.value)
        return default

    def parity(self, chk : str, values : dict[str, int] | None = None) -> int:
        """
        Odd parity value of a check signal

        Each check bit is driven so that it and the bits it covers hold an odd number of ones.
        Covered signals which are not present are taken as LOW.

        :param chk: The name of the check signal
        :type chk: str
        :param values: Values of the covered signals, sampled from the bus when None
        :type values: dict, optional
        :return: The expected value of the check signal
        :rtype: int
        """
        covered, granularity, _ = parity[chk]

        payload = 0
        width = 0
        for s in covered:
            signal = getattr(self, s, None)
            if signal is None:
                continue
            v = self.get(s) if values is None else values.get(s, 0)
            payload |= v << width
            width += len(signal)

        if granularity is None:
            granularity = width

        result = 0
        for n in range((width + granularity - 1) // granularity):
            group = (payload >> (n * granularity)) & ((1 << granularity) - 1)
            if group.bit_count() % 2 == 0:
                result |= 1 << n
        return result

__all__ = ["Interface"]
