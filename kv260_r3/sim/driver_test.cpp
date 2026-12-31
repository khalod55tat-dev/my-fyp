// Runs the real host code (host/bs_r3.c, built with -DSIM) against the Verilated R3 core: int16 x in, int64 y out.
#define main bench_main
#include "bench.cpp"
#undef main
extern "C" { uint32_t (*sim_rd)(uint32_t); void (*sim_wr)(uint32_t,uint32_t);
int64_t bs_run(volatile uint32_t*,uint32_t*,uint32_t,const int16_t*,int,void*,void*,const void*,void*,int64_t*,int,int,int,uint64_t*); }
static Bench*B; static u rdf(u a){return B->rd(a);} static void wrf(u a,u d){B->wr(a,d);}
static long bits(const vec&v,size_t at,int n){long r=0;for(int i=0;i<n;i++)r|=long(v[(at+i)>>3]>>((at+i)&7)&1)<<i;return r<<(64-n)>>(64-n);}
int main(int c,char**v){sim_rd=rdf;sim_wr=wrf;int bad=0;
 for(int i=2;i<c;i++){Bench b(v[1],v[i],"");B=&b;b.run();                       // first job loads the image
  int d=b.cmd[5]&65535,tiles=(b.cmd[5]>>16)/1024,nx=d*LANES; vector<int16_t>x(nx);for(int j=0;j<nx;j++)x[j]=bits(b.x,9L*j,9);
  vec want=b.x;fill(b.x.begin(),b.x.end(),0xEE);fill(b.actual.begin(),b.actual.end(),0xA5);b.sel=b.got=b.reads=0;
  vector<uint64_t>xt(b.x.size()/8),yt(b.y.size()/8+2);vector<int64_t>y(1024*tiles*LANES);uint64_t t[5];
  auto r=bs_run(nullptr,b.cmd,b.cmd[1]+1,x.data(),nx,b.x.data(),xt.data(),b.actual.data(),yt.data(),y.data(),tiles,LANES,0,t);
  int miss=r!=0||b.x!=want; for(int T=0;T<tiles;T++)for(int q=0;q<16;q++)for(int m=0;m<16;m++)for(int k=0;k<LANES;k++)for(int j=0;j<4;j++)
   miss+=y[(size_t)k*tiles*1024+T*1024+64*q+m+16*j]!=bits(b.y,37L*((((T*16+q)*16+m)*LANES+k)*4+j),37);
  printf("%s host path: %s\n",v[i],miss?"WRONG":"exact");bad+=miss!=0;}
 return bad!=0;}
