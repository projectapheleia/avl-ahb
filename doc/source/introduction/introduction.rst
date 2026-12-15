Welcome to AVL-AHB's Documentation
==================================

What is AVL?
------------

**AVL** is the Apheleia Verification Library.

For full details see `AVL Documentation <https://avl-core.readthedocs.io/en/latest/>`_.

What is AHB?
------------

**AHB** is the AMBA Advanced High-performance Bus. The specification uses the term AHB for both of its interfaces:

- **AHB-Lite** - the single Manager interface defined in Issue A of the specification.
- **AHB5** - AHB-Lite with optional extensions, defined in Issues B and C.

For full details see `AHB Documentation <https://developer.arm.com/documentation/ihi0033/latest/>`_.

Why Use AVL-AHB?
----------------

AVL-AHB is a library designed to simplify the verification of AHB-based designs using the AVL framework. \
It provides a requester (Manager), completers (Subordinates), a monitor with protocol checks, functional coverage, \
a bandwidth monitor and trace generation.

Most importantly AVL-AHB is designed to be easy and quick to integrate into your existing projects. \
A single SystemVerilog interface connects the AVL environment to your AHB design, \
ensuring the VIP and design parameters are aligned.
