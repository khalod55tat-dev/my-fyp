#!/usr/bin/env bash
# Run 16: Icarus regression of the whole-token case (prompt A, decode step 0): every layer directory present through the
# Run-15 VU reference (tb_vu.sv, now parameterised by the position P), the LM-head screen through the Run-12 tracker
# (tb_topk.sv) and the head pass 2 + greedy pick (tb_vu.sv +HEAD); planted faults must FAIL.
# The repo keeps layers 0, 13, 27 + head; rebuild all 28 with whole_token.py (see its docstring) - the files are then checked
# against vectors/MANIFEST_sha256.json and the 28 layer links are checked.   usage: bash sim/2026-12-10_run16_whole_token/sv/run_sv.sh
set -e
cd "$(dirname "$0")"
V15=../../2026-12-10_run15_vu_formats; V12=../../2026-12-08_run12_verif_kit
P=$(ls -d ../vectors/tokA_L0_p* | sed 's/.*_p//')
iverilog -g2012 -Ptb_vu.P=$P -o tb_vu $V15/sv/tb_vu.sv
iverilog -g2012 -o tb_topk $V12/sv/tb_topk.sv
LAYERS=$(ls -d ../vectors/tokA_L*_p$P | sed 's/.*tokA_L//; s/_p.*//' | sort -n)
{
echo "whole token, prompt A, decode position $P: layers $(echo $LAYERS | wc -w) present"
python3 - <<'PY'
import hashlib, json, os
m = json.load(open("../vectors/MANIFEST_sha256.json")); bad = [f for f in m if os.path.exists("../vectors/" + f) and hashlib.sha256(open("../vectors/" + f, "rb").read()).hexdigest() != m[f]]
print(f"manifest: {sum(os.path.exists('../vectors/' + f) for f in m)} of {len(m)} files present, {len(bad)} differ ->", "PASS" if not bad else "FAIL")
PY
for l in $LAYERS; do vvp -n tb_vu +CASE=../vectors/tokA_L${l}_p$P +SFU=$V15/vectors/sfu +KSM=1 | grep -E '^tb_vu:'; done
if [ "$(echo $LAYERS | wc -w)" = 28 ]; then
  bad=0; for l in $(seq 0 26); do n=$((l+1)); cmp -s <(tail -n +2 ../vectors/tokA_L${l}_p$P/h2.hex) <(tail -n +2 ../vectors/tokA_L${n}_p$P/h_in.hex) || { echo "chain $l -> $n differs"; bad=1; }; done
  cmp -s <(tail -n +2 ../vectors/tokA_L27_p$P/h2.hex) <(tail -n +2 ../vectors/tokA_head/h_last.hex) || { echo "chain 27 -> head differs"; bad=1; }
  [ $bad = 0 ] && echo "layer chaining h_in(l+1) == h2(l), 27 -> head: PASS (28 links)" || echo "layer chaining: FAIL"
fi
echo "LM head: screen -> tracker (K = 128), pass 2 + greedy"
vvp -n tb_topk +CASE=../vectors/tokA_head +K=128 +MODE=u | grep -E '^tb_topk' | tail -1
vvp -n tb_vu +HEAD=../vectors/tokA_head +SFU=$V15/vectors/sfu | grep -E '^tb_vu:'
echo "planted faults (each must FAIL): head FAULT 6 (s8 group address), layer 0 without K smoothing, layer 27 FAULT 2 (sum order)"
vvp -n tb_vu +HEAD=../vectors/tokA_head +SFU=$V15/vectors/sfu +FAULT=6 | grep -E '^tb_vu:'
vvp -n tb_vu +CASE=../vectors/tokA_L0_p$P +SFU=$V15/vectors/sfu +KSM=0 | grep -E '^tb_vu:'
vvp -n tb_vu +CASE=../vectors/tokA_L27_p$P +SFU=$V15/vectors/sfu +KSM=1 +FAULT=2 | grep -E '^tb_vu:'
} | tee sv_results.txt
rm -f tb_vu tb_topk
