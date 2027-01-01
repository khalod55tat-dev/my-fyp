// Test bench for bs_core, both the board version (R2) and the fast one (R3): same registers, image, x9, y37.
// AXI memory: one queue per read port, first-beat latency LAT cycles, a shared DDR rate, random stalls.
//   bench <case dir> [options] name[:fault] ...
//   LAT=  read latency in cycles (AR accepted to first R beat)     BLAT= write response latency
//   DDR=  shared DDR rate in 16-byte beats per cycle (0 = no limit) AFI=  bursts one port accepts at a time
//   OFF=  byte offset of x and y (multiple of 128)              AWSLOW= accept a write address 1 cycle in n
//   MODE= register 0x90 bits 2:0 (default 7)                   CTL= read control, bits 4:3: 1 all planes of used columns, 2 everything
//   REUSE= jobs after the first one for name:reuse (default 1; fills the scale cache)
//   STALL= percent of cycles in which a channel stalls             SEED=
#include "Vbs_core.h"
#if defined(R2_PROBE)||defined(R3_PROBE)
#include "Vbs_core___024root.h"
#endif
#include "verilated.h"
#include <cstring>
#include <deque>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std; using u=uint32_t; using U=uint64_t; using vec=vector<unsigned char>;
#define CHECK(x) do{if(!(x))throw runtime_error(string(#x)+" line "+to_string(__LINE__));}while(0)
static int envi(const char*n,int d){const char*s=getenv(n);return s?atoi(s):d;}
static double envf(const char*n,double d){const char*s=getenv(n);return s?atof(s):d;}
static u crc(const unsigned char*p,int len){u c=~0U;while(len--){c^=*p++;for(int i=0;i<8;++i)c=(c>>1)^((c&1)?0xedb88320:0);}return ~c;}
struct Burst{u addr,n;U ready;};
struct Bench{
 Vbs_core t; u cmd[8],sz[4]; U cycle=0; u rng; int LAT,BLAT,AFI,STALL; double DDR,credit=0;
 deque<Burst> q[4]; int turn=0; vec x,y,tr,blob,actual; string name,inject; u base,xb=0x1000000+envi("OFF",0),yb=0x1100000+envi("OFF",0);int AWS=envi("AWSLOW",1),MAXC=envi("MAXC",8000000);
 u hits=0,sel=0,reads=0,got=0,maxout=0; bool issued=false; U st[16]={0},cst[16]={0};
 struct AW{u addr;}; deque<u> aws; deque<U> bs; u wbeat=0,nb=0; bool held[4]={0}; U saved[4]; bool wheld=false; u wsave[5]; bool ahold=false; u asave=0;
 u rnd(){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
 bool go(){return !STALL||(int)(rnd()%100)>=STALL;}
 Bench(string dir,string file,string fault):rng(envi("SEED",991)),name(file),inject(fault){
  LAT=envi("LAT",0);BLAT=envi("BLAT",0);AFI=envi("AFI",16);STALL=envi("STALL",0);DDR=envf("DDR",0);
  ifstream s(dir+"/"+name+".test",ios::binary);CHECK(s.good());s.read((char*)cmd,32);s.read((char*)sz,16);
  auto load=[&](vec&v,u n){v.resize(n);s.read((char*)v.data(),n);CHECK(s.good());};
  load(x,sz[0]);load(y,sz[1]);load(tr,LANES*2*(cmd[5]&65535));load(blob,sz[2]);actual.assign(y.size(),0);base=cmd[3];
  CHECK(crc((unsigned char*)cmd,28)==cmd[7]);
  if(fault=="padding")x[3]|=8; if(fault=="minus256"){x[0]=0;x[1]|=1;}
  if(fault=="range")cmd[3]=0x7ffff000; if(fault=="shape")cmd[5]^=7; if(fault=="mask")cmd[6]^=0x100;
  if(fault=="format")cmd[6]|=1;
  if(fault=="zerojob")cmd[1]=0; if(fault=="reserved")cmd[6]|=1<<30; if(fault=="epoch")cmd[2]=0;
  cmd[7]=crc((unsigned char*)cmd,28)^(fault=="crc");
  t.rstn=0;t.ax_awvalid=t.ax_wvalid=t.ax_arvalid=t.ax_bready=t.ax_rready=0;t.arready=t.rvalid=t.rlast=t.rresp=t.awready=t.wready=t.bvalid=t.bresp=0;
  for(int i=0;i<5;i++){t.clk=0;t.eval();t.clk=1;t.eval();} t.rstn=1;t.clk=0;t.eval();
 }
 void tick(){
  CHECK(++cycle<(U)MAXC); t.arready=t.rvalid=t.rlast=t.rresp=0; if(DDR>0)credit=min(credit+DDR,16.0);
  turn=(turn+1)&3;
  bool sent[4]={0,0,0,0},acc[4]={0,0,0,0}; u na[4],nn[4];
  for(int k=0;k<4;k++){int i=(turn+k)&3;
   bool ar=(int)q[i].size()<AFI&&go()&&inject!="watchdog"; if(ar)t.arready|=1<<i;
   if(!q[i].empty()&&q[i][0].ready<=cycle&&go()&&(DDR==0||credit>=1)){auto&b=q[i][0];
    t.rvalid|=1<<i; const unsigned char*src=b.addr>=xb?&x.at(b.addr-xb):&blob.at(b.addr-base); memcpy(&t.rdata[4*i],src,16);
    if((b.n==1)!=(inject=="rlast"&&!issued))t.rlast|=1<<i; if(inject=="rresp"&&!issued)t.rresp|=2<<(i*2); sent[i]=true; if(DDR>0)credit-=1;}
  }
  if(inject=="unowned"&&cycle==1)t.rvalid=4;
  t.awready=aws.size()<8&&go()&&(AWS<2||rnd()%AWS==0); t.wready=go(); t.bvalid=0;t.bresp=0;
  if(!bs.empty()&&bs[0]<=cycle){t.bvalid=1;t.bresp=inject=="bresp"?2:0;}
  t.eval();
  for(int i=0;i<4;i++){
   u a=(t.araddr[(40*i)/32]>>((40*i)%32))|(i?t.araddr[40*i/32+1]<<(32-(40*i)%32):0),n=1+((t.arlen>>(8*i))&255); U cur=U(a)*256+n; bool v=t.arvalid>>i&1;
   if(held[i])CHECK(v&&cur==saved[i]); held[i]=v&&!(t.arready>>i&1); saved[i]=cur;
   if(v&&(t.arready>>i&1)){CHECK((n==8||n==16)&&!(a&127)&&(a&4095)+n*16<=4096);CHECK(((t.araddr[(40*i+32)/32]>>((40*i+32)%32))&255)==0);
    if(a>=xb)CHECK(a+n*16<=xb+x.size()); else CHECK(a>=base&&U(a)+n*16<=U(base)+blob.size()); reads+=16*n; acc[i]=true;na[i]=a;nn[i]=n;}
   if(sent[i]&&(t.rready>>i&1)){issued=true;auto&b=q[i][0];b.addr+=16;if(!--b.n)q[i].pop_front();}
   if(acc[i])q[i].push_back({na[i],nn[i],cycle+LAT}); maxout=max<u>(maxout,q[i].size());
  }
  if(ahold)CHECK(t.awvalid&&(u)t.awaddr==asave); ahold=t.awvalid&&!t.awready;asave=t.awaddr;
  if(wheld)CHECK(t.wvalid&&!memcmp(wsave,&t.wdata[0],16)&&wsave[4]==t.wlast); wheld=t.wvalid&&!t.wready; memcpy(wsave,&t.wdata[0],16);wsave[4]=t.wlast;
  if(t.bvalid&&t.bready){bs.pop_front();nb++;}
  if(t.awvalid&&t.awready){CHECK(((u)t.awaddr&127)==0);aws.push_back(t.awaddr);}
  if(t.wvalid&&t.wready){CHECK(!aws.empty());u o=aws[0]-yb+16*wbeat;CHECK(o+16<=actual.size());memcpy(&actual[o],&t.wdata[0],16);got+=16;
   CHECK(t.wlast==(wbeat==7));if(++wbeat==8){wbeat=0;aws.pop_front();bs.push_back(cycle+BLAT+(inject=="late_b"&&got==actual.size()?300:0));}}
  if(t.trace_en&&inject.empty()){
   #ifdef R3
   const int C=16/LANES;
   #else
   const int C=1;
   #endif
   CHECK((u)t.trace_idx*(C==1?1:1)==sel);
   for(int c=0;c<C;c++)for(int k=0;k<LANES;k++){int bit=12*(c*LANES+k);u r=0;for(int b=0;b<12;b++)r|=((((const u*)&t.trace_value)[(bit+b)/32]>>((bit+b)%32))&1)<<b;
    u off=2*(LANES*(sel+c)+k),g=tr[off]+256*tr[off+1]; if(r!=g){cerr<<"depth mismatch column "<<sel+c<<" lane "<<k<<" got "<<(r>>9)<<","<<(r&511)<<" want "<<(g>>9)<<","<<(g&511)<<endl;CHECK(r==g);}}
   sel+=C;}
  #ifdef R2_PROBE
  {auto*r=t.rootp;int s=r->bs_core__DOT__state;cst[s&15]++;if(s==4){st[r->bs_core__DOT__port__BRA__0__KET____DOT__slice__DOT__state&15]++;st[r->bs_core__DOT__port__BRA__1__KET____DOT__slice__DOT__state&15]++;st[r->bs_core__DOT__port__BRA__2__KET____DOT__slice__DOT__state&15]++;st[r->bs_core__DOT__port__BRA__3__KET____DOT__slice__DOT__state&15]++;}}
  #endif
  // TRACE=<file>: one line per cycle, port by port, for docs/figures.py
  #if defined(R2_PROBE)||defined(R3_PROBE)
  {static FILE*f=getenv("TRACE")?fopen(getenv("TRACE"),"w"):nullptr; if(f){auto*r=t.rootp;
   fprintf(f,"%llu %d %d",(unsigned long long)cycle,(int)r->bs_core__DOT__state,int(t.wvalid&&t.wready));
   #ifdef R2_PROBE
   #define P(p) fprintf(f," %d,%d",(int)r->bs_core__DOT__port__BRA__##p##__KET____DOT__slice__DOT__state,int((t.rvalid&t.rready)>>p&1));
   #else
   #define Q(p,n) (int)r->bs_core__DOT__port__BRA__##p##__KET____DOT__slice__DOT__##n
   #define P(p) fprintf(f," %d,%d,%d,%d",int((t.rvalid&t.rready)>>p&1),Q(p,take)?1+Q(p,t_t):0,Q(p,own_run),Q(p,fb));
   #endif
   P(0)P(1)P(2)P(3) fprintf(f,"\n");}}
  #endif
  t.clk=1;t.eval();t.clk=0;t.eval();
 }
 void wr(u a,u d,int resp=0){t.ax_awaddr=a;t.ax_wdata=d;t.ax_wstrb=15;bool first=(a&4)!=0;CHECK(t.ax_awready&&t.ax_wready);
  t.ax_awvalid=first;t.ax_wvalid=!first;tick();t.ax_awvalid=!first;t.ax_wvalid=first;tick();t.ax_awvalid=t.ax_wvalid=0;tick();CHECK(t.ax_bvalid&&t.ax_bresp==resp);tick();CHECK(t.ax_bvalid&&t.ax_bresp==resp);t.ax_bready=1;tick();t.ax_bready=0;}
 u rd(u a){t.ax_araddr=a;t.ax_arvalid=1;CHECK(t.ax_arready);tick();t.ax_arvalid=0;CHECK(t.ax_rvalid&&!t.ax_rresp);u b=t.ax_rdata;tick();CHECK(t.ax_rvalid&&b==t.ax_rdata);t.ax_rready=1;tick();t.ax_rready=0;return b;}
 void run(bool reuse=false){
  if(reuse){cmd[1]++;cmd[7]=crc((unsigned char*)cmd,28);sel=got=reads=nb=0;fill(actual.begin(),actual.end(),0);}
  CHECK(rd(0)==0x37335342&&rd(16)==LANES);
  if(inject!="unowned"){for(int i=0;i<8;i++)wr(32+4*i,cmd[i]);wr(64,xb);wr(68,inject=="overlap"?xb:yb);wr(72,0x400000);wr(76,0x1200000);
   wr(80,inject=="watchdog"?100:6000000);
   #ifdef R3
   {u m=envi("MODE",7)|envi("CTL",0)<<3;wr(144,m);CHECK(rd(144)==m);}
   #endif
   wr(4,reuse||inject=="noimage"?2:1);wr(32,0,2);}
  u status;while(true){status=rd(8);if(status&6){if(status&2)CHECK(bs.empty()&&aws.empty());break;}for(int i=0;i<7;i++)tick();}
  u err=rd(12);
  if(!inject.empty()&&inject!="late_b"){
   u want=(inject=="crc"?1:inject=="mask"||inject=="reserved"||inject=="shape"||inject=="format"?2:inject=="range"||inject=="overlap"?3:
    inject=="epoch"||inject=="zerojob"||inject=="noimage"?4:inject=="minus256"||inject=="padding"?7:inject=="bresp"?9:inject=="watchdog"?10:
    inject=="rresp"?0x10000001:inject=="rlast"?0x10000002:0x10000300);
   if(err!=want)cerr<<"error code "<<hex<<err<<" expected "<<want<<dec<<endl; CHECK((status&15)==4&&err==want);if(want<=4)CHECK(!reads);
   wr(4,4,2);CHECK(rd(12)==err);cout<<"FAULT,"<<name<<","<<inject<<","<<err<<",PASS"<<endl;return;}
  if(err)cerr<<"ERROR "<<hex<<err<<dec<<" cycle "<<cycle<<" read "<<reads<<endl;
  CHECK((status&15)==10&&err==0&&rd(20)==cmd[1]&&rd(24)==cmd[2]);
  if(actual!=y){if(getenv("DUMP")){ofstream f(getenv("DUMP"),ios::binary);f.write((char*)actual.data(),actual.size());f.write((char*)y.data(),y.size());}u i=0;while(y[i]==actual[i])i++;cerr<<name<<": first wrong byte "<<i<<" got "<<u(actual[i])<<" want "<<u(y[i])<<endl;throw runtime_error("output mismatch");}
  CHECK(got==y.size()&&rd(96)*16==got&&rd(84)*16==reads);
  if(inject.empty())CHECK(sel==(cmd[5]&65535)); u hit=1024*rd(148); CHECK(reuse||!hit); hits=hit/1024; if(!envi("CTL",0))CHECK(reads==sz[3]-hit); else {u D=cmd[5]&65535,T=(cmd[5]>>16)/1024,P=(cmd[6]&2)?4:2,e=x.size();   // controls: the same y from more bytes
   for(u g=0;g<D;g+=128){u n=0;for(u c=g;c<g+128;c++){u m=0;for(int k=0;k<LANES;k++)m|=tr[2*(LANES*c+k)+1]>>1;n+=envi("CTL",0)==2||m;}if(n)e+=T*(1024+256*P*n);} CHECK(reads==e-hit);}
  cout<<"JOB,"<<name<<","<<LANES<<","<<reuse<<","<<rd(28)<<","<<reads<<","<<rd(88)<<","<<rd(100)*16<<","<<rd(104)*16<<","<<rd(108)*16<<","<<rd(112)*16<<","<<maxout;
  #ifdef R3
  cout<<","<<hits; for(int a=120;a<=140;a+=4)cout<<","<<rd(a);
  #endif
  cout<<",PASS"<<endl;
  #ifdef R2_PROBE
  cout<<"CORE";for(int i=0;i<8;i++)cout<<","<<cst[i];cout<<endl<<"SLICE";for(int i=0;i<13;i++)cout<<","<<st[i];cout<<endl;
  #endif
  wr(4,4);CHECK((rd(8)&15)==8);
 }
};
int main(int c,char**v){Verilated::commandArgs(c,v);CHECK(c>=3);int bad=0;
 for(int i=2;i<c;i++){string job=v[i];auto s=job.find(':');string f=s==string::npos?"":job.substr(s+1);
  try{Bench b(v[1],job.substr(0,s),f=="reuse"?"":f);b.run();if(f=="reuse")for(int j=0;j<envi("REUSE",1);j++)b.run(true);}catch(exception&e){cerr<<"FAIL "<<job<<" "<<e.what()<<endl;bad++;if(getenv("FIRST"))return 1;}}
 return bad!=0;}
