#!/usr/bin/env python3
"""Pack the final version of every BitSieve diagram: PNG + editable .drawio in topic folders, plus a PDF album with an index.
usage (repo root): python3 tools/drawio/pack_final.py [out_dir]     needs: pip install pillow reportlab (pyoxipng: smaller zip)
Edit FINAL when a newer figure replaces one, and move the old one to REPLACED. Writes diagrams/README.md as well."""
import io, os, re, shutil, sys, zipfile, glob
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

try: import oxipng
except ImportError: oxipng = None

D, S = 'diagrams/daily/', 'diagrams/solid_v2/'
FINAL = [
 ('1_Near_Memory', 'Near-memory architecture (current direction)', [
  (D+'R38_1_Placement_Storyboard_F1', 'Same engine at the host or at the memory', ''),
  (D+'R39_1_NM2_Rank_Units_Hierarchy_F2', 'One BitSieve unit per rank or DIMM', 'The 8-unit result is 344.9 tok/s after Run 42; the figure shows 341.'),
  (D+'R40_1_A4_Host_Memory_Split_F6', 'A4 draft: host side, memory side and the packets between them', 'Draft architecture, not approved yet.'),
  (D+'R41_1_Tile_Height_RTL_F6', 'Tile height in the RTL', ''),
  (D+'R43_1_Board_Layer_Tile_Height_F6', 'Tile height in the KV260 board layer', ''),
  (D+'R42_1_Model_RTL_Calibration_F4', 'Speed model calibrated against the RTL', ''),
  (D+'A5_1_Shared_Fetch_Engine_F6', 'Shared-fetch engine: one weight read for K tokens', 'Draft architecture (A5). Its dense INT4 numbers are for plain codes; see R53.1.'),
  (D+'R49_1_Text_Hints_Head_F1', 'LM head by word clusters, with hints from the text', 'Part of A5.'),
  (D+'R50_1_Guess_Weights_F1', 'Guessed words count less in the shared read', 'Part of A5.'),
  (D+'R51_1_Prompt_Pass_F3', 'Reading the prompt: bits per layer, late layers only store K and V', 'Part of A5.'),
  (D+'R53_1_Steered_Or_Dense_F6', 'Column choice or dense 4-bit read: where each one is faster', 'Part of A5, newest.'),
  (D+'R52_1_board_quality', 'Quality and speed of the board formats against plain and tuned INT4 (chart)', 'One word per read.'),
  (D+'R47_1_Read_Aware_Codes_F4', 'Weight codes rounded for the way they are read', 'Offline step of A5.'),
  (D+'A5_2_Why_The_Ladder_F1', 'Why four tokens need the precision ladder', 'Real activations.')]),
 ('2_System_Overview', 'System overview (main set)', [
  (S+'S1v2_SoC_KV260_F6', 'SoC on the KV260', 'Outdated labels: scratchpad is 64 KB (not 32), partial y is 36 b (not 32), 16 counters (not 9), 16 reads outstanding.'),
  (S+'S2v2_Storyboard_KV260_F1', 'What crosses the memory wall', 'Outdated: the LM head now uses the S2.0 screen with K = 512; the full token is 62.2 tok/s.'),
  (S+'S3v2_Engine_KV260_F6', 'Engine microarchitecture', 'Outdated labels: one 24-b accumulator (not two of 20 b), 36-b reduce (not 32), 16 counters (not 9).'),
  (S+'S4v2_Tiering_KV260_F5', 'Budget-exact tiering', ''),
  (S+'S5v2_DRAM_Layout_KV260_F2', 'DRAM layout, from the controller to one lane', ''),
  (S+'S6v2_Replay_KV260_F4', 'Plan once, replay per tile', 'Plan RAM is now 4 128 entries (figure: 4 096).'),
  (S+'S7v2_Lane_Scale_F6', 'Lane and scale stage with a worked example', 'Outdated: the RTL has one 24-b accumulator (16 acc0 + acc1) instead of two.'),
  (S+'S8v2_ProgModel_KV260_F6', 'Programming model: instructions, descriptor, command list', 'Outdated: LM head screen is S2.0 with K = 512 (figure: N3.0, K = 128); 16 counters.'),
  (S+'S9v2_Toolflow_F4', 'Offline tool flow', ''),
  (S+'S10v2_Bytes_Time_KV260_chart', 'Bytes and time per token (chart)', 'Outdated: the design point is 62.2 tok/s with the newer LM head (figure: 57.9).')]),
 ('3_Engine_RTL', 'Engine blocks as built in RTL', [
  (D+'R19_1_RTL_Frontend_Planner_F6', 'Front-end and planner', ''),
  (D+'R20_1_RTL_Replay_AGU_Router_F6', 'Dispatcher, address generator, router, stream merge', ''),
  (D+'R26_1_Matrix_Tail_Dispatch_F1', 'Dispatch order: largest unit first', ''),
  (D+'R21_1_RTL_Lanes_Drain_Reduce_F6', 'Lanes, scale drain and reduce', ''),
  (D+'R33_1_Review_Fixes_Lane_Pipeline_F6', 'Update: one-adder lane pipeline', 'Latest change to the lanes; read with the figure before it.'),
  (D+'R22_1_Ctrl_Core_Top_F6', 'Control and complete engine (bs_core)', ''),
  (D+'R23_1_Astra_Port_Fixes_F6', 'Update: six corner-case fixes in bs_core', 'Latest change to bs_core; read with the figure before it.'),
  (D+'R46_1_fp16_Y_Writer_F6', 'fp16 Y writer at the reduce output', ''),
  (D+'R44_1_Job_State_Search_F4', 'Update: a job no longer depends on the job before it', '')]),
 ('4_LM_Head', 'LM head', [
  (D+'R17_1_Head_Screen_Zoom_F2', 'Method: cheap screen, then exact refine', ''),
  (D+'R32_1_TwoPass_Head_One_Descriptor_F6', 'Complete two-pass head in one descriptor', ''),
  (D+'R27_1_TopK_Tracker_RTL_F6', 'Top-K tracker', ''),
  (D+'R28_1_Gumbel_Noise_Unit_RTL_F6', 'Gumbel noise unit', ''),
  (D+'R35_1_LMHead_Ready_Chain_F6', 'Update: reduce, noise unit and tracker without a long ready path', 'Latest change to the noise unit and the reduce.'),
  (D+'R31_1_LMHead_Pass2_Refine_F6', 'Refine unit (pass 2)', ''),
  (D+'R36_1_Refine_StageB_Pipeline_F6', 'Update: pipelined final stage of the refine unit', 'Latest change to the refine unit.'),
  (D+'R18_1_Gumbel_S2_Trace_F5', 'Sampling choice and trace log', ''),
  (D+'R14_2_Block_Refine_Zoom_F2', 'Refine without a row copy (A7-Lite option)', 'For the secondary board; the RTL rejects this mode.')]),
 ('5_RISCV_Control', 'RISC-V control', [
  (D+'R24_1_PCPI_Firmware_SoC_F6', 'PicoRV32 firmware drives the engine', ''),
  (D+'R34_1_Firmware_OneDescriptor_Head_F6', 'Firmware runs the complete LM head', '')]),
 ('6_Vector_Unit_and_Token', 'Vector unit and whole token (paused since 24 Dec)', [
  (D+'R11_1_Decode_Step_VU_KV_F6', 'One decode step and the KV cache path', 'Outdated numbers: 57.9 tok/s is now 62.2.'),
  (D+'R15_1_VU_Bit_Exact_F6', 'Vector unit number formats', ''),
  (D+'R37_1_VU_RMSNorm_Lanes_F6', 'RMSNorm block in RTL', ''),
  (D+'R16_1_Whole_Token_F3', 'One token through the whole path', 'Uses the older LM head setting (N3.0 screen, K = 128).')]),
 ('7_Studies_and_Verification', 'Studies and verification', [
  (D+'Z1_Research_Overview', 'Research overview: objectives and phases', 'Outdated: shows the A7-Lite board and a 2-bit tier that was dropped. No newer version exists.'),
  (D+'D2_1_TierSets_Composite', 'Weight formats and tier sets compared', ''),
  (D+'R5_1_Storyboard_GRINQH_vs_BitSieve', 'GRINQH on a GPU against BitSieve', 'The BitSieve side shows the A7-Lite board.'),
  (D+'R6_1_Qwen3_Layer_Stack_F3', 'Qwen3-0.6B: which matrices are sensitive', ''),
  (D+'R7_1_Qwen3_Layer_Plan_F3', 'Qwen3-0.6B: bits per layer', ''),
  (D+'R12_1_Verification_Harness_F6', 'Verification kit', ''),
  (D+'R25_1_AQED_Formal_Loop_F4', 'Formal checks', ''),
  (D+'R45_1_Nothing_Survives_Start_F5', 'Formal check: nothing survives a start', '')]),
]
REPLACED = [
 ('Fig1 to Fig7 (proposal, 28 Nov)', 'folder 2'), ('Arch1, Arch2, Ckt1 to Ckt5 (28 Nov)', 'folder 2'), ('S1 to S10, first version (5 Dec)', 'folder 2, version 2 of each'),
 ('Z2 Fetch plan dataflow', '2-02, 2-06'), ('Z3 Microarchitecture', '2-03, 2-07'), ('D2_2 Nested tier decision', '2-04'), ('R3_1 DRAM hierarchy (DDR3)', '2-05'),
 ('R4_1 Layer stack, GPT-2', '7-04, 7-05'), ('R4_2 Budget allocator loop', '2-09'), ('R5_2 Footprint-capped plans, GPT-2', '7-05'), ('R8_1 Golden vector loop', '7-06'),
 ('R9_1 Cycle model', '1-06, 2-10'), ('R10_1 First two-pass LM head', '4-01, 4-02'), ('R13_1 First sampling study', '4-08'), ('R14_1 Gumbel unit before RTL', '4-04'),
 ('R29_1 LM head pass 1 only', '4-02'), ('R30_1 Firmware, pass 1 only', '5-02'),
 ('R48_1 Word-cluster head without hints', 'R49_1')]
OLD = ['diagrams/proposal_v1/png/*.png', 'diagrams/a2_final/png/*.png', 'diagrams/solid/png/*.png']

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'work/final_diagrams'; root = os.path.join(out, 'BitSieve_Final_Diagrams')
    shutil.rmtree(root, ignore_errors=True); os.makedirs(root)
    used = {os.path.basename(s) for _, _, l in FINAL for s, _, _ in l}; have = {os.path.basename(p)[:-4] for p in glob.glob(D+'*.png')+glob.glob(S+'*.png')}
    rep = have - used; named = {t.split()[0] for t, _ in REPLACED}
    miss = [r for r in rep if re.match(r'(Z\d|[ADR]\d+_\d)', r).group(1) not in {n.rstrip(',') for n in named}]
    assert not (used - have) and not miss, (used - have, miss)              # every figure is either final or replaced
    pages = []
    for k, (fold, head, items) in enumerate(FINAL, 1):
        os.makedirs(f'{root}/{fold}')
        for i, (src, title, note) in enumerate(items, 1):
            slug = re.sub(r'[^A-Za-z0-9]+', '_', title).strip('_'); code = re.match(r'(S\d+v2|Z\d|[ADR]\d+_\d)', os.path.basename(src)).group(1)
            name = f'{k}-{i:02d}_{slug}_{code}'; shutil.copy(src+'.png', f'{root}/{fold}/{name}.png')
            if oxipng: oxipng.optimize(f'{root}/{fold}/{name}.png', level=2)      # lossless, same pixels
            if os.path.exists(src+'.drawio'): shutil.copy(src+'.drawio', f'{root}/{fold}/{name}.drawio')
            pages.append((k, i, head, title, note, code, src))
    n_old = sum(len(glob.glob(g)) for g in OLD) + len(rep)
    pdfmetrics.registerFont(TTFont('R', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')); pdfmetrics.registerFont(TTFont('B', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))
    pdf = f'{root}/00_Album_and_Index.pdf'; c = canvas.Canvas(pdf); c.setTitle('BitSieve: final diagrams'); W, H = A4; m = 40
    def text(x, y, s, f='R', z=9, col=0.1, w=None):
        c.setFont(f, z); c.setFillGray(col)
        for ln in simpleSplit(s, f, z, w or W-m-x): c.drawString(x, y, ln); y -= z*1.35
        return y
    c.setPageSize(A4); y = text(m, H-52, 'BitSieve: final diagrams', 'B', 18); y = text(m, y-4, f'{len(pages)} diagrams, one page each after this index. {n_old} older versions are left out (list at the end of the index).', z=9, col=.35); y -= 6
    pg0 = 3; last = 0
    for n, (k, i, head, title, note, code, _) in enumerate(pages):
        need = 14 + (24 if k != last else 0)
        if y - need < 48: c.showPage(); c.setPageSize(A4); y = H-52
        if k != last: y = text(m, y-8, f'{k}. {head}', 'B', 11); y -= 1; last = k
        c.setFont('R', 9); c.setFillGray(.1); c.drawString(m+8, y, f'{k}-{i:02d}'); c.drawString(m+44, y, title); c.setFillGray(.5); c.drawRightString(W-m, y, ('note · ' if note else '') + code + f' · p. {pg0+n}')
        c.linkRect('', f'p{n}', (m, y-3, W-m, y+9), Border='[0 0 0]'); y -= 13.2
    if c.getPageNumber() < 2: c.showPage(); c.setPageSize(A4); y = H-52
    y = text(m, y-14, 'Left out, and what replaces it', 'B', 11); y -= 1
    for a, b in REPLACED: c.setFont('R', 8.5); c.setFillGray(.1); c.drawString(m+8, y, a); c.setFillGray(.4); c.drawString(m+270, y, b); y -= 12
    assert y > 30 and c.getPageNumber() == pg0-1, (y, c.getPageNumber())
    for n, (k, i, head, title, note, code, src) in enumerate(pages):
        c.showPage(); im = Image.open(src+'.png').convert('RGB'); ps = landscape(A4) if im.width > im.height*1.05 else A4; c.setPageSize(ps); pw, ph = ps; c.bookmarkPage(f'p{n}')
        c.addOutlineEntry(f'{k}-{i:02d} {title}', f'p{n}', 0); c.setFont('B', 12); c.setFillGray(.1); c.drawString(24, ph-28, f'{k}-{i:02d}  {title}'); c.setFont('R', 8); c.setFillGray(.5); c.drawRightString(pw-24, ph-28, code)
        yb = 20
        if note:
            ls = simpleSplit('Note: '+note, 'R', 8.5, pw-48); c.setFillColorRGB(.7, .25, .05); c.setFont('R', 8.5)
            for j, ln in enumerate(ls): c.drawString(24, 16+11*(len(ls)-1-j), ln)
            yb = 22+11*len(ls)
        im.thumbnail((2200, 2200), Image.LANCZOS); b = io.BytesIO(); im.save(b, 'JPEG', quality=78); b.seek(0)
        s = min((pw-48)/im.width, (ph-42-yb)/im.height); w, h = im.width*s, im.height*s; c.drawImage(ImageReader(b), (pw-w)/2, yb+(ph-42-yb-h), w, h)
    c.save()
    z = f'{out}/BitSieve_Final_Diagrams.zip'
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as f:
        for p in sorted(glob.glob(root+'/**', recursive=True)):
            if os.path.isfile(p): f.write(p, os.path.relpath(p, out))
    r = ['# Diagrams', '', f'The final version of each figure ({len(pages)}). `python3 tools/drawio/pack_final.py` packs them into a zip with a PDF album.', 'When a new figure replaces an old one, update the lists in that script; it rewrites this page.', '']
    for k, (fold, head, items) in enumerate(FINAL, 1):
        r += [f'## {k}. {head}', '', '| Figure | File | Note |', '|---|---|---|'] + [f'| {t} | [{os.path.basename(s)}]({os.path.relpath(s, "diagrams")}.png) | {n} |' for s, t, n in items] + ['']
    r += ['## Replaced', '', '| Older figure | Now |', '|---|---|'] + [f'| {a} | {b} |' for a, b in REPLACED] + ['', 'The numbers are the ones in the zip: folder, then position in the lists above. `reference_formats/` holds the style samples F1 to F6.']
    open('diagrams/README.md', 'w').write('\n'.join(r)+'\n')
    print(len(pages), 'final,', n_old, 'older;', round(os.path.getsize(z)/1e6, 1), 'MB zip,', round(os.path.getsize(pdf)/1e6, 1), 'MB pdf')
main()
