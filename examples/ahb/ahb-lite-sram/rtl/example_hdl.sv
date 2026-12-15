// Simple AHB-Lite SRAM Subordinate with pseudo-random wait states

module ahb_sram #(parameter int ADDR_WIDTH = 10,
                  parameter int DATA_WIDTH = 32) (
    input  logic                    hclk,
    input  logic                    hresetn,
    input  logic                    hsel,
    input  logic [ADDR_WIDTH-1:0]   haddr,
    input  logic [1:0]              htrans,
    input  logic                    hwrite,
    input  logic [2:0]              hsize,
    input  logic [DATA_WIDTH-1:0]   hwdata,
    input  logic                    hready,
    output logic                    hreadyout,
    output logic                    hresp,
    output logic [DATA_WIDTH-1:0]   hrdata
);

    localparam int BYTES = DATA_WIDTH / 8;
    localparam int LSB   = $clog2(BYTES);

    logic [DATA_WIDTH-1:0]  mem [2**(ADDR_WIDTH-LSB)];

    logic                   valid;
    logic                   write;
    logic [ADDR_WIDTH-1:0]  addr;
    logic [BYTES-1:0]       lanes;
    logic [1:0]             wait_count;
    logic [7:0]             lfsr;

    // Byte lanes of a transfer
    function automatic logic [BYTES-1:0] active_lanes(input logic [ADDR_WIDTH-1:0] a, input logic [2:0] s);
        logic [BYTES-1:0] m;
        m = BYTES'((1 << (1 << s)) - 1);
        return m << (a[LSB-1:0] & ~((LSB'(1) << s) - 1));
    endfunction

    // Address phase
    always_ff @(posedge hclk or negedge hresetn) begin
        if (!hresetn) begin
            valid      <= 1'b0;
            write      <= 1'b0;
            addr       <= '0;
            lanes      <= '0;
            wait_count <= '0;
            lfsr       <= 8'h5a;
        end else begin
            lfsr <= {lfsr[6:0], lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
            if (hready) begin
                valid      <= hsel & htrans[1];
                write      <= hwrite;
                addr       <= haddr;
                lanes      <= active_lanes(haddr, hsize);
                wait_count <= (hsel & htrans[1]) ? lfsr[1:0] & {lfsr[2], 1'b1} : '0;
            end else if (wait_count != 0) begin
                wait_count <= wait_count - 1'b1;
            end
        end
    end

    // Data phase
    always_ff @(posedge hclk) begin
        if (valid && write && hreadyout) begin
            for (int i = 0; i < BYTES; i++) begin
                if (lanes[i]) mem[addr[ADDR_WIDTH-1:LSB]][8*i +: 8] <= hwdata[8*i +: 8];
            end
        end
    end

    assign hreadyout = !valid || (wait_count == 0);
    assign hresp     = 1'b0;
    assign hrdata    = (valid && !write && hreadyout) ? mem[addr[ADDR_WIDTH-1:LSB]] : '0;

endmodule : ahb_sram

module example_hdl();


    logic clk, rst_n;

    ahb_if#(.VERSION(3),
            .ADDR_WIDTH(10),
            .DATA_WIDTH(32))  ahb_if();

    assign ahb_if.hclk = clk;
    assign ahb_if.hresetn = rst_n;
    assign ahb_if.hready = ahb_if.hreadyout;

    ahb_sram #(.ADDR_WIDTH(10), .DATA_WIDTH(32)) u_sram (
        .hclk      (ahb_if.hclk),
        .hresetn   (ahb_if.hresetn),
        .hsel      (ahb_if.hsel[0]),
        .haddr     (ahb_if.haddr),
        .htrans    (ahb_if.htrans),
        .hwrite    (ahb_if.hwrite),
        .hsize     (ahb_if.hsize),
        .hwdata    (ahb_if.hwdata),
        .hready    (ahb_if.hready),
        .hreadyout (ahb_if.hreadyout),
        .hresp     (ahb_if.hresp),
        .hrdata    (ahb_if.hrdata)
    );

endmodule : example_hdl
