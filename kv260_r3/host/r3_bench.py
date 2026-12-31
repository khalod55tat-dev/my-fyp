#!/usr/bin/env python3
"""Board timing for the R2 and R3 bitstreams with four host paths. Run it from the BS37_K1_183348 folder.

  python3 r3_bench.py --selftest                          no hardware: checks this script and the C path on a fake engine
  sudo -E python3 r3_bench.py --bit BS37_100/bs37_k1_100.bit            today's bitstream, new host paths
  sudo -E python3 r3_bench.py --bit bs37_r3_k1_100.bit --r3 [--dyn 1]   R3 bitstream

Host paths (all on resident weights, 9 board cases, every answer compared bit for bit):
  old     bs37_fast.py's fast_spin: flush + invalidate of the whole 4 MiB, Python registers, y read uncached
  nosync  the same without flush / invalidate (the buffer is write-combined, so there is nothing to flush)
  c_wc    C path, y read from the write-combined buffer
  c       C path, y in a small cacheable buffer
old and nosync take packed x bytes and return packed y bytes. c_wc and c take int16 x and return int64 y, as the ARM kernel does.
"""
import argparse, csv, ctypes as ct, json, os, random, struct, subprocess, sys, threading, time
from pathlib import Path
from statistics import median, geometric_mean as gm
import numpy as np

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--bit", type=Path); ap.add_argument("--r3", action="store_true", help="the bitstream is R3 (has registers 0x74 to 0x90)")
ap.add_argument("--dyn", type=int, default=1, help="R3 only: 1 = groups go to the first free port, 0 = R2's fixed map")
ap.add_argument("--reps", type=int, default=20); ap.add_argument("--selftest", action="store_true")
A = ap.parse_args()
sys.path.insert(0, os.getcwd())
import bs37_balance as bal                                  # noqa: E402  (checks the kit's hashes, adds host/ to the path)
from smoke import CSR, SIZE, X, Y, descriptor               # noqa: E402
CASES = [f"{c}_x{i}_{l}" for c, l in (("plainD4", "base"), ("plain27", "map"), ("plain33", "map")) for i in (1, 2, 3)]
MODES = ("old", "nosync", "c_wc", "c")
# medians of bs37_matched_20261231_114325.zip, us: 1 and 4 ARM threads on the same nine jobs
CPU = json.loads((HERE / "cpu_us.json").read_text())


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def build():
    so = Path("/tmp") / f"libbs_r3_{os.getpid()}.so"
    cpu = ["-mcpu=native"] if os.uname().machine == "aarch64" else []
    subprocess.run(["gcc", "-O3", *cpu, "-shared", "-fPIC", "-o", str(so), str(HERE / "bs_r3.c")], check=True)
    lib = ct.CDLL(str(so)); so.unlink()
    lib.bs_run.restype = ct.c_int64
    lib.bs_run.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_uint32, ct.c_void_p, ct.c_int] + [ct.c_void_p] * 5 + [ct.c_int] * 3 + [ct.c_void_p]
    return lib


def field(raw, w):
    bits = np.unpackbits(np.frombuffer(raw, np.uint8), bitorder="little").reshape(-1, w).astype(np.int64)
    v = (bits << np.arange(w)).sum(1)
    return np.where(v >> (w - 1), v - (1 << w), v)


def rows_of(y37):                                            # packed bytes -> int64 rows in natural order
    return field(y37, 37).reshape(16, 16, 4).transpose(0, 2, 1).reshape(-1)


def drive(mm, regs, buf, ybuf, mhz, jobs, reps, r3, dyn):
    lib = build(); base = int(buf.device_address); yb = int(ybuf.device_address)
    need(base % 4096 == 0 and yb % 128 == 0 and max(base + SIZE, yb + ybuf.nbytes) <= 0x80000000, "buffers must lie in the low 2 GiB")
    need(mm.read(0) == 0x37335342 and mm.read(16) == 1 and not mm.read(8) & 7, "expected an idle K1 engine")
    lo, hi = min(base, yb), max(base + SIZE, yb + ybuf.nbytes)
    for a, v in ((64, base + X), (68, base + Y), (72, lo), (76, hi), (80, 100000000)) + (((144, dyn),) if r3 else ()):
        mm.write(a, v); need(mm.read(a) == v, "register readback")
    ybuf[:] = 0; ybuf.flush(); buf.flush()                   # once: nothing dirty is left behind the engine's back
    job, epoch = mm.read(20), mm.read(24); out = []; rng = random.Random(7); clock = time.perf_counter_ns
    x_wc = memoryview(buf[X:X + 3456]).cast("B"); y_wc = memoryview(buf[Y:Y + 4736]).cast("B")
    xt = np.zeros(512, np.uint64); yt = np.zeros(600, np.uint64); y64 = np.zeros(1024, np.int64); t5 = np.zeros(5, np.uint64)
    at = lambda b, off=0: b.__array_interface__["data"][0] + off
    regp = regs.__array_interface__["data"][0]

    def wait():
        end = time.monotonic() + 10
        while True:
            s = mm.read(8)
            if s & 15 == 10: return
            need(not s & 4, "engine error %x" % mm.read(12)); need(time.monotonic() < end, "timeout: reset the board")

    for case in ("plainD4", "plain27", "plain33"):
        names = [n for n in CASES if n.startswith(case)]; _, _, _, q, fmt, image, *_ = jobs[names[0]]
        buf[:len(image)] = np.frombuffer(image, np.uint8); lib.bs_barrier()
        epoch += 1; job += 1; cmd = np.frombuffer(descriptor(job, epoch, base, len(image), 3072, 1024, fmt, 1, q), np.uint32).copy()
        x_wc[:] = jobs[names[0]][6]; lib.bs_barrier()
        for i, v in enumerate(cmd): mm.write(32 + 4 * i, int(v))
        mm.write(4, 1); wait(); need(bytes(y_wc) == jobs[names[0]][7], "first job wrong"); mm.write(4, 4)
        x16 = {n: field(jobs[n][6], 9).astype(np.int16) for n in names}; want = {n: rows_of(jobs[n][7]) for n in names}
        for rep in range(reps + 1):
            for mode in rng.sample(MODES, len(MODES)):
                mm.write(68, (yb if mode == "c" else base + Y))
                for n in names:
                    x, y = jobs[n][6], jobs[n][7]; job += 1
                    if mode in ("old", "nosync"):
                        a = clock(); x_wc[:] = x
                        if mode == "old": buf.flush()
                        else: lib.bs_barrier()
                        w = struct.unpack("<8I", descriptor(job, epoch, base, len(image), 3072, 1024, fmt, 1, q))
                        regs[9] = w[1]; regs[15] = w[7]
                        b = clock(); mm.write(4, 2); wait(); c = clock()
                        if mode == "old": buf.invalidate()
                        got = y_wc.tobytes(); d = clock(); ok = got == y
                        parts = [(b - a) / 1e3, 0.0, (c - b) / 1e3, (d - c) / 1e3, (d - a) / 1e3]
                    else:
                        y64[:] = -1
                        r = lib.bs_run(regp, at(cmd), job, at(x16[n]), 3072, at(buf, X), at(xt), at(ybuf) if mode == "c" else at(buf, Y),
                                       at(yt), at(y64), 1, 1, int(mode == "c"), at(t5))
                        need(r == 0, f"engine error {r:#x}: reset the board"); ok = np.array_equal(y64, want[n]); parts = [float(v) / 1e3 for v in t5]
                    need(ok, f"wrong answer {n} {mode}")
                    cyc = mm.read(28); extra = [mm.read(o) for o in range(120, 144, 4)] if r3 else []
                    mm.write(4, 4)
                    if rep: out.append(dict(case=n, mode=mode, rep=rep, cycles=cyc, core_us=cyc / mhz, prepare_us=parts[0], launch_us=parts[1],
                                            wait_us=parts[2], fetch_us=parts[3], host_us=parts[4],
                                            **{k: v for k, v in zip(("t_cut", "t_first", "t_drain", "n_wait", "n_push", "n_quiet"), extra)}))
        print(case, "all answers exact", flush=True)
    x_wc.release(); y_wc.release()
    return out


def report(rows, mhz):
    med = lambda n, m, k: median(r[k] for r in rows if r["case"] == n and r["mode"] == m)
    g = lambda m, k: gm(max(med(n, m, k), 1e-3) for n in CASES)
    print(f"\nGeometric means of the nine per-case medians, us, PL at {mhz:.1f} MHz")
    print("path      core   prepare  launch    wait   fetch    host   vs 1 ARM   vs 4 ARM")
    for m in MODES:
        c = [g(m, k) for k in ("core_us", "prepare_us", "launch_us", "wait_us", "fetch_us", "host_us")]
        print(f"{m:7}" + "".join(f"{v:8.1f}" for v in c) + "".join(f"{gm(CPU[t][n] / med(n, m, 'host_us') for n in CASES):10.2f}x" for t in ("1", "4")))
    print("Above 1.00x the FPGA is faster, host overhead included.")


class Fake(np.ndarray):
    def flush(self): pass
    def invalidate(self): pass


def selftest(jobs):
    """A thread plays the engine: it reads the descriptor and x, and writes the stored answer."""
    raw = [np.zeros(SIZE + 4096, np.uint8), np.zeros(12288, np.uint8), np.zeros(1024, np.uint32)]
    off = [-(r.ctypes.data) % 4096 for r in raw]
    buf = raw[0][off[0]:off[0] + SIZE].view(Fake); ybuf = raw[1][off[1]:off[1] + 8192].view(Fake); regs = raw[2]
    buf.device_address, ybuf.device_address = 0x10000000, 0x20000000
    regs[0], regs[4] = 0x37335342, 1; stop = []
    by = {jobs[n][6]: jobs[n][7] for n in CASES}

    def engine():
        while not stop:
            if regs[1] in (1, 2):
                regs[1] = 0; w = [int(v) for v in regs[8:16]]; raw_ = struct.pack("<8I", *w)
                import zlib
                assert zlib.crc32(raw_[:28]) == w[7] and w[1] > int(regs[5]), "bad descriptor"
                regs[5], regs[6] = w[1], w[2]; y = np.frombuffer(by[bytes(buf[X:X + 3456])], np.uint8); ya = int(regs[17])
                if ya >= 0x20000000: ybuf[ya - 0x20000000:ya - 0x20000000 + 4736] = y
                else: buf[ya - 0x10000000:ya - 0x10000000 + 4736] = y
                regs[7] = 4000; regs[2] = 10
            elif regs[1] == 4: regs[1] = 0; regs[2] = 8
            else: time.sleep(0)

    class MM:
        def read(self, a): return int(regs[a >> 2])
        def write(self, a, v):
            regs[a >> 2] = v
            if a == 4 and v == 4:
                while regs[1] == 4: time.sleep(0)
            if a == 4 and v != 4: regs[2] = 1
    # the C path writes the launch register itself, so clear 'held' before every launch
    t = threading.Thread(target=engine, daemon=True); t.start()
    rows = drive(MM(), regs, buf, ybuf, 100.0, jobs, 2, True, 1); stop.append(1)
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()): report(rows, 100.0)      # the times mean nothing here
    print("SELFTEST PASS", len(rows), "jobs (fake engine, no times)")


def main():
    plans, _ = bal.prepare(); jobs = {j[0]: j for p in plans for j in p}
    if A.selftest or not A.bit:
        return selftest(jobs)
    need(os.uname().machine == "aarch64", "needs the KV260 with the PYNQ environment")
    from pynq import Overlay, MMIO, allocate
    from pynq.ps import Clocks
    bit = A.bit.resolve(); need(bit.is_file() and bit.with_suffix(".hwh").is_file(), "need .bit and .hwh side by side")
    ol = Overlay(str(bit), download=False)
    need(any(int(v.get("phys_addr", -1)) == CSR for v in ol.ip_dict.values()), "engine not at 0xA0000000 in the .hwh")
    ol.download(); mhz = float(Clocks.fclk0_mhz); mm = MMIO(CSR, 4096); print("PL clock", mhz, "MHz")
    if A.r3: need(mm.read(116) >> 16 == 0x5233, "this is not an R3 bitstream")
    with allocate(shape=(SIZE,), dtype=np.uint8) as buf, allocate(shape=(8192,), dtype=np.uint8, cacheable=1) as ybuf:
        rows = drive(mm, mm.array, buf, ybuf, mhz, jobs, A.reps, A.r3, A.dyn)
    name = time.strftime(f"r3_bench_{'r3' if A.r3 else 'r2'}_{mhz:.0f}MHz_%Y%m%d_%H%M%S.csv")
    with open(name, "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    report(rows, mhz); print("saved", name)


if __name__ == "__main__":
    main()
