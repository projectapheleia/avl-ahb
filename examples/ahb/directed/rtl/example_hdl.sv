module example_hdl();


    logic clk, rst_n;

    ahb_if#(.VERSION(5),
            .ADDR_WIDTH(16),
            .DATA_WIDTH(32),
            .Exclusive_Transfers(1),
            .HMASTER_WIDTH(2),
            .Write_Strobes(1))  ahb_if();

    assign ahb_if.hclk = clk;
    assign ahb_if.hresetn = rst_n;
    assign ahb_if.hready = ahb_if.hreadyout;

endmodule : example_hdl
