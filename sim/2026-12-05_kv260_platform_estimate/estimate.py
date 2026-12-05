"""KV260 platform estimate for Qwen3-0.6B decode (weight streaming + front-end exposure + attention), A3.1 inputs.
All outputs are ESTIMATES. Sources of constants are given next to each one."""
import json
LIN, EMB = 440.40192e6, 155.582464e6            # Qwen3-0.6B linear-layer / tied-embedding parameters (config.json)
PEAK = 2400e6 * 8                                # DDR4-2400 x64 = 19.2 GB/s (K26 data sheet)
EFF_DENSE = 0.845                                # measured dense-W4 efficiency on a KV260 (Li et al. 2025, arXiv 2502.10659)
F_PL = 250e6                                     # proposed PL clock [spec]
PORT_BW = 16 * F_PL                              # one 128-bit AXI HP port per engine slice = 4.0 GB/s
SLICES = 4
BW = min(PEAK * EFF_DENSE, SLICES * PORT_BW)     # usable dense stream bandwidth
# sparse-plan DRAM efficiency relative to dense (Run 3, Ramulator 2.1, DDR4-2400 x64, bank-group map, C = 256 B) [sim]
REL = {4.0: 1.0, 3.0: 1.31 / (4 / 3), 2.0: 1.90 / 2.0, 1.0: 3.57 / 4.0}
def tok(layer_bits, lm_bits):
    t_layer = (LIN * layer_bits / 8 + LIN / 128) / (BW * REL.get(layer_bits, 1.0))
    t_lm = (EMB * lm_bits / 8 + EMB / 128) / BW
    return t_layer + t_lm
rows = {}
for name, lb, hb in [("dense INT4 + INT4 LM head", 4, 4), ("dense INT4 + INT8 LM head", 4, 8), ("BitSieve B=3 + INT8 LM head", 3, 8),
                     ("BitSieve B=2 + INT8 LM head", 2, 8), ("BitSieve B=2 + 4-b-avg LM head", 2, 4)]:
    t = tok(lb, hb); rows[name] = dict(ms=round(t * 1e3, 2), tok_s=round(1 / t, 1))
# front-end exposure per input group (qkv, o, gate;up, down), B = 2 {4,skip}
groups = {"qkv": (1024, 4096), "o": (2048, 1024), "gate;up": (1024, 6144), "down": (3072, 1024)}
fe = {}
for g, (din, dout) in groups.items():
    t_stream = din * dout * 2 / 8 / (BW * REL[2.0])
    serial = (3 * din + 15) / F_PL                      # A3.0: pass1 + scan + pass2/plan, 1 column / cycle, not overlapped
    overlapped = (din / 4 + 15) / F_PL                  # A3.1: pass 1 at 4 columns / cycle, pass 2 + plan overlapped with streaming
    fe[g] = dict(stream_us=round(t_stream * 1e6, 1), serial_pct=round(100 * serial / (serial + t_stream), 1), overlapped_pct=round(100 * overlapped / (overlapped + t_stream), 1))
# attention at 512 context (28 layers, 16 q heads x 128, 8 kv heads x 128, INT8 KV)
ctx = 512; macs = 28 * 16 * ctx * 128 * 2; kv_bytes = 28 * 2 * ctx * 8 * 128
att = {f"VU {m} MAC/cycle": round(max(macs / (m * F_PL), kv_bytes / BW) * 1e3, 2) for m in (16, 64, 128)}
out = dict(bw_GBps=round(BW / 1e9, 2), tok=rows, frontend=fe, attention_ms_ctx512=att, kv_MB=round(kv_bytes / 1e6, 1), att_MMAC=round(macs / 1e6, 1))
json.dump(out, open("results.json", "w"), indent=1); print(json.dumps(out, indent=1))
