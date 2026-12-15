module example_hdl();


    logic clk, rst_n;

    ahb_if#(.VERSION(3),
            .HSEL_WIDTH(3),
            .ADDR_WIDTH(16),
            .DATA_WIDTH(16))  ahb_if();

    assign ahb_if.hclk = clk;
    assign ahb_if.hresetn = rst_n;
    assign ahb_if.hready = ahb_if.hreadyout;

endmodule : example_hdl
