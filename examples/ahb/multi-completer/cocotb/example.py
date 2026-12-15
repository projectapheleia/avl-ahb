# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library AHB multiple completer example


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
    Example AHB-Lite interface with three completers
        - 3 memory completers, each with its own 1KB address range and rate limit
        - 50 random bursts spread across the completers

    :param dut: The DUT instance
    :return: None
    """
    avl.Factory.set_variable("*.clk", dut.clk)
    avl.Factory.set_variable("*.rst_n", dut.rst_n)
    avl.Factory.set_variable("*.hdl", dut.ahb_if)
    avl.Factory.set_variable("*.agent.cfg.has_requester", True)
    avl.Factory.set_variable("*.agent.cfg.num_completer", 3)
    avl.Factory.set_variable("*.agent.cfg.has_monitor", True)
    avl.Factory.set_variable("*.agent.cfg.has_coverage", True)
    avl.Factory.set_variable("*.agent.cfg.has_bandwidth", True)
    avl.Factory.set_variable("*.agent.cfg.has_trace", True)
    avl.Factory.set_variable("*.agent.rsqr.rseq.n_items", 50)
    avl.Factory.set_variable("*.agent.rdrv.rate_limit", lambda : 0.5)

    # Set rate limit for completer drivers
    avl.Factory.set_variable("*.agent.cdrv_0.rate_limit", lambda : 0.1)
    avl.Factory.set_variable("*.agent.cdrv_1.rate_limit", lambda : 0.5)
    avl.Factory.set_variable("*.agent.cdrv_2.rate_limit", lambda : 1.0)

    # Set the ranges for the completer drivers
    avl.Factory.set_variable("*.agent.cdrv_0.ranges", [(0x0000, 0x0400)])
    avl.Factory.set_variable("*.agent.cdrv_1.ranges", [(0x0400, 0x0800)])
    avl.Factory.set_variable("*.agent.cdrv_2.ranges", [(0x0800, 0x0C00)])

    # Set the ranges for the request sequence
    req_ranges = {
        (0, 0x0000, 0x03FF): 0.5,
        (1, 0x0400, 0x07FF): 0.3,
        (2, 0x0800, 0x0BFF): 0.2
    }

    avl.Factory.set_variable("*.agent.rsqr.rseq.ranges", req_ranges)

    avl.Factory.set_override_by_type(avl_ahb.CplDriver, avl_ahb.CplMemoryDriver)
    e = example_env("env", None)
    await e.start()
