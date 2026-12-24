/* bs_board.c -- run golden-vector cases on the KV260 (Linux, root). Same driver and case loader as the Verilator bench.
 *
 *   gcc -O2 -std=gnu99 -Wall -o bs_board bs_board.c
 *   sudo ./bs_board [-m MHz] [-n repeats] <case dir>...
 *
 * Needs: the bitstream with bs_kv260 loaded (registers at 0xA000_0000) and a physically contiguous buffer from the
 * u-dma-buf driver (https://github.com/ikwzm/udmabuf), e.g.  insmod u-dma-buf.ko udmabuf0=0x1000000   (16 MB)
 * The buffer is opened with O_SYNC, so it is not cached: the HP ports do not see the CPU caches.
 * First it reads the DDR alone (STREAM probe), then each case is compared word by word with its golden results.
 * Status 24 Dec 2026: this program is only compiled. The driver and the case loader under it are tested in simulation
 * (sim/2026-12-24_board_shell). Nothing has run on a board yet. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/mman.h>
#include "bs_case.h"
#define REG_PHYS 0xA0000000ul
#define REG_SIZE 0x20000ul

static uint32_t mm_rd(void *c, uint32_t o) { return *(volatile uint32_t *)((char *)c + o); }
static void mm_wr(void *c, uint32_t o, uint32_t v) { *(volatile uint32_t *)((char *)c + o) = v; }
typedef struct { volatile uint64_t *p; size_t size; } buf_t;
static void buf_put(void *c, uint64_t off, const uint8_t b[16]) {
  buf_t *u = (buf_t *)c; uint64_t w[2];
  if (off + 16 > u->size) { fprintf(stderr, "image does not fit into the buffer (%zu bytes)\n", u->size); exit(1); }
  memcpy(w, b, 16); u->p[off / 8] = w[0]; u->p[off / 8 + 1] = w[1];
}
static uint64_t sysfs(const char *f) {
  char p[128], l[64] = ""; snprintf(p, sizeof p, "/sys/class/u-dma-buf/udmabuf0/%s", f); FILE *h = fopen(p, "r");
  if (!h || !fgets(l, sizeof l, h)) { fprintf(stderr, "cannot read %s: is u-dma-buf loaded?\n", p); exit(1); }
  fclose(h); return strtoull(l, 0, 0);
}
static void barrier(void) { __sync_synchronize(); }

int main(int argc, char **argv) {
  double mhz = 250; int rep = 10, a = 1, bad_total = 0; uint32_t job = 0;
  for (; a + 1 < argc && argv[a][0] == '-'; a += 2) { if (argv[a][1] == 'm') mhz = atof(argv[a + 1]); else if (argv[a][1] == 'n') rep = atoi(argv[a + 1]); }
  if (a >= argc || mhz <= 0 || rep < 1) { fprintf(stderr, "usage: bs_board [-m MHz] [-n repeats] <case dir>...\n"); return 2; }
  int fm = open("/dev/mem", O_RDWR | O_SYNC), fb = open("/dev/udmabuf0", O_RDWR | O_SYNC);
  if (fm < 0 || fb < 0) { perror(fm < 0 ? "/dev/mem" : "/dev/udmabuf0"); return 1; }
  buf_t buf; uint64_t phys = sysfs("phys_addr"); buf.size = (size_t)sysfs("size");
  void *reg = mmap(0, REG_SIZE, PROT_READ | PROT_WRITE, MAP_SHARED, fm, REG_PHYS);
  void *mem = mmap(0, buf.size, PROT_READ | PROT_WRITE, MAP_SHARED, fb, 0);
  if (reg == MAP_FAILED || mem == MAP_FAILED) { perror("mmap"); return 1; }
  buf.p = (volatile uint64_t *)mem; bs_dev d = { reg, mm_rd, mm_wr }; bs_img img = { &buf, buf_put };
  if (bs_probe(&d)) { fprintf(stderr, "no BitSieve at 0x%lx (ID %08x)\n", REG_PHYS, bs_rd(&d, BS_ID)); return 1; }
  uint32_t st = bs_rd(&d, BS_STATUS);
  if (st & BS_ST_QUAR) { fprintf(stderr, "in quarantine (fault %u: %s): reload the bitstream\n", BS_ST_FAULT(st), bs_fault_name(BS_ST_FAULT(st))); return 1; }
  if (st & BS_ST_HELD) bs_ack(&d, bs_rd(&d, BS_SEQ));                    /* left over from an earlier run */
  printf("BitSieve build %05x, image buffer %zu KB at 0x%llx\n", bs_rd(&d, BS_BUILD), buf.size / 1024, (unsigned long long)phys);
  bs_report r; uint32_t w[8];

  uint32_t n = buf.size > 8u << 20 ? 8u << 20 : (uint32_t)buf.size & ~255u; uint64_t x = 0;
  for (uint32_t i = 0; i < n / 8; i++) { buf.p[i] = (i * 0x9E3779B97F4A7C15ull) ^ i; x ^= (i * 0x9E3779B97F4A7C15ull) ^ i; }
  barrier(); bs_set_image(&d, phys, n); bs_desc_stream(w, 0, n);
  for (int i = 0; i < 3; i++) {
    int rc = bs_run(&d, w, ++job, 100000000u, &r); int ok = rc == BS_OK && bs_xsum(&d) == x;
    printf("DDR probe: %u KB in %u cycles = %.2f GB/s at %.0f MHz, checksum %s\n", n / 1024, r.cycles, n * mhz / 1000.0 / r.cycles, mhz, ok ? "ok" : "WRONG");
    if (rc) { printf("  fault %u (%s), flags %08x\n", r.fault, bs_fault_name(r.fault), r.flags); if (rc == BS_EQUAR) return 1; }
    bad_total += !ok; bs_ack(&d, job);
  }
  for (; a < argc; a++) {
    static bs_case c; int rc = bs_case_load(&c, argv[a], NULL, &img), bad = 0; uint32_t cmin = ~0u, cmax = 0;
    if (rc) { fprintf(stderr, "cannot load %s (%d)\n", argv[a], rc); bad_total++; continue; }
    if (c.img_bytes > buf.size) { fprintf(stderr, "%s needs %u bytes, the buffer has %zu\n", c.name, c.img_bytes, buf.size); bad_total++; continue; }
    barrier(); bs_set_image(&d, phys, c.img_bytes);
    for (int i = 0; i < rep; i++) {
      bs_case_setup(&d, &c, 0x3000, 0x40, i == 0); barrier(); rc = bs_run(&d, c.desc, ++job, 100000000u, &r);
      if (rc) { printf("%s: rc %d, fault %u (%s), flags %08x\n", c.name, rc, r.fault, bs_fault_name(r.fault), r.flags); bad++; if (rc == BS_EQUAR) return 1; }
      else bad += bs_case_check(&d, &c, 1) != 0;
      if (r.cycles < cmin) cmin = r.cycles;
      if (r.cycles > cmax) cmax = r.cycles;
      bs_ack(&d, job);
    }
    printf("%-20s %d runs, %d wrong, %u-%u cycles, %.2f GB/s, peak reads %08x -> %s\n", c.name, rep, bad, cmin, cmax,
           16.0 * r.c[BS_C_BEATS] * mhz / 1000.0 / r.cycles, r.peak, bad ? "FAIL" : "PASS");
    bad_total += bad; free(c.ref);
  }
  printf("bs_board: %s\n", bad_total ? "FAIL" : "PASS"); return bad_total != 0;
}
