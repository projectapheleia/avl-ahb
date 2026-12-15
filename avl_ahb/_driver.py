# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Base Driver


import asyncio

import avl
import cocotb
from cocotb.triggers import FallingEdge, First

from ._item import SequenceItem


class Driver(avl.Driver):

    def __init__(self, name: str, parent: avl.Component) -> None:
        """
        Initialize the Driver for the AHB agent.

        :param name: Name of the driver instance
        :type name: str
        :param parent: Parent component
        :type parent: Component
        """
        super().__init__(name, parent)

        self.i_f = avl.Factory.get_variable(f"{self.get_full_name()}.i_f", None)
        self.rate_limit = avl.Factory.get_variable(f"{self.get_full_name()}.rate_limit", lambda : 1.0)
        """Rate limit - callable returning a probability (0.0 - 1.0), default 1.0. The requester applies it to starting bursts, the completer to wait states"""

        if not callable(self.rate_limit):
            raise TypeError("rate_limit must be a callable (lambda function) that returns a float between 0.0 and 1.0")

    def in_reset(self) -> bool:
        """
        Is the bus in reset

        An unknown reset (X or Z) is treated as reset.

        :return: True when HRESETn is not HIGH
        :rtype: bool
        """
        try:
            return self.i_f.get("hresetn") != 1
        except ValueError:
            return True

    async def reset(self) -> None:
        """
        Reset the driver by setting all signals to their default values.

        Must be implemented by subclasses - can be overridden to add randomization or other behavior.
        """

        raise NotImplementedError("Reset method must be implemented in subclasses")

    async def wait_on_reset(self) -> None:
        """
        Wait for a falling edge of HRESETn and then call the reset method.
        run_phase() runs this alongside drive() so that a reset interrupts the transfer in progress.
        """

        try:
            await FallingEdge(self.i_f.hresetn)
            await self.reset()
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

    async def quiesce(self) -> None:
        """
        Quiesce the driver between transfers.

        By default calls reset() to set all signals to their default values.
        Can be overridden in subclasses to add randomization or other behavior.
        """

        await self.reset()

    async def drive(self, item : SequenceItem) -> None:
        """
        Drive the signals based on the provided sequence item.
        This method is called to drive the signals of the AHB interface.

        :param item: The sequence item containing the values to drive
        :type item: SequenceItem
        """
        raise NotImplementedError("Drive method must be implemented in subclasses")

    async def get_next_item(self, item : SequenceItem = None) -> SequenceItem:
        """
        Get the next sequence item.

        For the completion driver this method waits for a transfer addressed to the completer
        and returns it, ready for the completion side to be decided.

        :param item: The previously interrupted item, defaults to None
        :type item: SequenceItem, optional
        :return: The next sequence item
        :rtype: SequenceItem
        :raises NotImplementedError: If the method is not implemented in subclasses
        """

        raise NotImplementedError("get_next_item method must be implemented in subclasses")

    async def run_phase(self):
        """
        Run phase for the Driver.

        Repeatedly gets the next item and drives it, abandoning the item if the bus is reset.
        """
        item = None

        # Start from reset state
        await self.reset()

        while True:
            item = await self.get_next_item(item)

            drive_task = cocotb.start_soon(self.drive(item))
            reset_task = cocotb.start_soon(self.wait_on_reset())

            await First(drive_task.complete, reset_task.complete)

            if drive_task.done():
                item = None

            for t in [drive_task, reset_task]:
                if not t.done():
                    t.cancel()

__all__ = ["Driver"]
