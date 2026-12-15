# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library AHB reset from the HDL example

import avl
import avl_ahb
import cocotb
from cocotb.triggers import ClockCycles, RisingEdge


class example_env(avl.Env):
    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.rst_n = avl.Factory.get_variable(f"{self.get_full_name()}.rst_n", None)
        self.agent = avl_ahb.Agent("agent", self)

    async def run_phase(self):
        self.raise_objection()

        cocotb.start_soon(self.timeout(100, units="us"))
        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl", None)
        await RisingEdge(self.rst_n)
        await ClockCycles(self.hdl.hclk, 100)

        self.drop_objection()


@cocotb.test
async def test(dut):
    """
    Example AHB-Lite interface reset from the HDL
        - Reset asserted in time step 0 and again in the middle of traffic
        - 40 random bursts answered by a random completer

    :param dut: The DUT instance
    :return: None
    """
    avl.Factory.set_variable("*.rst_n", dut.rst_n)
    avl.Factory.set_variable("*.hdl", dut.u_ahb)
    avl.Factory.set_variable("*.agent.cfg.has_requester", True)
    avl.Factory.set_variable("*.agent.cfg.num_completer", 1)
    avl.Factory.set_variable("*.agent.cfg.has_monitor", True)
    avl.Factory.set_variable("*.agent.cfg.has_coverage", False)
    avl.Factory.set_variable("*.agent.cfg.has_bandwidth", False)
    avl.Factory.set_variable("*.agent.cfg.has_trace", True)
    avl.Factory.set_variable("*.agent.rsqr.rseq.n_items", 40)

    avl.Factory.set_override_by_type(avl_ahb.CplDriver, avl_ahb.CplRandomDriver)
    e = example_env("env", None)
    await e.start()
