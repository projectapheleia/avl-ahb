# AVL-AHB - Apheleia Verification Library AMBA AHB Verification Component

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)


AVL-AHB has been developed by experienced, industry professional verification engineers to provide a simple, \
extensible verification component for the [AMBA AHB Bus](https://developer.arm.com/documentation/ihi0033/latest/) \
developed in [Python](https://www.python.org/) and the [AVL](https://avl-core.readthedocs.io/en/latest/index.html) library.

AVL is built on the [CocoTB](https://docs.cocotb.org/en/stable/) framework, but aims to combine the best elements of \
[UVM](https://accellera.org/community/uvm) in a more engineer friendly and efficient way.

## CocoTB 2.0

AVL-AHB requires CocoTB 2.0 or later. See https://docs.cocotb.org/en/development/upgrade-2.0.html if you are upgrading an existing environment.

## Protocol Features

AVL-AHB supports both interfaces of Issue C of the AMBA AHB Protocol Specification:

- **AHB-Lite** (`VERSION = 3`) - the single Manager interface of Issue A.
- **AHB5** (`VERSION = 5`) - AHB-Lite with the optional extensions of Issues B and C.

Multi-Manager systems use an interconnect that presents one of these interfaces to each Manager. The arbitration signals of the earlier AMBA 2 AHB are not supported.

| Version  | Signal Name | Description | Driven By |
|----------|-------------|-------------|-----------|
| AHB-Lite | HCLK        | Bus clock; all signal timings are related to the rising edge. | Clock source |
| AHB-Lite | HRESETn     | Active-low bus reset. | Reset controller |
| AHB-Lite | HADDR       | Byte address of the transfer. | Requester |
| AHB-Lite | HBURST      | Burst type: SINGLE, INCR, WRAP4/8/16 or INCR4/8/16. Optional. | Requester |
| AHB-Lite | HMASTLOCK   | The transfer is part of a locked sequence. | Requester |
| AHB-Lite | HPROT       | Protection control; 4 bits, or 7 bits with extended memory types (AHB5). Optional. | Requester |
| AHB-Lite | HSIZE       | Transfer size. | Requester |
| AHB-Lite | HTRANS      | Transfer type: IDLE, BUSY, NONSEQ or SEQ. | Requester |
| AHB-Lite | HWDATA      | Write data bus. | Requester |
| AHB-Lite | HWRITE      | Transfer direction; high for write, low for read. | Requester |
| AHB-Lite | HSELx       | Subordinate select; one per Subordinate. | Requester (decoder) |
| AHB-Lite | HRDATA      | Read data bus. | Completer |
| AHB-Lite | HREADYOUT   | Subordinate ready; driven low to insert wait states. | Completer |
| AHB-Lite | HRESP       | Transfer response; OKAY or ERROR. | Completer |
| AHB-Lite | HREADY      | The previous transfer is complete. | Testbench (multiplexor) |
| AHB5     | HNONSEC     | Optional; the transfer is Non-secure. | Requester |
| AHB5     | HEXCL       | Optional; the transfer is part of an Exclusive access sequence. | Requester |
| AHB5     | HMASTER     | Optional; Manager identifier. | Requester |
| AHB5     | HEXOKAY     | Optional; the Exclusive Transfer succeeded. | Completer |
| AHB5     | HWSTRB      | Optional; write strobes, one per byte lane. | Requester |
| AHB5     | HAUSER      | Optional; user-defined request attribute. | Requester |
| AHB5     | HWUSER      | Optional; user-defined write data attribute. | Requester |
| AHB5     | HRUSER      | Optional; user-defined read data attribute. | Completer |
| AHB5     | HBUSER      | Optional; user-defined response attribute. | Completer |
| AHB5     | \*CHK       | Optional; odd parity check signals. | Driver of the covered signals |

## Component Features

- All AHB-Lite and AHB5 signals supported
- Simple RTL interface to interact with HDL and define parameter and configuration options
- Pipelined requester sequence, sequencer and driver with easy to control rate limiter, BUSY insertion and error handling
- Completer driver with vanilla, random and memory response patterns, including an Exclusive Access Monitor
- Monitor with protocol and parity checks
- Bandwidth monitor generating bus activity plots over user defined windows during simulation
- Functional coverage including performance measurements
- Searchable trace file generation

---

## 📦 Installation

### Using `pip`
```sh
# Standard build
pip install avl-ahb

# Development build
pip install avl-ahb[dev]
```

### Install from Source
```sh
git clone https://github.com/projectapheleia/avl-ahb.git
cd avl-ahb

# Standard build
pip install .

# Development build
pip install .[dev]
```

Alternatively if you want to create a [virtual environment](https://docs.python.org/3/library/venv.html) rather than install globally a script is provided. This installs AVL-AHB in editable mode in a local virtual environment.

This script assumes you have [Graphviz](https://graphviz.org/download/) and an appropriate simulator installed, so all examples and documentation will build out of the box.


```sh
git clone https://github.com/projectapheleia/avl-ahb.git
cd avl-ahb
source avl-ahb.sh
```

## 📖 Documentation

In order to build the documentation you must have installed the development build.

### Build from Source
```sh
cd doc
make html
<browser> build/html/index.html
```
## 🏃 Examples

In order to run all the examples you must have installed the development build.

To run all examples:

```sh
cd examples

# To run
make -j 8 sim

# To clean
make -j 8 clean
```

To run an individual example:

```sh
cd examples/THE EXAMPLE YOU WANT

# To run
make sim

# To clean
make clean
```

The examples use the [CocoTB Makefile](https://docs.cocotb.org/en/stable/building.html). `avl-ahb.sh` selects [Verilator](https://www.veripool.org/verilator/), with all waveforms generated, unless `SIM` is already set. This can be modified using the standard CocoTB build system.

---


## 🧹 Code Style & Linting

This project uses [**Ruff**](https://docs.astral.sh/ruff/) for linting and formatting.

Check code for issues:

```sh
ruff check .
```

Automatically fix common issues:

```sh
ruff check . --fix
```



## 📧 Contact

- Email: avl@projectapheleia.net
- GitHub: [projectapheleia](https://github.com/projectapheleia)
