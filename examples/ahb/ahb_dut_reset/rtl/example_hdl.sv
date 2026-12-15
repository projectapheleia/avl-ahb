module example_hdl ();

  timeunit 1ns;
  timeprecision 1ps;

  logic clk;
  logic rst_n;

  ahb_if #(.ADDR_WIDTH(12), .DATA_WIDTH(32), .VERSION(3)) u_ahb ();

  assign u_ahb.hclk    = clk;
  assign u_ahb.hresetn = rst_n;
  assign u_ahb.hready  = u_ahb.hreadyout;

  // Icarus only creates VPI handles for interface members referenced by RTL.
  // These signals are driven solely from Python, so without a reference here
  // the VIP cannot bind to them.
  initial begin : keep_vpi
    logic unused;
    unused = ^{u_ahb.haddr, u_ahb.hsel, u_ahb.htrans, u_ahb.hwrite, u_ahb.hsize, u_ahb.hburst,
               u_ahb.hprot, u_ahb.hmastlock, u_ahb.hwdata, u_ahb.hrdata, u_ahb.hresp};
  end

  initial begin
    clk = 1'b0;
    forever #5 clk = ~clk;
  end

  initial begin
    rst_n = 1'b0;     // X -> 0 in time step 0
    #100;
    rst_n = 1'b1;

    // Second reset in the middle of traffic
    #500;
    rst_n = 1'b0;
    #100;
    rst_n = 1'b1;
  end

endmodule : example_hdl
