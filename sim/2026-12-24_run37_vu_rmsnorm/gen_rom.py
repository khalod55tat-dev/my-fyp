"""Run 37: writes the rsqrt ROM case table of rtl/bs_vu_norm.sv from the golden VU (model/golden/vu_a3.py, ROM_RSQRT).
usage (repo root): python3 sim/2026-12-24_run37_vu_rmsnorm/gen_rom.py   (rewrites the block between the ROM markers)"""
import os, re, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(R, "model/golden"))
import vu_a3 as vu
w = vu.ROM_RSQRT.view("uint32")
lines = [f"      8'd{i}: rsq_rom = 32'h{int(v):08x};" for i, v in enumerate(w)]
body = "\n".join(lines)
f = os.path.join(R, "rtl/bs_vu_norm.sv"); t = open(f).read()
t2 = re.sub(r"(// ROM BEGIN[^\n]*\n).*?([ ]*// ROM END)", lambda m: m.group(1) + body + "\n" + m.group(2), t, flags=re.S)
assert body in t2; open(f, "w").write(t2); print("rsqrt ROM: 256 words written to", f)
