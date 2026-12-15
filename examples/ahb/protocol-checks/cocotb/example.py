# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library AHB protocol checks example


import avl
import avl_ahb
import cocotb
from avl_ahb import HResp
from cocotb.triggers import RisingEdge


class FaultyDriver(avl_ahb.CplDriver):
    """
    Completer that breaks the protocol on purpose:
        - every 4th transfer is given a single cycle ERROR response
        - every 5th transfer, if it is a read not already given an ERROR, has read data with corrupt parity
    """

    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.count = 0

    async def drive(self, item):
        self.count += 1

        if self.count % 4 == 0:
            self.i_f.set("hreadyout", 1)
            self.i_f.set("hresp", HResp.ERROR)
            await RisingEdge(self.i_f.hclk)
            self._at_edge_ = True
            await self.quiesce()
            return

        if self.count % 5 == 0 and not item.get("hwrite"):
            self.i_f.set("hreadyout", 1)
            self.i_f.set("hresp", HResp.OKAY)
            self.i_f.set("hrdata", 0x12345678)
            self.i_f.hrdatachk.value = 0
            await RisingEdge(self.i_f.hclk)
            self._at_edge_ = True
            await self.quiesce()
            return

        await super().drive(item)


class CheckedMonitor(avl_ahb.Monitor):
    """
    Monitor that records each violation, so the test can check both faults are reported and nothing else
    """

    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.seen = []

    def violation(self, msg):
        self.seen.append(msg)
        super().violation(msg)

    async def report_phase(self):
        single_cycle = [m for m in self.seen if m.startswith("ERROR response completed")]
        parity = [m for m in self.seen if m.startswith("HRDATACHK")]

        assert len(single_cycle) > 0, "Single cycle ERROR responses not detected"
        assert len(parity) > 0, "Corrupt HRDATACHK not detected"
        assert len(single_cycle) + len(parity) == len(self.seen), f"Unexpected violations: {self.seen}"

        self.info(f"Detected {len(single_cycle)} single cycle ERROR responses and {len(parity)} parity errors")

        # The violations were expected - do not fail the test
        self.violations = 0
        await super().report_phase()


class example_env(avl.Env):

    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl", None)
        self.clk = avl.Factory.get_variable(f"{self.get_full_name()}.clk", None)
        self.rst_n = avl.Factory.get_variable(f"{self.get_full_name()}.rst_n", None)
        self.agent = avl_ahb.Agent("agent", self)

    async def run_phase(self):
        self.raise_objection()

        cocotb.start_soon(self.timeout(1, units="ms"))
        cocotb.start_soon(self.clock(self.clk, 100))
        await self.async_reset(self.rst_n, duration=100, units="ns", active_high=False)

        self.drop_objection()

@cocotb.test
async def test(dut):
    """
    Example of the monitor detecting protocol violations
        - A faulty completer gives single cycle ERROR responses and corrupt read data parity
        - The monitor must report both, and nothing else

    :param dut: The DUT instance
    :return: None
    """
    avl.Factory.set_variable("*.clk", dut.clk)
    avl.Factory.set_variable("*.rst_n", dut.rst_n)
    avl.Factory.set_variable("*.hdl", dut.ahb_if)
    avl.Factory.set_variable("*.agent.cfg.has_requester", True)
    avl.Factory.set_variable("*.agent.cfg.num_completer", 1)
    avl.Factory.set_variable("*.agent.cfg.has_monitor", True)
    avl.Factory.set_variable("*.agent.rsqr.rseq.n_items", 50)
    avl.Factory.set_variable("*.agent.monitor.max_errors", 0)

    avl.Factory.set_override_by_type(avl_ahb.CplDriver, FaultyDriver)
    avl.Factory.set_override_by_type(avl_ahb.Monitor, CheckedMonitor)
    e = example_env("env", None)
    await e.start()
