# BitSieve diagram style guide

Updated 5 Dec 2026 after Khalid's feedback ("I sent you pictures of the diagrams; use these formats").

**Every new diagram must follow one of the six reference formats F1–F6 below.** Name the format in the caption or report, and check the rendered PNG against that format's rules before delivering. No gate-level schematics.

Sources of the formats:
- F1–F5 are Zafri's thesis figures (Fig 2.3, 2.9, 2.10, 3.2, 3.3), which Khalid sent as screenshots.
- F6 is the CPU-microarchitecture figure Khalid sent (pastel front-end / execution engine / memory subsystem).

There is a template for each one:
- [`diagrams/reference_formats/Reference_Formats_F1_F6.png`](../diagrams/reference_formats/Reference_Formats_F1_F6.png)
- source: `tools/drawio/format_sampler.py`
- primitives: `tools/drawio/zref.py`

## What was wrong before (do not repeat)
The first "solid" set (S1–S10) used large saturated solid blocks (teal, orange, crimson) with white text everywhere. That is **not** the reference look. The references use:
- white or pastel fills with thin black outlines;
- small saturated accents only;
- depth through stacked copies;
- curved navy zoom arrows;
- embedded real plots.

## Shared rules
- **Fills:** white or pastel. The outline is thin black (1 px) or grey. Text is black.
- **Saturated colour only as accents:**
  - chassis teal `#3d8fc6`;
  - orange `#f2603d` for near-memory/BitSieve cells and highlights;
  - red `#c8174e` / green `#1d8c2a` routing lines;
  - navy `#1f3b73` zoom arrows;
  - maroon `#6b1030` diamond outlines.
- **Depth:** offset stacked copies (`stack3d`) for ranks, banks, layers, tensors and replicated units. Back copies may be dashed.
- **Arrows:**
  - curved navy block arrows (`curved`) for zoom;
  - thin lines with big black triangle heads (`tri`) for "Measure / Correlate →" steps;
  - bold black block arrows (`barrow`) between stages;
  - hollow pastel block arrows (`hollow`) in F6.
- **Fonts:** Times New Roman (renders as Liberation Serif) for F1–F5; Calibri (sans) for F6. Labels 11–16 pt.
- **Plots:** real matplotlib plots (3-D scatter, heat map, bars) embedded with `image()`. Label any illustrative plot as such.
- **Captions:** "Figure N.M  text". Composite figures carry (a), (b) … labels.

## The six reference formats
| Format | Use it for | Must have |
|---|---|---|
| **F1 Data-movement storyboard** (Zafri Fig 2.3) | how data moves for ONE operation (a token, a GEMV, a tile) | gradient-filled tensor stacks with ∗ and = between operands; the teal computer chassis with orange engine cells in Memory; a "Memory Wall" column; red/green routing lines from operands to a yellow neuron/lane circle; navy fat arrows out |
| **F2 Hierarchy zoom** (Fig 2.9) | where something sits (controller → chip → bank → row → chunk → beat) | white boxes with thin outlines; 3-D stacked ranks/banks; big **curved navy** arrows between levels; one highlighted element per level (navy outline or orange fill); small cell/sub-array at the end |
| **F3 Layer stack + plot** (Fig 2.10) | per-layer / per-matrix behaviour (sensitivity, tier mix, sparsity) | vertical stack of thin-outlined boxes in a red→pink gradient, labelled with shapes; curved residual arcs on the left; "Measure / Correlate" lines with big triangle heads; **real** 3-D scatter or heat-map plots on the right |
| **F4 Loop / agent flow** (Fig 3.2) | calibration, search and control loops (allocator, Θ calibration, firmware loop) | long-dashed "environment" box; simple drawn icons (agent, maze), never logos; State / Reward / Actions loop drawn with thin lines; before → after grids of small squares |
| **F5 Decision + system composite** (Fig 3.3) | a decision or partition (tier choice, CPU vs engine) | dotted panel with bracketed small-square matrices (× / =); **white diamond with maroon outline**; branches into the teal chassis with orange engine squares; orange dotted side panel with adder trees (orange ⊕) and a big black arrow |
| **F6 CPU-microarchitecture** (Khalid's screenshot) | engine / SoC microarchitecture block diagrams | pastel regions (front-end pink `#f2d7d5`, execution yellow `#fdf2c4`, memory blue `#dae8f5`) with black outlines; tall boxes with **rotated** labels; dashed ellipses for groups ("Execution Ports"-style); stacked dashed copies (ALU ×N); orange trapezoid for a queue; hollow pastel block arrows (issue/commit style); dash-dot blue separators with italic blue labels ("per token" / "per tile"); legend blocks on the right; Calibri |

**Which format for which BitSieve figure:**
- SoC and engine → F6.
- DRAM layout → F2.
- One-token data movement → F1.
- Tier decision → F5.
- Allocator / calibration → F4.
- Per-layer results → F3.
- Results → charts (hatched bars, line plots over a swept knob, heat maps, timelines).

## Tools
- `tools/drawio/zstyle.py`: the base class `Z` (blocks, text, panels, grids, brackets, block arrows, chassis).
- `tools/drawio/zref.py`: class `ZR(Z)`, which adds the reference-format primitives:
  - `ob` (thin-outline box), `stack3d`, `tensor`, `curved`, `tri`, `arc`, `tl` (thin connector), `odiamond`, `bmatrix`, `adder_tree`;
  - `region`, `vbox` (rotated label), `trap`, `dellipse`, `hollow`, `legend6`, `separator`, `itlabel`;
  - `zchassis`, `image` (embed a PNG), `icon_agent`, `icon_maze`.
- Render with `tools/drawio/render_dv.js` (draw.io's own viewer in headless Chromium). **Look at every PNG** and fix overlaps before delivering.

## Zafri's research method (what we copy)
1. **Aim and objectives:** one aim, two objectives (algorithm = Phase 1, hardware = Phase 2).
2. **Scope:** for each objective, lettered items (a)–(f) giving the goal, metric, models/datasets, tools and hardware.
3. **Methodology chapter:**
   - overview figure plus flowchart;
   - experimental setup;
   - simulation methodology and assumptions.
4. **One chapter per contribution:** method → setup → results → summary.
5. **Tools:** gem5 + Ramulator 2.0 (we use Ramulator 2.1); SystemVerilog + Synopsys DC for area; Vivado; PyTorch/numpy.
6. **Results:**
   - hatched normalised speed-up bars across a swept knob;
   - sensitivity sweeps;
   - performance per area;
   - area breakdown.
7. **Honesty:** state assumptions, justify the representative workload, and name proxies as proxies.
