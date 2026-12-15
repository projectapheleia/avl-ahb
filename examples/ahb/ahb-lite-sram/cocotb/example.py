# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library AHB-Lite SRAM example


import avl
import avl_ahb
import cocotb


class Scoreboard(avl.Component):
    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.i_f = avl.Factory.get_variable(f"{self.get_full_name()}.i_f", None)
        self.item_port = avl.List()
        self.memory = {}
        self.reads = 0

    async def run_phase(self):
        while True:
            item = await self.item_port.blocking_get()
            haddr, nbytes = int(item.haddr), 1 << int(item.hsize)
            lane = haddr % self.i_f.STRB_WIDTH

            if item.hwrite:
                for i in range(nbytes):
                    self.memory[haddr + i] = (int(item.hwdata) >> (8 * (lane + i))) & 0xFF
            else:
                for i in range(nbytes):
                    if haddr + i in self.memory:
                        actual = (int(item.hrdata) >> (8 * (lane + i))) & 0xFF
                        if actual != self.memory[haddr + i]:
                            self.error(f"Read data mismatch at {haddr + i:#x}: {actual:#x} != {self.memory[haddr + i]:#x}\n{item}")
                self.reads += 1

    async def report_phase(self):
        self.info(f"{self.reads} reads checked")
        if self.reads == 0:
            self.error("No reads checked")


class example_env(avl.Env):

    def __init__(self, name, parent):
        super().__init__(name, parent)
        self.hdl = avl.Factory.get_variable(f"{self.get_full_name()}.hdl", None)
        self.clk = avl.Factory.get_variable(f"{self.get_full_name()}.clk", None)
        self.rst_n = avl.Factory.get_variable(f"{self.get_full_name()}.rst_n", None)
        self.agent = avl_ahb.Agent("agent", self)
        avl.Factory.set_variable(f"{self.get_full_name()}.scoreboard.i_f", self.agent.i_f)
        self.scoreboard = Scoreboard("scoreboard", self)
        self.agent.monitor.item_export.connect(self.scoreboard.item_port)

    async def run_phase(self):
        self.raise_objection()

        cocotb.start_soon(self.timeout(1, units="ms"))
        cocotb.start_soon(self.clock(self.clk, 100))
        await self.async_reset(self.rst_n, duration=100, units="ns", active_high=False)

        self.drop_objection()

@cocotb.test
async def test(dut):
    """
    Example AHB-Lite requester driving an RTL SRAM Subordinate
        - The SRAM inserts pseudo-random wait states
        - 200 random bursts, with BUSY transfers inserted with a probability of 0.2
        - Read data checked by a scoreboard against a reference memory

    :param dut: The DUT instance
    :return: None
    """
    avl.Factory.set_variable("*.clk", dut.clk)
    avl.Factory.set_variable("*.rst_n", dut.rst_n)
    avl.Factory.set_variable("*.hdl", dut.ahb_if)
    avl.Factory.set_variable("*.agent.cfg.has_requester", True)
    avl.Factory.set_variable("*.agent.cfg.has_monitor", True)
    avl.Factory.set_variable("*.agent.cfg.has_coverage", True)
    avl.Factory.set_variable("*.agent.cfg.has_trace", True)
    avl.Factory.set_variable("*.agent.rsqr.rseq.n_items", 200)
    avl.Factory.set_variable("*.agent.rdrv.burst_rate", lambda : 0.8)
    e = example_env("env", None)
    await e.start()
