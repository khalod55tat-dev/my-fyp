#!/usr/bin/env python3
"""Steering test for the R4M bitstream (R4C plus read controls). Run it from the folder that holds bs37_balance.py, like r3_bench.py.

  python3 r4_bench.py --selftest --shapes sources                            no hardware: a fake engine, checks this script and the C path
  sudo -E python3 r4_bench.py --bit r4m_150.bit --r4 --shapes sources        R4M: host paths, then three ways of reading, next to the ARM kernel

Three ways of reading, same bitstream, same clock, same answer (register 0x90 bits 4:3):
  steered     only the chosen planes (mode 7, as in R4C)
  used cols   every plane of each column that is used: what steering saves for A5
  everything  every plane of every column: for the D4 cases this is a dense packed-INT4 read
--shapes DIR holds qkv.npz and o.npz (BitSieve_R3P/tests/sources); in these matrices the 2.7 / 3.3 bit budget really binds.
The core clock is the PL0 register times the MMCM ratio in the .hwh. Every answer and every byte count is checked.
"""
import argparse, csv, ctypes as ct, json, os, random, struct, subprocess, sys, threading, time
from pathlib import Path
from xml.etree import ElementTree as ET
from statistics import median, geometric_mean as gm
import numpy as np

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--bit", type=Path); ap.add_argument("--r4", dest="r3", action="store_true", help="the bitstream is R4M (ID 0x5234, revision 2)")
ap.add_argument("--dyn", type=int, default=7, choices=range(8), help="register 0x90 bits 2:0: 1 dynamic map, 2 scale reuse, 4 heavy groups first")
ap.add_argument("--shapes", type=Path); ap.add_argument("--reps", type=int, default=20); ap.add_argument("--selftest", action="store_true")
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


def ratio(hwh):
    """MMCM ratio between PL0 and the core clock, from the hardware handoff (1.0 without a clocking wizard)"""
    for m in ET.parse(hwh).iter("MODULE"):
        if m.get("INSTANCE") == "clk150":
            c = {p.get("NAME"): p.get("VALUE") for p in m.iter("PARAMETER")}
            return float(c["MMCM_CLKFBOUT_MULT_F"]) / float(c["MMCM_DIVCLK_DIVIDE"]) / float(c["MMCM_CLKOUT0_DIVIDE_F"])
    return 1.0


def arm_lib():
    so = Path("/tmp") / f"libbs_arm_{os.getpid()}.so"; cpu = ["-mcpu=native"] if os.uname().machine == "aarch64" else []
    subprocess.run(["gcc", "-O3", *cpu, "-fopenmp", "-shared", "-fPIC", "-o", str(so), str(HERE / "bs_arm.c")], check=True)
    lib = ct.CDLL(str(so)); so.unlink(); lib.bs_arm.restype = ct.c_uint64
    lib.bs_arm.argtypes = [ct.c_void_p] * 3 + [ct.c_int] * 4 + [ct.c_void_p] * 2; return lib


def shape_cases(folder):
    from images import image, oracle, pack, result
    out = []
    for mat in ("qkv", "o"):
        z = np.load(folder / f"{mat}.npz"); x, mem = z["x"].astype("i8"), z["mem"]; d = len(x); r = 2097152 // d
        pt = ((mem[:d * r].reshape(2, -1, d, 2, 256, 1) >> np.arange(0, 8, 2)) & 3).reshape(2, -1, d, 2, 1024)
        hi, lo = (4 * pt[:, :, :, 0] + pt[:, :, :, 1]).transpose(0, 1, 3, 2).reshape(2, r, d)
        m = np.where(hi & 8, -(hi & 7), hi).astype(int); u = (128 + m * 16 + ((lo ^ 8) - 8)).astype("u1")
        sc = mem[d * r:].reshape(-1, d // 128, 1024).transpose(0, 2, 1).reshape(r, -1)
        for q in (4, 27, 33):
            w = m if q == 4 else u; dep, y = oracle(w, sc, x[None], q)
            out.append(dict(name=f"{mat}_{q}", d=d, r=r, q=q, fmt=0 if q == 4 else 2, image=image(w, sc, 0 if q == 4 else 2), x9=pack(x, 9), y37=result(y),
                            x16=x.astype(np.int16), y=y[0].astype(np.int64), depth=dep[0], w=np.ascontiguousarray((w + (8 if q == 4 else 0)).T.astype(np.uint8)),
                            sc=np.ascontiguousarray(sc.T.astype(np.uint8))))
    return out


def wanted_bytes(c, ctl):
    d = c["depth"].reshape(-1, 128); full = 2 if c["fmt"] == 0 else 4
    planes = {0: d.sum(1), 1: full * (d > 0).sum(1), 2: np.full(len(d), full * 128)}[ctl]
    return int(c["r"] // 1024 * (256 * planes.sum() + 1024 * (planes > 0).sum()) + c["d"] * 9 // 8)


def drive_more(mm, regs, buf, ybuf, mhz, cases, reps, r3, dyn, epoch_job):
    """C path for any shape; the read controls when the bitstream is R3; the ARM kernel for the same input."""
    lib, arm = build(), arm_lib(); base = int(buf.device_address); yb = int(ybuf.device_address); epoch, job = epoch_job; out = []
    at = lambda b, off=0: b.__array_interface__["data"][0] + off
    xt = np.zeros(512, np.uint64); t5 = np.zeros(5, np.uint64); mm.write(68, yb)
    for c in cases:
        n = len(c["image"]); need(n <= X, "image too large"); buf[:n] = np.frombuffer(c["image"], np.uint8); lib.bs_barrier()
        need(c["fmt"] != 0 or lib.bs_check_d4(at(np.frombuffer(c["image"], np.uint8)), c["d"], c["r"]) == 0, "damaged D4 weights")
        epoch += 1; job += 1; cmd = np.frombuffer(descriptor(job, epoch, base, n, c["d"], c["r"], c["fmt"], 1, c["q"]), np.uint32).copy()
        buf[X:X + len(c["x9"])] = np.frombuffer(c["x9"], np.uint8); lib.bs_barrier()
        for i, v in enumerate(cmd): mm.write(32 + 4 * i, int(v))
        mm.write(4, 1); end = time.monotonic() + 10
        while mm.read(8) & 15 != 10: need(not mm.read(8) & 4 and time.monotonic() < end, "load job failed: reset the board")
        mm.write(4, 4); y = np.zeros(c["r"], np.int64); yt = np.zeros(1200, np.uint64); dep = np.zeros(c["d"], np.uint8)
        for rep in range(reps + 1):
            for ctl in ((0, 1, 2) if r3 else (0,)):
                if r3: mm.write(144, dyn | ctl << 3)
                job += 1; y[:] = -1
                r = lib.bs_run(at(regs), at(cmd), job, at(c["x16"]), c["d"], at(buf, X), at(xt), at(ybuf), at(yt), at(y), c["r"] // 1024, 1, 1, at(t5))
                need(r == 0, f"engine error {r:#x}: reset the board"); need(np.array_equal(y, c["y"]), f"wrong answer {c['name']} control {ctl}")
                got = mm.read(84) * 16; hits = mm.read(148) if r3 else 0; need(got == wanted_bytes(c, ctl) - 1024 * hits, f"{c['name']} control {ctl}: read {got} bytes"); cyc = mm.read(28); mm.write(4, 4)
                if rep: out.append(dict(case=c["name"], control=ctl, rep=rep, cycles=cyc, core_us=cyc / mhz, host_us=float(t5[4]) / 1e3, read_B=got, scale_hits=hits))
            for th in (1, 4):
                ns = arm.bs_arm(at(c["w"]), at(c["sc"]), at(c["x16"]), c["d"], c["r"], c["q"], th, at(y), at(dep))
                need(np.array_equal(y, c["y"]) and np.array_equal(dep, c["depth"]), "ARM kernel differs")
                if rep: out.append(dict(case=c["name"], control=f"arm{th}", rep=rep, cycles=0, core_us=0.0, host_us=ns / 1e3, read_B=0, scale_hits=0))
        print(c["name"], "exact", flush=True)
    if r3: mm.write(144, dyn)
    return out


def report_more(rows):
    med = lambda n, c, k: median([r[k] for r in rows if r["case"] == n and r["control"] == c] or [float("nan")])
    print("\nCore time (us) and what steering gains; INT4 rows: zeros skipped (steered) against everything")
    for n in dict.fromkeys(r["case"] for r in rows):
        c = [med(n, k, "core_us") for k in (0, 1, 2)]; print(f"{n:16}" + "".join(f"{v:9.2f}" for v in c) + f"   x{c[1] / c[0]:.2f} over used cols, x{c[2] / c[0]:.2f} over everything")
    print("\nSteering on the board: the same answer with three ways of reading, and the ARM (us, host included)")
    print("case            read kB: steered  used cols  everything |  steered  used cols  everything |   1 ARM   4 ARM")
    for n in dict.fromkeys(r["case"] for r in rows):
        print(f"{n:16}" + "".join(f"{med(n, c, 'read_B') / 1e3:12.0f}" for c in (0, 1, 2)) + "  |" + "".join(f"{med(n, c, 'host_us'):10.1f}" for c in (0, 1, 2)) + "  |" + "".join(f"{med(n, c, 'host_us'):8.0f}" for c in ("arm1", "arm4")))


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
    return out, (epoch, job)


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


def down_cases(jobs):
    from images import select
    out = []
    for n in CASES:
        _, _, _, q, fmt, im, x9, y37, _ = jobs[n]; x = field(x9, 9); dep = select(x[None], q)[0]
        w = np.zeros((3072, 1024), np.uint8); p = 2 if q == 4 else 4; b = np.frombuffer(im, np.uint8)
        for i, v in enumerate(b[:p * 3072 * 256].reshape(p, 3072, 256)):
            w = (w << 2) | ((v[np.arange(3072) ^ (0 if q == 4 else (0, 128, 64, 0)[i]), :, None] >> np.arange(0, 8, 2, dtype=np.uint8)) & 3).reshape(3072, 1024)
        out.append(dict(name=n, d=3072, r=1024, q=q, fmt=fmt, image=im, x9=x9, y37=y37, x16=x.astype(np.int16), y=rows_of(y37), depth=dep, w=w, sc=b[p * 3072 * 256:].copy()))
    return out


def selftest(jobs):
    """A thread plays the engine: it reads the descriptor and x, and writes the stored answer."""
    raw = [np.zeros(SIZE + 4096, np.uint8), np.zeros(16384 + 4096, np.uint8), np.zeros(1024, np.uint32)]
    off = [-(r.ctypes.data) % 4096 for r in raw]
    buf = raw[0][off[0]:off[0] + SIZE].view(Fake); ybuf = raw[1][off[1]:off[1] + 16384].view(Fake); regs = raw[2]
    buf.device_address, ybuf.device_address = 0x10000000, 0x20000000
    regs[0], regs[4] = 0x37335342, 1; stop = []
    more = down_cases(jobs) + (shape_cases(A.shapes) if A.shapes else [])
    by = {(c["x9"], c["q"]): c for c in more}

    def engine():
        while not stop:
            if regs[1] in (1, 2):
                regs[1] = 0; w = [int(v) for v in regs[8:16]]; raw_ = struct.pack("<8I", *w)
                import zlib
                assert zlib.crc32(raw_[:28]) == w[7] and w[1] > int(regs[5]), "bad descriptor"
                regs[5], regs[6] = w[1], w[2]; c = by[bytes(buf[X:X + (w[5] & 65535) * 9 // 8]), w[6] >> 16]; y = np.frombuffer(c["y37"], np.uint8); ya = int(regs[17])
                regs[21] = wanted_bytes(c, int(regs[36]) >> 3) // 16
                if ya >= 0x20000000: ybuf[ya - 0x20000000:ya - 0x20000000 + len(y)] = y
                else: buf[ya - 0x10000000:ya - 0x10000000 + len(y)] = y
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
    mm = MM(); rows, ej = drive(mm, regs, buf, ybuf, 100.0, jobs, 2, True, 7); rows2 = drive_more(mm, regs, buf, ybuf, 100.0, more, 1, True, 7, ej); stop.append(1)
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()): report(rows, 100.0); report_more(rows2)      # the times mean nothing here
    print("SELFTEST PASS", len(rows) + len(rows2), "jobs (fake engine, no times)")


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
    ol.download(); time.sleep(.1); mhz = float(Clocks.fclk0_mhz) * ratio(bit.with_suffix(".hwh")); mm = MMIO(CSR, 4096); print("PL clock", mhz, "MHz")
    if A.r3: need(mm.read(116) >> 16 == 0x5234 and mm.read(116) & 255 >= 2, "this is not an R4M bitstream (R4C has revision 1 and no read controls)")
    with allocate(shape=(SIZE,), dtype=np.uint8) as buf, allocate(shape=(16384,), dtype=np.uint8, cacheable=1) as ybuf:
        rows, ej = drive(mm, mm.array, buf, ybuf, mhz, jobs, A.reps, A.r3, A.dyn); report(rows, mhz)
        more = down_cases(jobs) + (shape_cases(A.shapes) if A.shapes else [])
        rows2 = drive_more(mm, mm.array, buf, ybuf, mhz, more, A.reps, A.r3, A.dyn, ej)
    name = time.strftime(f"r4_bench_{'r4m' if A.r3 else 'r2'}_{mhz:.0f}MHz_%Y%m%d_%H%M%S.csv")
    with open(name, "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with open(name.replace("r4_bench", "r4_steering"), "x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows2[0])); w.writeheader(); w.writerows(rows2)
    report_more(rows2); print("saved", name, "and", name.replace("r4_bench", "r4_steering"))


if __name__ == "__main__":
    main()
