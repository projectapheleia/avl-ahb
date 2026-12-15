module example_hdl();


    logic clk, rst_n;

    ahb_if#(.VERSION(5),
            .ADDR_WIDTH(16),
            .DATA_WIDTH(64),
            .HPROT_WIDTH(7),
            .HMASTER_WIDTH(4),
            .Secure_Transfers(1),
            .Exclusive_Transfers(1),
            .Write_Strobes(1),
            .Check_Type("Odd_Parity_Byte_All"),
            .USER_REQ_WIDTH(4),
            .USER_DATA_WIDTH(8),
            .USER_RESP_WIDTH(2))  ahb_if();

    assign ahb_if.hclk = clk;
    assign ahb_if.hresetn = rst_n;
    assign ahb_if.hready = ahb_if.hreadyout;
    assign ahb_if.hreadychk = ahb_if.hreadyoutchk;

endmodule : example_hdl
