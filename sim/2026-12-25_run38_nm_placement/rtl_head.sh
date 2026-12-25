#!/usr/bin/env bash
# Run 38 E1b: real Qwen3-0.6B LM head (S2.0 screen + K 512 INT8 refine, one descriptor) through the board shell with a host
# link on every read. Needs: python3 sim/2026-12-22_run32_refine_core/gen_vectors.py real (writes work/run32/, git-ignored).
# usage (repo root): bash sim/2026-12-25_run38_nm_placement/rtl_head.sh -> rtl_head.txt
set -u
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; B=$R/sim/2026-12-24_board_shell; W=$R/work/run32; O=$D/rtl_head.txt; : > "$O"
cd "$R/rtl"
for cfg in "0 0" "16 0" "32 0" "48 0" "56 0" "64 0" "32 125" "64 125" "64 250" "64 500"; do set -- $cfg
  echo "link_bpc $1 link_lat $2" >> "$O"
  SEED=1 LINK_BPC=$1 LINK_LAT=$2 "$B/obj_shell/bench" head "$W/real_en_p37_S2_K512" "$W/img_S2/ddr.hex" >> "$O" 2>&1
done
grep -c "PASS" "$O"
