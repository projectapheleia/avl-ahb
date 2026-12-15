# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library AHB-Lite minimal interface example

import random

import avl
import avl_ahb
import cocotb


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
    Example AHB-Lite interface with the optional signals removed
        - 8-bit data bus without HBURST or HPROT - every burst is undefined length (INCR)
        - 100 random bursts of 1 to 4 beats, with BUSY transfers inserted with a probability of 0.2
        - Wait states with a rate limit of 0.5
        - Random ERROR responses and data

    :param dut: The DUT instance
    :return: None
    """
    avl.Factory.set_variable("*.clk", dut.clk)
    avl.Factory.set_variable("*.rst_n", dut.rst_n)
    avl.Factory.set_variable("*.hdl", dut.ahb_if)
    avl.Factory.set_variable("*.agent.cfg.has_requester", True)
    avl.Factory.set_variable("*.agent.cfg.num_completer", 1)
    avl.Factory.set_variable("*.agent.cfg.has_monitor", True)
    avl.Factory.set_variable("*.agent.cfg.has_coverage", True)
    avl.Factory.set_variable("*.agent.cfg.has_bandwidth", True)
    avl.Factory.set_variable("*.agent.cfg.has_trace", True)
    avl.Factory.set_variable("*.agent.rsqr.rseq.n_items", 100)
    avl.Factory.set_variable("*.agent.rsqr.rseq.incr_beats", lambda : random.randint(1, 4))
    avl.Factory.set_variable("*.agent.rdrv.rate_limit", lambda : 0.5)
    avl.Factory.set_variable("*.agent.rdrv.burst_rate", lambda : 0.8)
    avl.Factory.set_variable("*.agent.cdrv.rate_limit", lambda : 0.5)

    avl.Factory.set_override_by_type(avl_ahb.CplDriver, avl_ahb.CplRandomDriver)
    e = example_env("env", None)
    await e.start()
