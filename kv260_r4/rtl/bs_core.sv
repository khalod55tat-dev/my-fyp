// R4 core: the R2 register bank, command checks and job sequencer (kept as they were) around a new data path.
// Plain image formats 0 (D4) and 2 (A5) only. New read-only registers 0x74 to 0x8C, see README.md.
module bs_core #(parameter integer K=1, OUT=8)(
 input wire clk,rstn,
 input wire [11:0] ax_awaddr,input wire ax_awvalid,output wire ax_awready,
 input wire [31:0] ax_wdata,input wire [3:0] ax_wstrb,input wire ax_wvalid,output wire ax_wready,
 output reg [1:0] ax_bresp,output reg ax_bvalid,input wire ax_bready,
 input wire [11:0] ax_araddr,input wire ax_arvalid,output wire ax_arready,
 output reg [31:0] ax_rdata,output reg [1:0] ax_rresp,output reg ax_rvalid,input wire ax_rready,
 output wire [159:0] araddr,output wire [31:0] arlen,output wire [3:0] arvalid,input wire [3:0] arready,
 input wire [511:0] rdata,input wire [3:0] rvalid,rlast,input wire [7:0] rresp,output wire [3:0] rready,
 output wire [39:0] awaddr,output wire awvalid,input wire awready,output wire [127:0] wdata,
 output wire wvalid,wlast,input wire wready,input wire [1:0] bresp,input wire bvalid,output wire bready,
 output wire trace_en,output wire [11:0] trace_idx,output wire [191:0] trace_value
);
localparam IDLE=0,CHECK=1,INPUTS=3,WORK=4,OUTPUTS=5,HELD=6,ERROR=7;
reg [3:0] state;
reg [31:0] cmd[0:7];
reg [31:0] xbase,ybase,lo,hi,timeout_cfg;
reg [31:0] job,epoch,cycles,err,writes;
reg [129:0] tag;
reg committed,fresh,go,reset_counts,dyn,cache_en,weighted;
reg [1:0] ctl;                       // read control, 0x90 bits 4:3: 0 steered, 1 all planes of the used columns, 2 everything; y is the same
wire [5:0] sc_hits[0:3];
reg [4:0] byte_no;
reg [31:0] crc;
wire busy=state!=IDLE&&state!=HELD&&state!=ERROR;
wire [12:0] d=cmd[5][12:0];
wire two=cmd[5][31:16]==2048;
wire [12:0] nr=two?2048:d;
wire [31:0] base=cmd[3],length=cmd[4];
wire [1:0] fmt=cmd[6][1:0];
wire [3:0] mask=cmd[6][11:8];
wire [5:0] q=cmd[6][21:16];
wire [129:0] identity={base,length,cmd[5],cmd[2],fmt};
wire [32:0] iend={1'b0,base}+length;
wire [32:0] xend={1'b0,xbase}+{23'd0,d[12:3]}*9*K;
wire [32:0] yend={1'b0,ybase}+(two?9472:4736)*K;
wire dims_ok=cmd[5]=={16'd2048,16'd1024} || cmd[5]=={16'd1024,16'd2048} || cmd[5]=={16'd1024,16'd3072};
// R4T: the only legal nr values are 2048 and 3072. Both lengths
// for each width are multiples of 128. dims_ok rejects all other shapes.
// Decode the four constants instead of multiplying on the command path.
wire len_2k = fmt[1] ? (length == 32'd2113536) : (length == 32'd1064960);
wire len_3k = fmt[1] ? (length == 32'd3170304) : (length == 32'd1597440);
wire size_ok = ((nr == 13'd2048) && len_2k) ||
               ((nr == 13'd3072) && len_3k);
wire shape_ok=dims_ok && (cmd[6]&32'hffc0f0fd)==0 && (fmt[1]?(q==27||q==33):q==4) &&
 ((K==1&&mask==1)||(K==2&&mask==3)||(K==4&&(mask==7||mask==15)));
wire spans_ok=(lo<hi && hi<=32'h80000000 && base[11:0]==0 && xbase[6:0]==0 && ybase[6:0]==0 &&
 base>=lo && xbase>=lo && ybase>=lo && iend<={1'b0,hi} && xend<={1'b0,hi} && yend<={1'b0,hi} &&
 (iend<={1'b0,xbase} || xend<={1'b0,base})&&(iend<={1'b0,ybase} || yend<={1'b0,base})&&(xend<={1'b0,ybase} || yend<={1'b0,xbase}));
function automatic [31:0] crc8(input [31:0] c,input [7:0] b);
 reg [31:0] v;integer i;
 begin v=c^{24'd0,b};for(i=0;i<8;i=i+1)v=(v>>1)^(v[0]?32'hedb88320:0);crc8=v;end
endfunction
wire [31:0] crcword=cmd[byte_no[4:2]];
wire [31:0] continued=crc8(crc,crcword[byte_no[1:0]*8+:8]);
// AXI-Lite AW and W are independent, including a data-first transfer.
reg hold_a,hold_w;
reg [11:0] wa;reg [31:0] wd;reg [3:0] ws;
assign ax_awready=rstn&&!hold_a&&!ax_bvalid;
assign ax_wready=rstn&&!hold_w&&!ax_bvalid;
assign ax_arready=rstn&&!ax_rvalid;
wire write=hold_a&&hold_w&&!ax_bvalid;
wire action=write&&wa==4&&ws==15;
wire launch=action&&state==IDLE&&(wd==1||wd==2);
wire ack=action&&wd==4&&state==HELD;
wire [31:0] bm={{8{ws[3]}},{8{ws[2]}},{8{ws[1]}},{8{ws[0]}}};
function automatic [31:0] update(input [31:0] old);
 begin update=(old&~bm)|(wd&bm);end
endfunction
integer h;
always @(posedge clk)begin
 if(!rstn)begin
  hold_a<=0;hold_w<=0;ax_bvalid<=0;ax_bresp<=0;
  for(h=0;h<8;h=h+1)cmd[h]<=0;
  xbase<=0;ybase<=0;lo<=0;hi<=0;timeout_cfg<=32'd100000000;dyn<=0;cache_en<=0;weighted<=0;ctl<=0;
 end else begin
  if(ax_awvalid&&ax_awready)begin wa<=ax_awaddr;hold_a<=1;end
  if(ax_wvalid&&ax_wready)begin wd<=ax_wdata;ws<=ax_wstrb;hold_w<=1;end
  if(ax_bvalid&&ax_bready)ax_bvalid<=0;
  if(write)begin
   ax_bvalid<=1;hold_a<=0;hold_w<=0;ax_bresp<=0;
   if(launch||ack)ax_bresp<=0;
   else if(state!=IDLE||wa[1:0]!=0)ax_bresp<=2;
   else if(wa>=32&&wa<=60)cmd[wa[4:2]]<=update(cmd[wa[4:2]]);
   else case(wa)
    12'h040:xbase<=update(xbase);
    12'h044:ybase<=update(ybase);
    12'h048:lo<=update(lo);
    12'h04c:hi<=update(hi);
    12'h050:timeout_cfg<=update(timeout_cfg);
    12'h090:if(ws[0])begin dyn<=wd[0];cache_en<=wd[1];weighted<=wd[2];ctl<=(wd[4:3]==2'd3) ? 2'd0 : wd[4:3];end
    default:ax_bresp<=2;
   endcase
  end
 end
end
wire sel_req,sel_short,sel_done,sel_bad,x_phase,put;
wire [31:0] sa;
wire [9:0] windex;wire [191:0] wvalues;wire [5:0] xgroups;
wire [3:0] v,quiet,waiting,last_ready,e_dv;wire [511:0] dat;
wire [15:0] rerr;
wire [31:0] beats[0:3],bursts[0:3];
wire [16*K*37-1:0] results;
wire e_v,e_end,started,written,write_bad;wire [7:0] e_a;
wire [3:0] port_ready,ask,gnt;
wire [4:0] g;wire g_tile,g_last,g_empty;
wire [4:0] pg=5'(windex>>(K==1?3:K==2?4:5));
reg any;integer w;
always @* begin any=ctl[1];for(w=0;w<16;w=w+1)any=any|(wvalues[12*w+9+:3]!=0);end
// Estimate shared weight work from the union of K selected depths.
localparam integer COLUMNS = 16/K;
reg [2:0] depmax[0:COLUMNS-1];
reg [6:0] score;
integer u,l;
always @* begin
 score=0;
 for(u=0;u<COLUMNS;u=u+1) begin
  depmax[u]=0;
  for(l=0;l<K;l=l+1) if(wvalues[12*(u*K+l)+9+:3]>depmax[u])
   depmax[u]=wvalues[12*(u*K+l)+9+:3];
  score=score+7'(depmax[u]);
 end
end
bs_deal deal(.clk(clk),.weighted(weighted),.word_cost(score),.rstn(rstn),.go(go),.dyn(dyn),.two(two),.put(put),.pg(pg),.any(any),.groups(xgroups),.all_in(sel_done),
 .ask(ask),.gnt(gnt),.g(g),.g_tile(g_tile),.g_last(g_last),.g_empty(g_empty));
assign trace_en=put;
assign trace_idx={2'd0,windex}<<(K==1?4:K==2?3:2);
assign trace_value=wvalues;
bs_select #(.K(K)) selector(.clk(clk),.rstn(rstn),.go(go),.d10(d[11:10]),.a5(fmt[1]),.q33(q[5]),.mask(mask),.base(xbase),
 .req_v(sel_req),.req_a(sa),.req_short(sel_short),.req_r(port_ready[0]),.b_v(v[0]),.b_d(dat[127:0]),.x_phase(x_phase),
 .put(put),.index(windex),.values(wvalues),.groups(xgroups),.done(sel_done),.bad(sel_bad));
generate for(genvar p=0;p<4;p=p+1)begin:port
 wire request;wire [31:0] pa;wire take;
 wire own=(p==0)&&x_phase;                  // port 0 fetches x first
 bs_port #(.OUT(OUT)) reader(.clk(clk),.rstn(rstn),.clear(reset_counts),
  .req_v(own?sel_req:request),.req_a(own?sa:pa),.req_short(own&&sel_short),.req_r(port_ready[p]),
  .b_v(v[p]),.b_d(dat[p*128+:128]),.b_r(own||take),.fault(rerr[p*4+:4]),
  .araddr(araddr[40*p+:40]),.arlen(arlen[8*p+:8]),.arvalid(arvalid[p]),.arready(arready[p]),
  .rdata(rdata[p*128+:128]),.rvalid(rvalid[p]),.rlast(rlast[p]),.rresp(rresp[2*p+:2]),.rready(rready[p]),
  .beats(beats[p]),.bursts(bursts[p]),.waiting(waiting[p]),.idle(quiet[p]));
 bs_slice #(.K(K),.OUT(OUT)) slice(.clk(clk),.fresh_start(go&&fresh),.launch(go),.cache_en(cache_en),.sc_hits(sc_hits[p]),.rstn(rstn),.d10(d[11:10]),.n10(nr[11:10]),.a5(fmt[1]),.ctl(ctl),.base(base),
  .xwe(put),.xi(windex),.xv(wvalues),.ask(ask[p]),.gnt(gnt[p]),.g(g),.g_tile(g_tile),.g_last(g_last),.g_empty(g_empty),
  .rq_v(request),.rq_a(pa),.rq_r(port_ready[p]&&!own),.b_v(v[p]&&!own),.b_d(dat[p*128+:128]),.b_r(take),
  .last_ready(last_ready[p]),.e_v(e_v),.e_end(e_end),.e_a(e_a),.e_dv(e_dv[p]),.e_d(results[p*4*K*37+:4*K*37]));
end endgenerate
bs_writer #(.K(K)) writer(.clk(clk),.rstn(rstn),.go(go),.two(two),.base(ybase),.ready_all(&last_ready),
 .e_v(e_v),.e_end(e_end),.e_a(e_a),.e_dv(e_dv[0]),.e_d(results),.started(started),.done(written),.bad(write_bad),
 .awaddr(awaddr),.awvalid(awvalid),.awready(awready),.wdata(wdata),.wvalid(wvalid),.wlast(wlast),.wready(wready),
 .bresp(bresp),.bvalid(bvalid),.bready(bready));
// Where the time goes, readable after each job (cycles since launch, or summed over the four ports).
reg [31:0] t_cut,t_first,t_drain,n_wait,n_push,n_quiet;
wire [2:0] c_wait={2'd0,waiting[0]}+waiting[1]+waiting[2]+waiting[3];
wire [3:0] stuck=rvalid&~rready;
wire [2:0] c_push={2'd0,stuck[0]}+stuck[1]+stuck[2]+stuck[3];
wire [2:0] c_quiet={2'd0,quiet[0]}+quiet[1]+quiet[2]+quiet[3];
always @(posedge clk)begin
 if(!rstn||reset_counts)begin t_cut<=0;t_first<=0;t_drain<=0;n_wait<=0;n_push<=0;n_quiet<=0;end
 else if(busy)begin
  if(sel_done)t_cut<=cycles;
  if(t_first==0&&!x_phase&&state!=CHECK&&|rvalid)t_first<=cycles;
  if(started)t_drain<=cycles;
  n_wait<=n_wait+32'(c_wait);n_push<=n_push+32'(c_push);
  if(state==INPUTS||state==WORK)n_quiet<=n_quiet+32'(c_quiet);
 end
end
wire [31:0] fault_code=|rerr?{8'h10,8'b0,rerr}:sel_bad?7:write_bad?9:(busy && cycles>=timeout_cfg)?10:0;
always @(posedge clk)begin
 if(!rstn)begin
  state<=IDLE;committed<=0;epoch<=0;job<=0;err<=0;cycles<=0;writes<=0;
  go<=0;reset_counts<=0;
  crc<=0;byte_no<=0;fresh<=0;tag<=0;
 end else begin
  go<=0;reset_counts<=0;
  if(busy)cycles<=cycles+1;
  if(wvalid&&wready)writes<=writes+1;
  if(fault_code!=0 && state!=ERROR)begin
   state<=ERROR;err<=fault_code;committed<=0;
  end else case(state)
   IDLE:if(launch)begin
    cycles<=0;writes<=0;reset_counts<=1;
    state<=CHECK;crc<=32'hffffffff;byte_no<=0;fresh<=wd==1;
    if(wd==1)committed<=0;
   end
   CHECK:begin
    crc<=continued;
    if(byte_no<27)byte_no<=byte_no+1;
    else if(cmd[0]!=32'h31465342||~continued!=cmd[7])begin err<=1;state<=ERROR;end
    else if(!shape_ok||!size_ok)begin err<=2;state<=ERROR;end
    else if(!spans_ok)begin err<=3;state<=ERROR;end
    else if(cmd[1]<=job||cmd[2]==0||(fresh?cmd[2]<=epoch:(!committed||identity!=tag)))begin err<=4;state<=ERROR;end
    else begin
     job<=cmd[1];epoch<=cmd[2];tag<=identity;
     committed<=1;go<=1;state<=INPUTS;
    end
   end
   INPUTS:if(sel_done)state<=WORK;
   WORK:if(started)state<=OUTPUTS;
   OUTPUTS:if(written)begin
    if(writes!=(two?592:296)*K)begin err<=5;state<=ERROR;end
    else state<=HELD;
   end
   HELD:if(ack)state<=IDLE;
   ERROR:committed<=0;
   default:state<=ERROR;
  endcase
 end
end
always @(posedge clk)begin
 if(!rstn)begin ax_rvalid<=0;ax_rresp<=0;ax_rdata<=0;end
 else begin
  if(ax_rvalid&&ax_rready)ax_rvalid<=0;
  if(ax_arvalid&&ax_arready)begin
   ax_rvalid<=1;ax_rresp<=0;
   case(ax_araddr)
    0:ax_rdata<=32'h37335342;
    8:ax_rdata<={24'd0,state,(committed&&state!=ERROR),state==ERROR,state==HELD,busy};
    12:ax_rdata<=err;
    16:ax_rdata<=K;
    20:ax_rdata<=job;
    24:ax_rdata<=epoch;
    28:ax_rdata<=cycles;
    64:ax_rdata<=xbase;
    68:ax_rdata<=ybase;
    72:ax_rdata<=lo;
    76:ax_rdata<=hi;
    80:ax_rdata<=timeout_cfg;
    84:ax_rdata<=beats[0]+beats[1]+beats[2]+beats[3];
    88:ax_rdata<=bursts[0]+bursts[1]+bursts[2]+bursts[3];
    92:ax_rdata<=0;
    96:ax_rdata<=writes;
    100,104,108,112:ax_rdata<=beats[(ax_araddr-100)>>2];
    116:ax_rdata<={16'h5234,OUT[7:0],8'd2};   // "R4", bursts in flight, revision
    120:ax_rdata<=t_cut;
    124:ax_rdata<=t_first;
    128:ax_rdata<=t_drain;
    132:ax_rdata<=n_wait;
    136:ax_rdata<=n_push;
    140:ax_rdata<=n_quiet;
    144:ax_rdata<={27'd0,ctl,weighted,cache_en,dyn};
    148:ax_rdata<={26'd0,sc_hits[0]}+32'(sc_hits[1])+32'(sc_hits[2])+32'(sc_hits[3]);
    default:begin
     if(ax_araddr>=32&&ax_araddr<=60&&ax_araddr[1:0]==0)ax_rdata<=cmd[ax_araddr[4:2]];
     else begin ax_rresp<=2;ax_rdata<=0;end
    end
   endcase
  end
 end
end
endmodule
