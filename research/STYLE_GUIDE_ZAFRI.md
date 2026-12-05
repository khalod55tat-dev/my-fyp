# Diagram style guide (after Zafri's PhD thesis, UTM 2026)

Every BitSieve diagram is drawn in this style. No gate-level schematics.

## Look
- **Font:** Times New Roman everywhere (renders as Liberation Serif). Labels 12–16 pt. Captions read "Figure N.M  text".
- **Fills are flat and solid, with no outline and no gradient.** Text on a coloured block is white.
  - Teal `#1b8db6` = conventional hardware (CPU, cache, bus, storage, memory, banks, router).
  - Dark teal `#0d6f8c` = matrix tiles, weights, on-chip storage.
  - Orange-red `#f2603d` = **our contribution / near-memory units / fetched data**.
  - Orange tints `#f7a48c` and `#f6d3c8` = lighter tiers.
  - Crimson `#c8174e` = highlighted values and the BitSieve datapath.
  - Maroon `#6b1030` = algorithm / software blocks (Phase 1) and data in DRAM.
  - Purple `#9b3fe0` = special units (operand table, counters).
  - Green `#1d8c2a` = DSP / multiply units.
  - Black = control bar, terminators and arrows.
- **Phase backgrounds:** mauve `#d8bfca` (Phase 1, algorithm) and light teal `#c9e6f0` (Phase 2, hardware).
- **Containers:** dotted (`2 3`) or long-dashed (`10 6`) rectangles; title above, centred, or inside top-left in the container colour.
- **Arrows:** bold black block arrows (flexArrow) between stages; thin open-head lines for dataflow.
- **Signature motifs:** the "computer chassis" (double teal frame, notches, comb of ticks, IO tag; CPU, cache bar, bus bar, Storage → Memory with small orange squares for the near-memory engine); matrices as grids of small squares in brackets; bit-width colour bars; worked numeric examples in outlined boxes; banks with a row-buffer bar; a black control bar spanning the engine; arrays of small squares for lanes.
- **Composite figures** carry subfigure labels (a), (b), … plus a full caption.

## Figure-type catalogue: pick the figure by what it must show
| To show… | Type (Zafri figure it copies) |
|---|---|
| How data moves for ONE operation | Data-movement storyboard (Fig 2.3) |
| Where something sits in a hierarchy | Hierarchy zoom (Fig 2.9) |
| Per-layer behaviour or analysis | Layer stack + plot (Fig 2.10) |
| A search / calibration / control loop | Loop / agent flow (Fig 3.2) |
| A decision or partition | Decision + system composite (Fig 3.3) |
| An overview of the whole research | Overview + flowchart (Fig 3.1) |
| A concept on matrices | Matrix-grid figure (Fig 5.1) |
| Microarchitecture + worked example | Composite (a)–(f) panel (Fig 5.3) |
| Results | Charts: hatched normalised bars, line plots over a swept knob, stacked bars, heat maps, Gantt/timelines, tables |

Rules: vary the types; no gate-level schematics; every figure gets a caption that says what to look at.

## How to draw (tools in `tools/drawio/`)
- `zstyle.py` (class `Z`): `zb` (block), `zt` (text), `zpanel`, `bg`, `grid`, `brackets`, `barrow` (black block arrow), `zline`, `pill`, `chassis`, `diamond`, `bits`, `circ`, `chip`.
- It builds on `dio.py` and `ckt.py` (draw.io XML builders).
- Render with `render_dv.js`, which uses draw.io's own viewer (`viewer-static.min.js` + `stencils.min.js` from github.com/jgraph/drawio `src/main/webapp/js/`) driven by Playwright.

## Zafri's research method (what we copy)
1. One aim and two objectives: algorithm (Phase 1) and hardware (Phase 2).
2. Scope of work per objective as lettered items (a)–(f): goal, metric, models/datasets, tools, hardware.
3. Methodology chapter: overview figure + flowchart; experimental setup; simulation methodology and assumptions.
4. One chapter per contribution: proposed method → setup → results → summary.
5. Tools: gem5 + **Ramulator 2.0** for DRAM timing; SystemVerilog + Synopsys DC (32 nm) for area; Vivado; PyTorch.
6. Results: hatched normalised speed-up bars across a swept parameter, sensitivity sweeps, performance per area, area breakdown.
7. Honesty devices: stated assumptions, a justified representative workload, proxies named as proxies.
