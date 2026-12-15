# Copyright 2026 Apheleia
#
# Description:
# Apheleia Verification Library AHB Encodings

from enum import IntEnum


class HTrans(IntEnum):
    """Transfer type encoding (HTRANS)"""

    IDLE = 0b00
    BUSY = 0b01
    NONSEQ = 0b10
    SEQ = 0b11


class HBurst(IntEnum):
    """Burst type encoding (HBURST)"""

    SINGLE = 0b000
    INCR = 0b001
    WRAP4 = 0b010
    INCR4 = 0b011
    WRAP8 = 0b100
    INCR8 = 0b101
    WRAP16 = 0b110
    INCR16 = 0b111


class HSize(IntEnum):
    """Transfer size encoding (HSIZE) - bytes per transfer is 2**HSIZE"""

    BYTE = 0b000
    HALFWORD = 0b001
    WORD = 0b010
    DOUBLEWORD = 0b011
    LINE4 = 0b100
    LINE8 = 0b101
    BITS512 = 0b110
    BITS1024 = 0b111


class HResp(IntEnum):
    """Transfer response encoding (HRESP)"""

    OKAY = 0
    ERROR = 1


def burst_beats(hburst: int) -> int | None:
    """
    Number of beats in a burst

    :param hburst: Burst type
    :type hburst: int
    :return: Number of beats, or None for an undefined length (INCR) burst
    :rtype: int or None
    """
    return {
        HBurst.SINGLE: 1,
        HBurst.INCR: None,
        HBurst.WRAP4: 4,
        HBurst.INCR4: 4,
        HBurst.WRAP8: 8,
        HBurst.INCR8: 8,
        HBurst.WRAP16: 16,
        HBurst.INCR16: 16,
    }[HBurst(hburst)]


def burst_wraps(hburst: int) -> bool:
    """
    Is the burst a wrapping burst

    :param hburst: Burst type
    :type hburst: int
    :return: True for WRAP4, WRAP8 and WRAP16
    :rtype: bool
    """
    return hburst in (HBurst.WRAP4, HBurst.WRAP8, HBurst.WRAP16)


def next_address(haddr: int, hsize: int, hburst: int) -> int:
    """
    Address of the next beat in a burst

    Incrementing bursts add the transfer size. Wrapping bursts wrap at the boundary given by
    the number of beats times the transfer size.

    :param haddr: Address of the current beat
    :type haddr: int
    :param hsize: Transfer size
    :type hsize: int
    :param hburst: Burst type
    :type hburst: int
    :return: Address of the next beat
    :rtype: int
    """
    nbytes = 1 << hsize
    if burst_wraps(hburst):
        boundary = burst_beats(hburst) * nbytes
        base = haddr & ~(boundary - 1)
        return base | ((haddr + nbytes) & (boundary - 1))
    return haddr + nbytes


def active_lanes(haddr: int, hsize: int, strb_width: int) -> int:
    """
    Byte lanes used by a transfer (little-endian)

    :param haddr: Address of the transfer
    :type haddr: int
    :param hsize: Transfer size
    :type hsize: int
    :param strb_width: Number of byte lanes on the data bus
    :type strb_width: int
    :return: Bit mask of the active byte lanes
    :rtype: int
    """
    nbytes = min(1 << hsize, strb_width)
    offset = haddr & (strb_width - 1) & ~(nbytes - 1)
    return ((1 << nbytes) - 1) << offset


def lane_mask(lanes: int, strb_width: int) -> int:
    """
    Expand a byte lane mask to a data bus mask

    :param lanes: Bit mask of byte lanes
    :type lanes: int
    :param strb_width: Number of byte lanes on the data bus
    :type strb_width: int
    :return: Bit mask of the data bus
    :rtype: int
    """
    mask = 0
    for i in range(strb_width):
        if lanes & (1 << i):
            mask |= 0xFF << (8 * i)
    return mask


def hprot_legal(hprot: int) -> bool:
    """
    Is a 7-bit HPROT value one of the permitted memory types (Extended_Memory_Types)

    HPROT[1:0] are unconstrained. HPROT[6:2] must be one of the combinations
    the specification permits.

    :param hprot: HPROT value
    :type hprot: int
    :return: True if permitted
    :rtype: bool
    """
    shareable, allocate, lookup, modifiable, bufferable = [(hprot >> b) & 1 for b in (6, 5, 4, 3, 2)]

    if not modifiable:
        # Device-nE, Device-E
        return not (shareable or allocate or lookup)
    if not lookup:
        # Normal Non-cacheable (Non-shareable or Shareable)
        return not (allocate or bufferable)
    # Write-through or Write-back (Non-shareable or Shareable)
    return True

__all__ = ["HTrans", "HBurst", "HSize", "HResp", "burst_beats", "burst_wraps", "next_address", "active_lanes", "lane_mask", "hprot_legal"]
