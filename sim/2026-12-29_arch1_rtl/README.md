# Shared-fetch engine RTL (29 Dec 2026)

Tests, size and figure for `rtl/sf/`. Architecture: `docs/A5_Shared_Fetch_Draft.md`. Golden model: `model/golden/bitsieve_sf.py`.

```bash
python3 gen_vectors.py small      # 10 synthetic cases (committed in vectors/)
bash sv/run.sh                    # K = 1, 2, 4 and the DSP-adder variant, then 12 planted faults (about 5 min, Verilator)
python3 gen_vectors.py real       # 12 cases from Qwen3-0.6B (weights and work/arch1/acts.npz needed)
bash sv/run.sh real
python3 model_vs_rtl.py           # speed model against RTL cycles
bash synth/one.sh bsf_lanes "lanes K=4" "-set K 4"     # Yosys size; synth/sizes.txt has the table
python3 figure.py                 # diagrams/daily/A5_1_Shared_Fetch_Engine_F6
python3 explain/figure2.py && python3 explain/charts.py && python3 explain/build_pdf.py ../../docs/A5_Shared_Fetch_Explained.pdf
```

- Checked per run: every plan word, every read (count, 4 KB rule, at most 16 open), every output of every token, two jobs without a reset between them.
- `sv_results.txt`: 71 runs, 0 bad; 12 faults, 0 missed. Four tokens of a real 4 096 x 1 024 matrix take 30 879 cycles including 256 to load x.
- A drain bug (the read of a word that does not exist, at the end of every unit) was found by the committed two-tile case and by the real matrices; fault 6 keeps that path tested.
- `synth/muxadd_xcup.v` is a hand mapping of the one-LUT-per-bit adder, proven equal by `synth/muxadd_check.sh`. It is used only for the size estimate, because Yosys 0.33 spends a second LUT per bit. Whether Vivado finds the same mapping is not checked.
