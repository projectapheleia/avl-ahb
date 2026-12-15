module example_hdl();


    logic clk, rst_n;

    // No HBURST (all bursts are INCR) and no HPROT
    ahb_if#(.VERSION(3),
            .ADDR_WIDTH(12),
            .DATA_WIDTH(8),
            .HBURST_WIDTH(0),
            .HPROT_WIDTH(0))  ahb_if();

    assign ahb_if.hclk = clk;
    assign ahb_if.hresetn = rst_n;
    assign ahb_if.hready = ahb_if.hreadyout;

endmodule : example_hdl
