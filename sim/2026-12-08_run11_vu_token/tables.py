"""Run 11: results.json -> tables.md.  usage: cd sim/2026-12-08_run11_vu_token && python3 tables.py"""
import json
r = json.load(open("results.json")); L = ["# Run 11 tables (generated from results.json by tables.py)\n",
     "## E1: full token at context 512 [sim: engine cycle model on real plans + op-level VU]\n",
     "| configuration | engine only tok/s | A3.1 VU tok/s | Run-11 VU tok/s | Run-11 ms: engine / head / attention / VU / fw |\n|---|---|---|---|---|"]
for c, v in r["E1"].items():
    b = v["fixed"]["br_ms"]
    L.append(f"| {c} | {1e3/v['engine_only_ms']:.1f} | {v['a31']['tok_s']:.1f} | {v['fixed']['tok_s']:.1f} | {b['engine']:.2f} / {b['head']:.2f} / {b['attention']:.2f} / {b['vu_elem']:.3f} / {b['fw']:.3f} |")
L += ["\n## E2: fix ladder (cumulative), context 512, tok/s\n", "| step | dense+INT8 | dense+INT4 | N3.0+2P |\n|---|---|---|---|"]
for i, row in enumerate(r["E2"]["N3.0+2P"]):
    L.append(f"| {row['step']} | {r['E2']['D4+INT8'][i]['tok_s']:.1f} | {r['E2']['D4+INT4'][i]['tok_s']:.1f} | {row['tok_s']:.1f} |")
C = r["E3"]["ctx"]
L += ["\n## E3: context sweep, tok/s (KV via 4 HP ports / via HPC0)\n", "| configuration | " + " | ".join(map(str, C)) + " |\n|---|" + "---|" * len(C)]
for c in r["E3"]["4HP"]:
    L.append(f"| {c} | " + " | ".join(f"{a:.1f} / {b:.1f}" for a, b in zip(r["E3"]["4HP"][c], r["E3"]["HPC0"][c])) + " |")
L.append("| attention ms/token | " + " | ".join(f"{a:.2f} / {b:.2f}" for a, b in zip(r["E3"]["attn_ms_per_token"]["4HP"], r["E3"]["attn_ms_per_token"]["HPC0"])) + " |")
L += ["\n## E5: KV precision x MAC array (N3.0+2P, KV via 4 HP), tok/s [time only]\n", "| variant | " + " | ".join(map(str, C)) + " |\n|---|" + "---|" * len(C)]
for k, v in r["E5"].items(): L.append(f"| {k} | " + " | ".join(f"{x:.1f}" for x in v) + " |")
L.append("\n## E6: scratchpad peak bytes [est]\n\n| context | scores buffered | online softmax, 256-pos blocks |\n|---|---|---|")
for k, v in r["E6"].items(): L.append(f"| {k} | {v['buffered']['peak']} | {v['online256']['peak']} |")
L.append("\n## E7: A7-Lite (Qwen3-0.6B for comparison only; INT8 head; VU 16 MAC + 4 lanes at 100 MHz)\n\n| point | engine ms | VU ms | attention ms | tok/s | attention bound |\n|---|---|---|---|---|---|")
for k, v in r["E7"].items(): L.append(f"| {k} | {v['engine_ms']:.1f} | {v['vu_ms']:.1f} | {v['attn_ms']:.1f} | {v['tok_s']:.2f} | {v['bound']} |")
L.append("\n## Per-layer VU steps, Run-11 VU, context 512 (µs)\n\n| phase | step | µs |\n|---|---|---|")
for p, n, c in r["per_layer_steps_us"]["fixed"]: L.append(f"| {p} | {n} | {c:.2f} |")
open("tables.md", "w").write("\n".join(L) + "\n")
