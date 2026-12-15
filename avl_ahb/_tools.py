# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library Tools

from importlib.resources import files


def get_verilog():
    """
    Print the path to the Verilog source files for the AHB agent.

    Used by the avl-ahb-get-verilog command to add the interface to a build.
    """
    path = files("avl_ahb.rtl").joinpath("avl_ahb.sv")
    print(path)
