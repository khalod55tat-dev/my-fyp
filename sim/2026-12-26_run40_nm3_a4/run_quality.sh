#!/bin/bash
# E1 + E1b one after the other (each needs ~2.5 GB RAM; together they would exceed the sandbox)
cd "$(dirname "$0")/../.."
python3 sim/2026-12-26_run40_nm3_a4/ynarrow.py  > sim/2026-12-26_run40_nm3_a4/ynarrow.log 2>&1
python3 sim/2026-12-26_run40_nm3_a4/colsplit.py > sim/2026-12-26_run40_nm3_a4/colsplit.log 2>&1
