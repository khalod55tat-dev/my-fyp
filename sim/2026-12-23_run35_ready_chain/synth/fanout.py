"""fanout.py <netlist.json>: flip-flop clock-enable loads per net in a flattened Yosys JSON netlist (Run 35).
Counts every $_DFFE_* / $_SDFFE_* / $_DFFSRE_* cell bit by the net on its E pin and the write-enable bits of $mem cells;
prints the largest enable nets, the total FF count and the number of FFs with any enable [est, Yosys generic cells]."""
import json, sys, collections
m = json.load(open(sys.argv[1]))["modules"]; top = [k for k, v in m.items() if v.get("attributes", {}).get("top")] or list(m)
mod = m[top[0]]; names = {}
for n, v in mod["netnames"].items():
    for b in v["bits"]:
        if isinstance(b, int) and (b not in names or n.startswith("\\") is False): names.setdefault(b, n)
cnt = collections.Counter(); nff = 0; nffe = 0; memwe = collections.Counter()
for c in mod["cells"].values():
    t = c["type"]
    if t.startswith("$_") and "DFF" in t:
        nff += 1
        if "E" in c["connections"]:
            nffe += 1; cnt[c["connections"]["E"][0]] += 1
    if t in ("$mem", "$mem_v2"):
        for b in c["connections"].get("WR_EN", []): memwe[b] += 1
top_e = [{"net": names.get(b, str(b)), "loads": k} for b, k in cnt.most_common(5)]
print(json.dumps({"ff_bits": nff, "ff_bits_with_enable": nffe, "max_enable_fanout": top_e[0]["loads"] if top_e else 0,
                  "top_enable_nets": top_e, "mem_write_enable_bits": sum(memwe.values())}, indent=1))
