"""Run 46: worked example for Figure R46.1 from the real vector case en.2.down.p0.N3.0.hs0 (layer-2 down at position 0, the
massive-activation row): the row with the largest |z|, its y_int, S_i, s_x, c, z, fp16 bits, SS bank / word / lane and the
Y word address. Needs work/run46/real (gen_vectors.py real). Writes worked_example.json."""
import os, sys, json, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{H}/../.."); sys.path.insert(0, f"{ROOT}/model/golden")
import bitsieve_a3 as A, vu_a3 as V
D = f"{ROOT}/work/run46/real/en.2.down.p0.N3.0.hs0"
rd = lambda f: [int(l.split("//")[0], 16) for l in open(f"{D}/{f}") if l.split("//")[0].strip()]
y = np.array([v - (1 << 48) if v >> 47 else v for v in rd("y.hex")], np.int64)
sx = np.uint32(rd("sx.hex")[0]).view(np.float32)
desc = rd("desc.hex"); ddr = np.concatenate([np.frombuffer(bytes.fromhex(l.strip())[::-1], np.uint8) for l in open(f"{D}/ddr.hex") if not l.startswith("//")])
lay = dict(SC_base=desc[4], n_tiles=desc[1] >> 16, n_groups=(desc[1] & 0xFFFF) // 128, hs=0)
sb = A.ss_base(lay); d_out = len(y)
ss = ddr[sb:sb + 2 * d_out].view(np.float16); rows = np.arange(d_out)
S = np.zeros(d_out, np.float16)
for k in range(4): S[rows[((rows >> 4) & 3) == k]] = ss[k * d_out // 4:(k + 1) * d_out // 4]
z, y16 = A.ywr_ref(y, sx, S); i = int(np.argmax(np.abs(z)))
k = (i >> 4) & 3; word = ((i >> 6) << 1) | ((i >> 3) & 1); lane = i & 7; r = i & ~0x30
c = V.fmul(V.fmul(np.float32(sx), np.float32(0.0625)), S[i].astype(np.float32))
out = dict(case=os.path.basename(D), row=i, y_int=int(y[i]), S_i=float(S[i]), S_bits=f"{int(S[i].view(np.uint16)):04x}", s_x=float(sx),
           c=float(c), z=float(z[i]), y16=f"{int(y16[i]):04x}", y16_value=float(y16[i:i+1].view(np.float16)[0]), bank=k, ss_word=word, ss_lane=lane,
           ss_base=int(sb), ss_byte=int(sb + k * d_out // 2 + 2 * (16 * (i >> 6) + (i & 15))),
           beat_row=int(r), y_word=int((r >> 6) * 16 + (r & 15)), lane_in_word=k, n_sub=int(((np.abs(S.astype(np.float64)) < 2**-14)).sum()))
print(out); json.dump(out, open(f"{H}/worked_example.json", "w"), indent=1)
