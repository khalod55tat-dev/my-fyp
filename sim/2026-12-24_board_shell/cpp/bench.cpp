// Verilator bench for the KV260 board layer (24 Dec 2026). The host side is the real driver (sw/bitsieve.h); the memory
// side is a model of four AXI4 read ports on one DDR. Modes:
//   bench cases <case dir>...            every case bit-exact, several memory timings, one device without a reset between jobs
//   bench head <case dir> <ddr.hex>      one LM-head case with a shared (large) image
//   bench probe                          STREAM jobs: checksum and beats per cycle
//   bench faults <normal> <gumbel>       bus and host errors: right fault code, recovery without a reset, or quarantine
//   bench inj <n> <normal> <gumbel>      planted RTL fault n: exit code 0 only if some check catches it
//   bench place <case dir>...            placement study (Run 38): nominal DDR, one line per case with cycles and link bytes
// Run 43: cases with a tile height h < 1 024 (w6[27:26], Run-41 vectors) run like any other case; x_src / y_dst fall back to
// x at the top of the scratchpad and y at word 0 when the default pair would overlap or overrun (a 6 144-row gate;up).
// CYCREF=<file> (lines "<case> <timing> <cycles>"): every job of 'cases' must finish within CYCTOL (default 1.03) times its
// reference count, so a planted performance fault (e.g. Run-41 FAULT 17, drain always 256 addresses) fails. The memory
// model is deterministic: with CYCREF or CYCOUT set, each job draws from its own stream seeded by SEED, case and timing, so a
// change in one job does not move the others (CYCTOL=1.0 then asks for exact equality). CYCOUT=<file> writes the reference.
// Run 44: bs_dispatch's round-robin pointer now restarts at slice 0 with every job, so a job's cycle count no longer depends on
// the jobs before it (fwd / reversed / alone identical); the CI budget is exact. RESETJOB=1 resets the PL before every job.
// Host link (Run 38, default off): LINK_BPC=<bytes per cycle> limits the R channel like a host link in series with the DDR,
// LINK_LAT=<cycles> adds that delay to every read (request + data crossing the link). Both 0 = engine next to the DDR.
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <deque>
#include <string>
#include <vector>
#include <unordered_map>
#include <memory>
#include "Vbench_top.h"
#include "verilated.h"
#include "bitsieve.h"
#include "bs_case.h"
using u64 = uint64_t; using u32 = uint32_t;

static u64 rs = 1, seed0 = 1;
static u32 rnd() { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (u32)(rs >> 16); }
static int errors = 0, checks = 0; static bool quiet = false;
static void check(bool ok, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
static void check(bool ok, const char *fmt, ...) {
  checks++; if (ok) return; errors++; if (quiet) return;
  va_list a; va_start(a, fmt); printf("  CHECK FAILED: "); vprintf(fmt, a); printf("\n"); va_end(a);
}

struct Mem {                                              // sparse 40-b physical memory, 1 MB pages
  std::unordered_map<u64, std::unique_ptr<uint8_t[]>> pg;
  uint8_t *at(u64 a) { auto &p = pg[a >> 20]; if (!p) { p.reset(new uint8_t[1 << 20]); for (int i = 0; i < 1 << 20; i += 4) { u32 v = rnd(); memcpy(&p[i], &v, 4); } } return &p[a & 0xFFFFF]; }
};
struct Timing { int lmin, lmax, par, prv, bpc; const char *name; };   // latency, % ready, % valid, DDR limit in bytes per cycle
static const Timing FAST = {40, 60, 100, 100, 64, "fast"}, NOMINAL = {40, 160, 90, 95, 54, "nominal"}, HARSH = {20, 300, 50, 60, 40, "harsh"};
struct Fault { enum K { NONE, RESP, EARLY_LAST, NO_LAST, RID, STRAY, HOLD, LOST } k = NONE; int port = 0; long beat = 0; long rel = 0; };
static long injected = 0;                                 // cycles in which a bus fault was really on the wires

struct Sim {
  Vbench_top t; Mem mem; Timing tm = NOMINAL; Fault f; u64 cyc = 0; u64 base = 0; u32 bytes = 0; int inj = 0;
  struct Rd { u64 a; int n, i; u64 t; };
  std::deque<Rd> q[4]; bool rv[4] = {}; bool pend[4] = {}; u64 pa[4] = {}; int pl[4] = {}; long nb[4] = {}, tok = 0; long reads = 0, beats = 0, out_of_image = 0;
  bool stray_now = false; int peak = 0;
  int lbpc = 0, llat = 0; long ltok = 0;                  // Run 38 host link: rate (0 = none) and extra read delay
  void newjob() { for (int p = 0; p < 4; p++) nb[p] = 0; reads = beats = 0; peak = 0; }
  void tick() {
    // drive the read channels
    u32 ar = 0, rvm = 0, rl = 0, rr = 0, rid = 0; tok += tm.bpc; if (tok > 256) tok = 256;
    if (lbpc) { ltok += lbpc; if (ltok > 256) ltok = 256; }
    int first = cyc & 3;
    for (int j = 0; j < 4; j++) {
      int p = (first + j) & 3;
      if ((int)(rnd() % 100) < tm.par) ar |= 1u << p;
      bool hit = f.k != Fault::NONE && f.port == p;
      bool blocked = hit && nb[p] >= f.beat && !q[p].empty() && (f.k == Fault::LOST || (f.k == Fault::HOLD && (long)cyc < f.rel));
      if (blocked) injected++;
      if (!rv[p] && !q[p].empty() && q[p].front().t <= cyc && tok >= 16 && (!lbpc || ltok >= 16) && !blocked && (int)(rnd() % 100) < tm.prv) { rv[p] = true; tok -= 16; if (lbpc) ltok -= 16; }
      if (rv[p]) {
        Rd &r = q[p].front(); rvm |= 1u << p; memcpy(&t.m_rdata[4 * p], mem.at(r.a + 16 * r.i), 16);
        bool last = r.i == r.n - 1;
        if (hit && nb[p] == f.beat && f.k != Fault::HOLD && f.k != Fault::LOST) {
          injected++;
          if (f.k == Fault::RESP) rr |= 2u << (2 * p);
          if (f.k == Fault::EARLY_LAST) last = true;
          if (f.k == Fault::NO_LAST) last = false;
          if (f.k == Fault::RID) rid |= 1u << p;
        }
        if (last) rl |= 1u << p;
      } else if (hit && f.k == Fault::STRAY && stray_now) { rvm |= 1u << p; injected++; }
    }
    t.m_arready = ar; t.m_rvalid = rvm; t.m_rlast = rl; t.m_rresp = rr; t.m_rid = rid; t.inj = inj;
    t.clk = 0; t.eval();
    // monitor + bookkeeping (values the clock edge will see)
    for (int p = 0; p < 4; p++) {
      u64 a = 0; int l = (t.m_arlen >> (8 * p)) & 255; bool v = (t.m_arvalid >> p) & 1;
      { int b = 40 * p, w = b / 32, s = b % 32; u64 x = (u64)t.m_araddr[w] | ((u64)(w + 1 < 5 ? t.m_araddr[w + 1] : 0) << 32); a = (x >> s) & 0xFFFFFFFFFFull; }
      if (pend[p]) check(v && a == pa[p] && l == pl[p], "port %d: AR changed or withdrawn before ARREADY", p);
      pend[p] = v && !((ar >> p) & 1); pa[p] = a; pl[p] = l;
      if (v && ((ar >> p) & 1)) {
        check(!(a & 15) && l < 16 && (a & 4095) + 16 * (l + 1) <= 4096, "port %d: illegal read %llx + %d beats", p, (unsigned long long)a, l + 1);
        if (a < base || a + 16 * (l + 1) > base + bytes) { out_of_image++; check(false, "port %d: read %llx outside the image reached the bus", p, (unsigned long long)a); }
        u64 tt = cyc + llat + tm.lmin + rnd() % (tm.lmax - tm.lmin + 1); if (!q[p].empty() && q[p].back().t > tt) tt = q[p].back().t;
        q[p].push_back({a, l + 1, 0, tt}); reads++;
        check(q[p].size() <= 16, "port %d: more than 16 reads outstanding", p); if ((int)q[p].size() > peak) peak = q[p].size();
      }
      if (((rvm >> p) & 1) && ((t.m_rready >> p) & 1) && rv[p]) {
        rv[p] = false; nb[p]++; beats++; Rd &r = q[p].front(); r.i++; if (r.i == r.n) q[p].pop_front();
      }
    }
    t.clk = 1; t.eval(); cyc++;
  }
  void reset() { t.rst_n = 0; t.awvalid = t.wvalid = t.arvalid = 0; t.bready = t.rready = 0; for (int p = 0; p < 4; p++) { q[p].clear(); rv[p] = pend[p] = false; } stray_now = false; for (int i = 0; i < 6; i++) tick(); t.rst_n = 1; for (int i = 0; i < 6; i++) tick(); }
  // AXI4-Lite master with random phase between AW and W and random back-pressure
  void wr(u32 off, u32 v, u32 strb = 15) {
    int da = rnd() % 3, dw = rnd() % 3, db = rnd() % 3; bool aw = false, w = false; int i = 0;
    while (!aw || !w) {
      t.awvalid = !aw && i >= da; t.awaddr = off; t.wvalid = !w && i >= dw; t.wdata = v; t.wstrb = strb; t.clk = 0; t.eval();
      bool ha = t.awvalid && t.awready, hw = t.wvalid && t.wready; tick(); aw |= ha; w |= hw; i++; if (i > 1000) { check(false, "AXI-Lite write hangs"); return; }
    }
    t.awvalid = t.wvalid = 0; i = 0;
    for (;;) { t.bready = i >= db; t.clk = 0; t.eval(); bool h = t.bvalid && t.bready; if (h) check(t.bresp == 0, "BRESP %d", t.bresp); tick(); if (h) break; if (++i > 1000) { check(false, "no write response"); break; } }
    t.bready = 0;
  }
  u32 rd(u32 off) {
    int i = 0, dr = rnd() % 3; u32 v = 0;
    for (;;) { t.arvalid = 1; t.araddr = off; t.clk = 0; t.eval(); bool h = t.arready; tick(); if (h) break; if (++i > 1000) { check(false, "AXI-Lite read hangs"); return 0; } }
    t.arvalid = 0; i = 0;
    for (;;) { t.rready = i >= dr; t.clk = 0; t.eval(); bool h = t.rvalid && t.rready; if (h) { v = t.rdata; check(t.rresp == 0, "RRESP on AXI-Lite"); } tick(); if (h) break; if (++i > 1000) { check(false, "no read data"); break; } }
    t.rready = 0; return v;
  }
};
static Sim *S;
static u32 io_rd(void *c, u32 o) { return ((Sim *)c)->rd(o); }
static void io_wr(void *c, u32 o, u32 v) { ((Sim *)c)->wr(o, v); }
static bs_dev D;
static void img_put(void *c, u64 off, const uint8_t b[16]) { Sim *s = (Sim *)c; memcpy(s->mem.at(s->base + off), b, 16); }
static bs_img IMG;
static u32 job = 0, xsrc = 0x3000, ydst = 0x40;
static const u32 POLLS = 40000000;

static int load(bs_case &c, const char *dir, u64 base, const char *ddr = nullptr) {
  S->base = base; int rc = bs_case_load(&c, dir, ddr, &IMG); if (rc) { printf("cannot load %s (%d)\n", dir, rc); exit(2); } return rc;
}
static void select_img(const bs_case &c, u64 base) { S->base = base; S->bytes = c.img_bytes; check(bs_set_image(&D, base, c.img_bytes) == BS_OK, "bs_set_image"); }
// Poll cheaply: run the clock until irq, then one status read (a register read per poll would dominate the simulation time)
static int run_job(const u32 w[8], bs_report *r, long limit = 60000000) {
  S->newjob(); int rc = bs_start(&D, w, ++job); if (rc) return rc;
  for (long i = 0; i < limit && !S->t.irq; i++) S->tick();
  return bs_wait(&D, job, 1, r);
}
static bool good_job(bs_case &c, u64 base, const char *what, bs_report *out = nullptr, int new_seed = 1) {
  bs_report r; select_img(c, base); bs_case_setup(&D, &c, xsrc, ydst, new_seed);
  int rc = run_job(c.desc, &r); int before = errors;
  check(rc == BS_OK, "%s: %s: rc %d, fault %u (%s), flags %x", what, c.name, rc, r.fault, bs_fault_name(r.fault), r.flags);
  if (rc == BS_OK) {
    int bad = bs_case_check(&D, &c, !quiet); check(bad == 0, "%s: %s: %d wrong result words", what, c.name, bad);
    check((long)r.c[BS_C_BEATS] == S->beats && (long)r.c[BS_C_TXN] == S->reads, "%s: counters %llu / %llu, bus saw %ld / %ld", what, (unsigned long long)r.c[BS_C_BEATS], (unsigned long long)r.c[BS_C_TXN], S->beats, S->reads);
    int pk = 0; for (int p = 0; p < 4; p++) pk = std::max<int>(pk, (r.peak >> (8 * p)) & 255); check(pk == S->peak, "peak %d, bus saw %d", pk, S->peak);
    bs_ack(&D, job);
  }
  if (out) *out = r;
  return errors == before;
}

static std::unordered_map<std::string, u32> cycref; static double cyctol = 1.03; static FILE *cycout = nullptr; static long budget_n = 0, budget_bad = 0;
static void do_cases(std::vector<const char *> dirs) {
  std::vector<bs_case> cs(dirs.size()); std::vector<u64> bs; u64 b = 0x840001000ull;            // high DDR, only 4 KB aligned
  for (size_t i = 0; i < dirs.size(); i++) { load(cs[i], dirs[i], b); bs.push_back(b); b += (cs[i].img_bytes + 0x3FFFFFull) & ~0xFFFFFull; }
  static const u32 xs[3] = {0x3000, 0x0, 0x3C00}, ys[3] = {0x40, 0x800, 0x0};
  int k = 0;
  for (const Timing &tm : {FAST, NOMINAL, HARSH}) for (size_t i = 0; i < cs.size(); i++) {
    S->tm = tm; xsrc = xs[k % 3]; ydst = ys[k % 3]; k++;
    { u32 ny = cs[i].head ? (cs[i].desc[0] >> 6 & 1 ? 2 * cs[i].k + 2 : cs[i].k) : cs[i].n_rows, nx = cs[i].d_in / 4;     // Run 43: legal placement
      if (ydst + ny > 8192 || xsrc + nx > 16384 || (xsrc < 2 * (ydst + ny) && 2 * ydst < xsrc + nx)) { xsrc = 16384 - nx; ydst = 0; } }
    std::string key = std::string(cs[i].name) + " " + tm.name;
    if (getenv("RESETJOB")) S->reset();                            // Run 44 diagnostic: hardware reset before every job
    if (!cycref.empty() || cycout) { u64 h = 1469598103934665603ull; for (char ch : key) h = (h ^ (uint8_t)ch) * 1099511628211ull;   // Run 43: draws
      while (S->cyc & 3) S->tick();                               // the memory model's port rotation starts at cyc & 3
      rs = (seed0 ^ h) | 1; }                                     // per job, so a slower earlier job does not shift a later one
    bs_report r; bool ok = good_job(cs[i], bs[i], tm.name, &r);
    if (cycout) fprintf(cycout, "%s %u\n", key.c_str(), r.cycles);
    if (!cycref.empty()) { auto it = cycref.find(key); budget_n++;
      bool in = it != cycref.end() && r.cycles <= cyctol * it->second; if (!in) budget_bad++;
      check(in, "%s: %u cycles, budget %.0f (%.2f x reference %u)", key.c_str(), r.cycles, it == cycref.end() ? 0.0 : cyctol * it->second, cyctol, it == cycref.end() ? 0u : it->second); }
    printf("%-16s %-8s %7u cycles  %6llu beats %5llu reads  %5.1f B/cycle  peak %d  %s\n", cs[i].name, tm.name, r.cycles, (unsigned long long)r.c[BS_C_BEATS],
           (unsigned long long)r.c[BS_C_TXN], 16.0 * r.c[BS_C_BEATS] / r.cycles, S->peak, ok ? "PASS" : "FAIL");
  }
  check(S->rd(BS_BADACC) == 0, "BADACC not 0 after clean jobs");
}
static void do_head(const char *dir, const char *ddr) {
  bs_case c; S->tm = NOMINAL; load(c, dir, 0x840000000ull, ddr); xsrc = 0x3000; ydst = 0; bs_report r; bool ok = good_job(c, S->base, "head", &r);
  u32 p2 = (u32)(bs_read_word(&D, ydst + 2 * c.k + 1) >> 32);
  printf("%s: %u cycles (%.3f ms at 250 MHz), %llu beats, %llu reads, pass 2 %u cycles, token row %u, %s\n", c.name, r.cycles, r.cycles / 250e3,
         (unsigned long long)r.c[BS_C_BEATS], (unsigned long long)r.c[BS_C_TXN], p2, c.tok[0], ok ? "PASS" : "FAIL");
}
// Run 38 placement study: one case per line, nominal DDR, host link from LINK_BPC / LINK_LAT; every job still checked bit-exact
static void do_place(std::vector<const char *> dirs) {
  u64 b = 0x840001000ull; S->tm = NOMINAL;
  for (const char *d : dirs) {
    bs_case c; load(c, d, b); bs_report r; bool ok = good_job(c, b, "place", &r);
    printf("PLACE %s d_in %u rows %u head %d k %u link_bpc %d link_lat %d cycles %u beats %llu reads %llu %s\n", c.name, c.d_in, c.n_rows, c.head, c.k,
           S->lbpc, S->llat, r.cycles, (unsigned long long)r.c[BS_C_BEATS], (unsigned long long)r.c[BS_C_TXN], ok ? "PASS" : "FAIL");
    b += (c.img_bytes + 0x3FFFFFull) & ~0xFFFFFull;
  }
}
static void do_probe() {
  u64 b = 0x7F0000000ull; S->base = b; S->bytes = 1 << 20; bs_set_image(&D, b, 1 << 20);
  for (const Timing &tm : {FAST, NOMINAL, HARSH}) for (u32 kb : {4u, 256u, 1024u}) {
    u32 w[8]; bs_report r; bs_desc_stream(w, (1024u - kb) * 1024u, kb * 1024u); S->tm = tm; int rc = run_job(w, &r); u64 x = 0, v;
    for (u32 i = 0; i < kb * 1024; i += 8) { memcpy(&v, S->mem.at(b + (1024 - kb) * 1024 + i), 8); x ^= v; }
    check(rc == BS_OK && bs_xsum(&D) == x, "STREAM %u KB %s: rc %d fault %u", kb, tm.name, rc, r.fault); bs_ack(&D, job);
    printf("probe %4u KB %-8s %6u cycles  %5.1f B/cycle\n", kb, tm.name, r.cycles, kb * 1024.0 / r.cycles);
  }
}
static void expect_fault(const u32 w[8], u32 code, const char *what, bool ran, long limit = 3000000) {
  injected = 0; bs_report r; int rc = run_job(w, &r, limit); bool q = code == 5 || code == 7;
  check(rc == (q ? BS_EQUAR : BS_EFAULT) && r.fault == code, "%s: rc %d fault %u (%s), expected %u", what, rc, r.fault, bs_fault_name(r.fault), code);
  check(S->f.k == Fault::NONE || injected > 0, "%s: the bench never put the fault on port %d", what, S->f.port);
  check(ran || S->reads == 0, "%s: %ld reads issued by a job that must not start", what, S->reads);
  if (!q) { check((r.status & BS_ST_PORTS_IDLE) != 0, "%s: held while a port is busy", what); bs_ack(&D, job); }
}
static void do_faults(const char *nd, const char *gd) {
  bs_case n, g; u64 bn = 0x850000000ull, bg = 0x852000000ull; load(n, nd, bn); load(g, gd, bg); S->tm = NOMINAL;
  good_job(g, bg, "first"); good_job(n, bn, "first");
  // recoverable bus errors: right code, then a good job (and a Gumbel head without a new seed) with no reset
  for (int port = 0; port < 4; port++) {
    select_img(n, bn); bs_case_setup(&D, &n, xsrc, ydst, 0);
    S->f = {Fault::RESP, port, 5 + 40 * port}; expect_fault(n.desc, 4, "RRESP error", true); S->f = {}; good_job(n, bn, "after RRESP");
    S->f = {Fault::HOLD, port, 9, (long)S->cyc + 8500}; bs_wr(&D, BS_WDOG, 6000); expect_fault(n.desc, 6, "watchdog, data 2 000 cycles late", true); S->f = {};
    bs_wr(&D, BS_WDOG, 100000000); good_job(g, bg, "Gumbel head after a watchdog, seed not written again", nullptr, 0);
  }
  { select_img(n, bn); bs_report r; bs_case_setup(&D, &n, xsrc, ydst, 0); S->newjob(); bs_start(&D, n.desc, ++job); for (int i = 0; i < 700; i++) S->tick();
    bs_abort(&D); for (int i = 0; i < 5000 && !S->t.irq; i++) S->tick();
    int rc = bs_wait(&D, job, 1, &r); check(rc == BS_EFAULT && r.fault == 10, "abort: rc %d fault %u", rc, r.fault); bs_ack(&D, job); good_job(n, bn, "after abort"); }
  // quarantine: protocol violations and data that never comes; START refused until a reset
  struct { Fault::K k; const char *s; u32 code; } qs[] = {{Fault::EARLY_LAST, "RLAST early", 5}, {Fault::NO_LAST, "RLAST missing", 5}, {Fault::RID, "wrong RID", 5}, {Fault::LOST, "data lost", 7}};
  for (auto &q : qs) for (int port : {0, 3}) {
    select_img(n, bn); bs_case_setup(&D, &n, xsrc, ydst, 0); S->f = {q.k, port, q.k == Fault::NO_LAST ? 15 : 20 + port};
    if (q.k == Fault::NO_LAST) S->f.beat = 63;                                            // the scale burst: last beat of the 4th read
    if (q.k == Fault::LOST) bs_wr(&D, BS_WDOG, 6000);
    expect_fault(n.desc, q.code, q.s, true); S->f = {};
    u32 w[8]; memcpy(w, n.desc, sizeof w); check(bs_start(&D, w, job + 1) == BS_EQUAR, "%s: the driver must see the quarantine", q.s);
    bs_wr(&D, BS_START, job + 1); for (int i = 0; i < 50; i++) S->tick(); check((bs_rd(&D, BS_STATUS) & 0xFF) == 0xAC, "%s: START accepted in quarantine", q.s);
    S->reset(); good_job(n, bn, "after quarantine + reset");
  }
  { S->f = {Fault::STRAY, 2, 0}; S->stray_now = true; S->tick(); S->tick(); S->stray_now = false; S->f = {}; S->tick(); S->tick();
    check((bs_rd(&D, BS_STATUS) & BS_ST_QUAR) != 0, "stray beat between jobs not noticed"); S->reset(); good_job(g, bg, "after stray beat"); }
  // descriptors and ranges that must not start
  select_img(n, bn); bs_case_setup(&D, &n, xsrc, ydst, 0);
  auto bad = [&](int w, u32 v, u32 code, const char *s) { u32 d[8]; memcpy(d, n.desc, sizeof d); d[w] = v; expect_fault(d, code, s, false); };
  bad(1, n.desc[1] & 0xFFFF, 1, "n_tiles = 0"); bad(1, (n.desc[1] & 0xFFFF0000u) | 100, 1, "d_in = 100"); bad(0, n.desc[0] | 1u << 31, 1, "block refine");
  bad(6, 0x20, 1, "chained descriptor"); bad(6, 1u << 16, 1, "n_pad in a normal descriptor"); bad(6, 1u << 28, 1, "w6[28] set (Run 43)"); bad(5, xsrc | 0x41u << 16, 1, "y_dst not 64-word aligned"); bad(5, xsrc | 0x1C40u << 16, 1, "y past the scratchpad"); bad(5, 0x00C0u | 0x40u << 16, 1, "x inside y");
  bad(2, n.img_bytes - 4096, 2, "N0 past the image"); bad(4, n.desc[2] + 16, 2, "scales inside N0"); bad(2, n.desc[2] + 8, 2, "N0 not 16-B aligned"); bad(7, n.desc[7] | 0x1FFFu, 8, "N_hi > N_any (engine check)");
  S->bytes = n.img_bytes / 2; bs_set_image(&D, bn, n.img_bytes / 2); expect_fault(n.desc, 2, "image half as big", false);
  // second barrier: with the descriptor check disabled the bus guard must stop the read and the shell must recover
  S->inj = 2; expect_fault(n.desc, 3, "image half as big, descriptor check disabled", true); check(S->out_of_image == 0, "an illegal read reached the bus"); S->inj = 0;
  good_job(n, bn, "after an illegal engine read");
  bs_wr(&D, BS_WDOG, 0); select_img(n, bn); expect_fault(n.desc, 1, "watchdog 0", false); bs_wr(&D, BS_WDOG, 100000000);
  good_job(n, bn, "after rejected descriptors");
  // host mistakes: ignored, counted, and the job result is still right
  { u32 b0 = bs_rd(&D, BS_BADACC), exp = 0; select_img(n, bn); bs_case_setup(&D, &n, xsrc, ydst, 0);
    bs_wr(&D, BS_START, 0); exp++; S->wr(BS_WDOG, 1, 7); exp++; bs_wr(&D, 0xFFC, 1); exp++; bs_wr(&D, 0x5000, 1); exp++; bs_rd(&D, 0x5000); exp++; bs_wr(&D, BS_ACK, job); exp++;
    S->newjob(); bs_start(&D, n.desc, ++job);
    for (u32 i = 0; i < n.d_in / 4; i += 7) { bs_wr(&D, BS_SPAD + 4 * (xsrc + i), 0x7F7F7F7F); exp++; }
    bs_wr(&D, BS_BASE_LO, 0); bs_wr(&D, BS_DESC, 0); bs_wr(&D, BS_START, job + 1); exp += 3; check(bs_rd(&D, BS_SPAD) == 0, "scratchpad read while busy"); exp++;
    bs_wr(&D, BS_ACK, job); exp++; check((bs_rd(&D, BS_STATUS) & BS_ST_BUSY) != 0, "the job must still run here");
    while (!S->t.irq) S->tick();
    bs_wr(&D, BS_ACK, job + 1); exp++; bs_wr(&D, BS_START, job + 1); exp++;
    bs_report r; int rc = bs_wait(&D, job, 1, &r); check(rc == BS_OK && bs_case_check(&D, &n, 1) == 0, "job disturbed by host mistakes: rc %d fault %u", rc, r.fault);
    bs_ack(&D, job); check(bs_rd(&D, BS_BADACC) - b0 == exp, "BADACC %u, expected %u", bs_rd(&D, BS_BADACC) - b0, exp); }
  { S->wr(BS_SPAD + 0x100, 0x11223344); S->wr(BS_SPAD + 0x100, 0xAABBCCDD, 5); check(bs_rd(&D, BS_SPAD + 0x100) == 0x11BB33DD, "scratchpad byte strobes"); }
  good_job(g, bg, "last"); good_job(n, bn, "last");
}
// Planted RTL faults (input inj): each scenario must make at least one check fail
static void do_inj(int k, const char *nd, const char *gd) {
  bs_case n, g; u64 bn = 0x850000000ull, bg = 0x852000000ull; load(n, nd, bn); load(g, gd, bg); S->tm = NOMINAL; quiet = true; S->inj = k;
  select_img(n, bn); bs_case_setup(&D, &n, xsrc, ydst, 0); u32 d[8]; memcpy(d, n.desc, sizeof d);
  switch (k) {
    case 1: case 2: S->bytes = n.img_bytes / 2; bs_set_image(&D, bn, n.img_bytes / 2); expect_fault(d, 2, "range checks off", false); check(S->out_of_image == 0, "read outside the image"); break;
    case 3: S->f = {Fault::NO_LAST, 0, 63}; expect_fault(d, 5, "RLAST check off", true, 60000); break;
    case 4: S->f = {Fault::LOST, 0, 30}; bs_wr(&D, BS_WDOG, 6000); expect_fault(d, 7, "watchdog off", true, 60000); break;
    case 5: good_job(n, bn, "beat counter drops a beat"); break;
    case 6: S->f = {Fault::STRAY, 2, 0}; S->stray_now = true; S->tick(); S->tick(); S->stray_now = false; S->tick(); check((bs_rd(&D, BS_STATUS) & BS_ST_QUAR) != 0, "stray"); break;
    case 7: S->f = {Fault::RESP, 0, 5}; expect_fault(d, 4, "RRESP", true); S->f = {}; { bs_report r; bs_case_setup(&D, &n, xsrc, ydst, 0); int rc = run_job(d, &r, 200000); check(rc == BS_OK && bs_case_check(&D, &n, 0) == 0, "engine not reset after a fault"); } break;
    case 8: good_job(g, bg, "seed"); select_img(n, bn); bs_case_setup(&D, &n, xsrc, ydst, 0); S->f = {Fault::RESP, 0, 5}; expect_fault(n.desc, 4, "RRESP", true); S->f = {}; good_job(g, bg, "Gumbel keys not reloaded", nullptr, 0); break;
    case 9: S->newjob(); bs_start(&D, d, ++job); for (u32 i = 0; i < n.d_in / 4; i++) bs_wr(&D, BS_SPAD + 4 * (xsrc + n.d_in / 4 - 1 - i), 0x7F7F7F7F); while (!S->t.irq) S->tick();
      { bs_report r; int rc = bs_wait(&D, job, 1, &r); check(rc == BS_OK && bs_case_check(&D, &n, 0) == 0 && bs_rd(&D, BS_BADACC) != 0, "write while busy"); } break;
    case 10: good_job(n, bn, "descriptor check ignores hs (Run 43)"); break;          // needs a case with h < 1 024 as <normal>
    default: break;
  }
}
int main(int argc, char **argv) {
  std::unique_ptr<Sim> s(new Sim); S = s.get(); D = {S, io_rd, io_wr}; IMG = {S, img_put}; std::string m = argc > 1 ? argv[1] : "";
  if (const char *e = getenv("SEED")) rs = strtoull(e, 0, 0) * 0x9E3779B97F4A7C15ull | 1;
  seed0 = rs;
  if (const char *e = getenv("LINK_BPC")) S->lbpc = atoi(e);
  if (const char *e = getenv("LINK_LAT")) S->llat = atoi(e);
  S->reset(); check(bs_probe(&D) == BS_OK, "ID register"); check(bs_rd(&D, BS_BUILD) == (0x31004u | BS_BUILD_HS), "BUILD %x", bs_rd(&D, BS_BUILD));
  if (const char *e = getenv("CYCTOL")) cyctol = atof(e);
  if (const char *e = getenv("CYCREF")) { FILE *f = fopen(e, "r"); char a[128], b[32]; unsigned c;
    if (!f) { fprintf(stderr, "no %s\n", e); return 2; } while (fscanf(f, "%127s %31s %u", a, b, &c) == 3) cycref[std::string(a) + " " + b] = c; fclose(f); }
  if (const char *e = getenv("CYCOUT")) cycout = fopen(e, "w");
  int planted = 0;
  if (m == "cases") do_cases(std::vector<const char *>(argv + 2, argv + argc));
  else if (m == "head") do_head(argv[2], argv[3]);
  else if (m == "probe") do_probe();
  else if (m == "place") do_place(std::vector<const char *>(argv + 2, argv + argc));
  else if (m == "faults") do_faults(argv[2], argv[3]);
  else if (m == "inj") { planted = atoi(argv[2]); do_inj(planted, argv[3], argv[4]); }
  else { fprintf(stderr, "usage: see the header of bench.cpp\n"); return 2; }
  if (planted) { printf("bench inj %d: %s\n", planted, errors ? "CAUGHT" : "MISSED"); return errors ? 0 : 1; }
  if (!cycref.empty()) printf("cycle budget: %ld jobs, %ld over %.2f x reference\n", budget_n, budget_bad, cyctol);
  if (cycout) fclose(cycout);
  printf("bench %s: %d checks, %d failed, %llu cycles -> %s\n", m.c_str(), checks, errors, (unsigned long long)S->cyc, errors ? "FAIL" : "PASS");
  return errors ? 1 : 0;
}
