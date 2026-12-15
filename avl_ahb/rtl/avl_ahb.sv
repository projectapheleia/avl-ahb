// Copyright 2026 Apheleia
//
// Description:
// Apheleia Verification Library AHB Interface
// As defined in https://developer.arm.com/documentation/ihi0033/latest/
//
// VERSION 3 is AHB-Lite (Issue A) and VERSION 5 is AHB5 (Issues B and C).
// Extended_Memory_Types is implied by HPROT_WIDTH == 7.
// Endian, Stable_Between_Clock and Multi_Copy_Atomicity add no signals and are not parameters.

`define AVL_AHB_IMPL_CHECK(cond, signal) \
if (``cond`` == 1) begin : ``signal``_cond \
    initial begin \
        #0.1; \
        @(``signal``) $fatal(1, "%m: ``signal`` not supported in configuration");\
    end \
end : ``signal``_cond

interface ahb_if #(parameter string CLASSIFICATION      = "AHB",
                   parameter int    VERSION             = 3,
                   parameter int    HSEL_WIDTH          = 1,
                   parameter int    ADDR_WIDTH          = 32,
                   parameter int    DATA_WIDTH          = 32,
                   parameter int    HBURST_WIDTH        = 3,
                   parameter int    HPROT_WIDTH         = 4,
                   parameter int    HMASTER_WIDTH       = 0,
                   parameter bit    Secure_Transfers    = 0,
                   parameter bit    Exclusive_Transfers = 0,
                   parameter bit    Write_Strobes       = 0,
                   parameter string Check_Type          = "False",
                   parameter int    USER_REQ_WIDTH      = 0,
                   parameter int    USER_DATA_WIDTH     = 0,
                   parameter int    USER_RESP_WIDTH     = 0)();

    localparam STRB_WIDTH = int'(DATA_WIDTH/8);
    localparam PARITY     = int'((VERSION >= 5) && (Check_Type == "Odd_Parity_Byte_All"));

    // Width of a byte parity check signal covering a payload of the given width
    function automatic int chk_width(input int width);
        return (width + 7) / 8;
    endfunction

    // Global
    logic                                                       hclk;
    logic                                                       hresetn;

    // Manager
    logic [ADDR_WIDTH-1:0]                                      haddr;
    logic [2:0]                                                 hburst;
    logic                                                       hmastlock;
    logic [HPROT_WIDTH > 0 ? HPROT_WIDTH-1 : 0 : 0]             hprot;
    logic [2:0]                                                 hsize;
    logic                                                       hnonsec;
    logic                                                       hexcl;
    logic [HMASTER_WIDTH > 0 ? HMASTER_WIDTH-1 : 0 : 0]         hmaster;
    logic [1:0]                                                 htrans;
    logic [DATA_WIDTH-1:0]                                      hwdata;
    logic [STRB_WIDTH-1:0]                                      hwstrb;
    logic                                                       hwrite;
    logic [USER_REQ_WIDTH  > 0 ? USER_REQ_WIDTH-1  : 0 : 0]     hauser;
    logic [USER_DATA_WIDTH > 0 ? USER_DATA_WIDTH-1 : 0 : 0]     hwuser;

    // Subordinate
    logic [DATA_WIDTH-1:0]                                      hrdata;
    logic                                                       hreadyout;
    logic                                                       hresp;
    logic                                                       hexokay;
    logic [USER_DATA_WIDTH > 0 ? USER_DATA_WIDTH-1 : 0 : 0]     hruser;
    logic [USER_RESP_WIDTH > 0 ? USER_RESP_WIDTH-1 : 0 : 0]     hbuser;

    // Decoder and multiplexor
    logic [HSEL_WIDTH-1:0]                                      hsel;
    logic                                                       hready;

    // Parity check signals (Check_Type == "Odd_Parity_Byte_All")
    logic                                                       htranschk;
    logic [chk_width(ADDR_WIDTH)-1:0]                           haddrchk;
    logic                                                       hctrlchk1;
    logic                                                       hctrlchk2;
    logic                                                       hprotchk;
    logic [chk_width(STRB_WIDTH)-1:0]                           hwstrbchk;
    logic [STRB_WIDTH-1:0]                                      hwdatachk;
    logic [STRB_WIDTH-1:0]                                      hrdatachk;
    logic                                                       hreadyoutchk;
    logic                                                       hreadychk;
    logic                                                       hrespchk;
    logic [HSEL_WIDTH-1:0]                                      hselchk;
    logic [chk_width(USER_REQ_WIDTH  > 0 ? USER_REQ_WIDTH  : 1)-1:0] hauserchk;
    logic [chk_width(USER_DATA_WIDTH > 0 ? USER_DATA_WIDTH : 1)-1:0] hwuserchk;
    logic [chk_width(USER_DATA_WIDTH > 0 ? USER_DATA_WIDTH : 1)-1:0] hruserchk;
    logic [chk_width(USER_RESP_WIDTH > 0 ? USER_RESP_WIDTH : 1)-1:0] hbuserchk;

    generate

        `AVL_AHB_IMPL_CHECK((HBURST_WIDTH == 0), hburst)

        `AVL_AHB_IMPL_CHECK((HPROT_WIDTH == 0), hprot)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (Secure_Transfers == 0)), hnonsec)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (Exclusive_Transfers == 0)), hexcl)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (Exclusive_Transfers == 0)), hexokay)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (Exclusive_Transfers == 0) || (HMASTER_WIDTH == 0)), hmaster)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (Write_Strobes == 0)), hwstrb)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (USER_REQ_WIDTH == 0)), hauser)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (USER_DATA_WIDTH == 0)), hwuser)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (USER_DATA_WIDTH == 0)), hruser)

        `AVL_AHB_IMPL_CHECK(((VERSION < 5) || (USER_RESP_WIDTH == 0)), hbuser)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), htranschk)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), haddrchk)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), hctrlchk1)

        `AVL_AHB_IMPL_CHECK(((PARITY == 0) || (Exclusive_Transfers == 0)), hctrlchk2)

        `AVL_AHB_IMPL_CHECK(((PARITY == 0) || (HPROT_WIDTH == 0)), hprotchk)

        `AVL_AHB_IMPL_CHECK(((PARITY == 0) || (Write_Strobes == 0)), hwstrbchk)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), hwdatachk)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), hrdatachk)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), hreadyoutchk)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), hreadychk)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), hrespchk)

        `AVL_AHB_IMPL_CHECK((PARITY == 0), hselchk)

        `AVL_AHB_IMPL_CHECK(((PARITY == 0) || (USER_REQ_WIDTH == 0)), hauserchk)

        `AVL_AHB_IMPL_CHECK(((PARITY == 0) || (USER_DATA_WIDTH == 0)), hwuserchk)

        `AVL_AHB_IMPL_CHECK(((PARITY == 0) || (USER_DATA_WIDTH == 0)), hruserchk)

        `AVL_AHB_IMPL_CHECK(((PARITY == 0) || (USER_RESP_WIDTH == 0)), hbuserchk)

    endgenerate

endinterface : ahb_if

`undef AVL_AHB_IMPL_CHECK
