module example_hdl();


    logic clk, rst_n;

    ahb_if#(.VERSION(5),
            .ADDR_WIDTH(16),
            .DATA_WIDTH(32),
            .Check_Type("Odd_Parity_Byte_All"))  ahb_if();

    assign ahb_if.hclk = clk;
    assign ahb_if.hresetn = rst_n;
    assign ahb_if.hready = ahb_if.hreadyout;
    assign ahb_if.hreadychk = ahb_if.hreadyoutchk;

endmodule : example_hdl
