# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library AHB directed example


import avl
import avl_ahb
import cocotb
from avl_ahb import HBurst, HResp, HSize


class DirectedSequence(avl_ahb.ReqSequence):
    async def body(self) -> None:
        self.info(f"Starting directed sequence {self.get_full_name()}")

        # Word write and read back
        await self.write(0x100, 0xdeadbeef)
        cpl = await self.read(0x100)
        assert cpl.hrdata == 0xdeadbeef

        # Sparse write - only the strobed bytes are written
        await self.write(0x100, 0xcafebabe, hwstrb=0x3)
        cpl = await self.read(0x100)
        assert cpl.hrdata == 0xdeadbabe

        # Narrow transfers use the byte lanes of their address
        await self.write(0x201, 0x0000aa00, hsize=HSize.BYTE)
        await self.write(0x202, 0x55660000, hsize=HSize.HALFWORD)
        cpl = await self.read(0x200)
        assert cpl.hrdata == 0x5566aa00
        cpl = await self.read(0x203, hsize=HSize.BYTE)
        assert cpl.hrdata == 0x55000000

        # Incrementing burst
        data = [0x11111111 * i for i in range(1, 9)]
        await self.write_burst(0x300, data)
        cpl = await self.read_burst(0x300, 8)
        assert [c.hrdata for c in cpl] == data

        # Wrapping burst starting part way through the wrap boundary
        cpl = await self.read_burst(0x308, 4, hburst=HBurst.WRAP4)
        assert [int(c.haddr) for c in cpl] == [0x308, 0x30c, 0x300, 0x304]
        assert [c.hrdata for c in cpl] == [data[2], data[3], data[0], data[1]]

        # Undefined length burst
        await self.write_burst(0x400, [1, 2, 3], hburst=HBurst.INCR)
        cpl = await self.read_burst(0x400, 3, hburst=HBurst.INCR)
        assert [c.hrdata for c in cpl] == [1, 2, 3]

        # Exclusive access sequence - succeeds when the location is unchanged
        await self.write(0x500, 1)
        cpl = await self.read(0x500, hexcl=1, hmaster=1)
        assert cpl.hexokay == 1
        cpl = await self.write(0x500, int(cpl.hrdata) + 1, hexcl=1, hmaster=1)
        assert cpl.hexokay == 1
        cpl = await self.read(0x500)
        assert cpl.hrdata == 2

        # ... and fails when another Manager writes the location in between
        cpl = await self.read(0x500, hexcl=1, hmaster=1)
        await self.write(0x500, 7, hmaster=2)
        cpl = await self.write(0x500, int(cpl.hrdata) + 1, hexcl=1, hmaster=1)
        assert cpl.hexokay == 0
        cpl = await self.read(0x500)
        assert cpl.hrdata == 7

        # Accesses outside the memory are given an ERROR response
        cpl = await self.read(0x8000)
        assert cpl.hresp == HResp.ERROR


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
    Example directed test against the memory completer
        - Byte, halfword and word transfers, sparse writes and bursts
        - Exclusive access sequences that pass and fail
        - ERROR response outside the memory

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
    avl.Factory.set_variable("*.agent.rdrv.rate_limit", lambda : 0.5)
    avl.Factory.set_variable("*.agent.rdrv.burst_rate", lambda : 0.5)
    avl.Factory.set_variable("*.agent.cdrv.rate_limit", lambda : 0.5)

    # Set the range for the completer driver
    avl.Factory.set_variable("*.agent.cdrv.ranges", [(0x0000, 0x4000)])

    avl.Factory.set_override_by_type(avl_ahb.CplDriver, avl_ahb.CplMemoryDriver)
    avl.Factory.set_override_by_type(avl_ahb.ReqSequence, DirectedSequence)
    e = example_env("env", None)
    await e.start()
