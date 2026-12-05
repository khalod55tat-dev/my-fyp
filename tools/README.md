# Tools

| Folder | What |
|---|---|
| `drawio/` | Zafri-style draw.io builder (`zstyle.py` → `ckt.py` → `dio.py`), **`zref.py` with the reference-format primitives F1–F6** and `format_sampler.py` (the template figure) and renderer `render_dv.js` (draw.io's own viewer in headless Chromium via Playwright). Run `bash scripts/daily_setup.sh` once to fetch the viewer JS. |
| `solid/` | Generators of the canonical figure set S1–S10 (`python3 pack_solid.py` builds S1–S9 + the packed multi-page file; `s10_chart.py` builds the S10 chart). `build_pdf.py` / `captions.json` / `cover.md` built the 5 Dec compiled PDF. |
| `a2_figures/` | Generators of the A2 figure set (Arch1–2, Ckt1–5), now history. |
| `proposal_v1_figures/` | Generators of the first proposal (Fig 1–7), history. |

The generator scripts were written for the research sandbox and use absolute paths (`/home/claude/day1/tools`, `/home/claude/solid/...`). Change `sys.path` / `OUT` at the top of a script to run it elsewhere.

Render a diagram: `cd tools/drawio && node render_dv.js <out_dir> <file.drawio>` (needs `npm i playwright` + Chromium).
