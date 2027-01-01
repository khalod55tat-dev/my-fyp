"""Builds BS37_R4M.zip (folder R4M) from this folder, ../rtl and ../host, with the RTL size and CRC list that run.tcl checks. usage: python3 pack.py <out.zip>"""
import hashlib, sys, zipfile, zlib
from pathlib import Path
H = Path(__file__).resolve().parent; R = ["bitsieve_kv260.v", "bs_core.sv", "bs_deal.sv", "bs_port.sv", "bs_select.sv", "bs_slice.sv", "bs_writer.sv"]; files = {}
for f in R: files[f"rtl/r4/{f}"] = (H.parent / "rtl" / f).read_bytes()
man = "set manifest {\nr4 {\n" + "".join(f"  {{{f} {len(files['rtl/r4/' + f])} {zlib.crc32(files['rtl/r4/' + f]):08x}}}\n" for f in R) + "}\n}\n"; (H / "tcl/sources.tcl").write_text(man, newline="\n")
for f in ("START_150.cmd", "R4M_150.tcl", "VERIFY.tcl", "README.txt", *(f"tcl/{n}.tcl" for n in ("batch", "checks", "design", "run", "sources"))): files[f] = (H / f).read_bytes()
for f in ("r4_bench.py", "bs_r3.c", "bs_arm.c", "cpu_us.json"): files["host/" + f] = (H.parent / "host" / f).read_bytes()
files["SHA256SUMS"] = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in sorted(files.items())).encode()
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for n, b in files.items(): z.writestr("R4M/" + n, b)
print(sys.argv[1], len(files), "files")
