"""Builds BitSieve_Everything_2026-12-05.pdf: cover/index (portrait) + solid figures (landscape) + A3 spec (portrait)
+ Day-1 report PDF + appendix (earlier A2 figures, Fig1-7)."""
import base64, markdown, subprocess, json, os
P = "/home/claude/solid/"; OUT = P + "pdf/"
CSS = """body{font-family:'Liberation Serif','Times New Roman',serif;color:#111;margin:0}
h1{font-size:26pt;margin:0 0 6px} h2{font-size:15pt;color:#0d6f8c;border-bottom:1.5px solid #0d6f8c;padding-bottom:2px;margin:16px 0 6px}
h3{font-size:12.5pt;margin:12px 0 4px} p,li{font-size:11pt;line-height:1.35} td,th{font-size:9.6pt;padding:3px 6px;border:1px solid #bbb;vertical-align:top}
th{background:#111;color:#fff} table{border-collapse:collapse;margin:6px 0} code,pre{font-family:'Liberation Mono',monospace;font-size:8.8pt}
pre{background:#f4f4f4;padding:6px 8px;white-space:pre-wrap} .tag{display:inline-block;background:#f2603d;color:#fff;padding:1px 6px;font-size:9pt}
.pg{page-break-after:always} .muted{color:#555} .box{border:1.5px solid #6b1030;padding:8px 12px;margin:8px 0}
"""
def pdf(html, path, landscape=False):
    open(path + ".html", "w").write(html)
    js = f"""const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch();const p=await b.newPage();
await p.goto('file://{path}.html');await p.waitForTimeout(500);
await p.pdf({{path:'{path}',format:'A4',landscape:{str(landscape).lower()},printBackground:true,margin:{{top:'14mm',bottom:'14mm',left:'14mm',right:'14mm'}}}});await b.close();}})();"""
    open("/tmp/_pdf.js", "w").write(js)
    subprocess.run(["node", "/tmp/_pdf.js"], check=True, cwd="/home/claude/day1/tools")
def img(path):
    return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode()
# ---------------- part 0: cover + index ----------------
cover = open(P + "tools/cover.md").read()
html0 = f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{markdown.markdown(cover, extensions=['tables'])}</body></html>"
pdf(html0, OUT + "p0_cover.pdf")
# ---------------- part 1: solid figures ----------------
FIGS = json.load(open(P + "tools/captions.json"))
pages = []
for i, (fn, title, cap) in enumerate(FIGS):
    sep = "" if i == len(FIGS) - 1 else " class='pg'"
    pages.append(f"<div{sep}><div style='font-size:15pt;font-weight:bold;margin-bottom:4px'>{title}</div>"
                 f"<img src='{img(P + 'png/' + fn)}' style='max-width:100%;max-height:150mm;display:block;margin:0 auto'>"
                 f"<p style='font-size:10.5pt;margin-top:6px'>{cap}</p></div>")
divider = ("<div class='pg' style='padding-top:55mm;text-align:center'><div style='font-size:30pt;font-weight:bold'>Part A</div>"
           "<div style='font-size:20pt;margin-top:8px'>Solid architecture set S1–S10</div><p class='muted' style='font-size:12pt;margin-top:14px'>"
           "The canonical figures for implementation. They match the A3 specification (Part B).<br>"
           "Editable sources are in the project, under <code>claude/fyp2/diagrams/solid/</code>.<br>"
           "The generator scripts are in <code>claude/fyp2/tools/solid/</code>.</p></div>")
pdf(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{divider}{''.join(pages)}</body></html>", OUT + "p1_figs.pdf", landscape=True)
# ---------------- part 2: A3 spec ----------------
spec = open(P + "A3_BitSieve_Architecture_Spec.md").read()
html2 = (f"<html><head><meta charset='utf-8'><style>{CSS} h1{{font-size:20pt}}</style></head><body>"
         f"<div style='font-size:12pt;color:#f2603d;font-weight:bold'>Part B · specification</div>{markdown.markdown(spec, extensions=['tables', 'fenced_code'])}</body></html>")
pdf(html2, OUT + "p2_spec.pdf")
# ---------------- part 4: appendix figs (Fig1-7 PNGs) ----------------
up = "/mnt/user-data/uploads/"
old = [("e968bad3-Fig1_System_Architecture.png", "Fig 1 · System architecture (first proposal)"), ("cfd70b14-Fig2_Data_Movement_Comparison.png", "Fig 2 · Data movement comparison"),
       ("e4991d54-Fig3_BitPlane_Layout_and_Fetch_Plan.png", "Fig 3 · Bit-plane layout and fetch plan"), ("27c566e1-Fig4_NMP_Engine_Microarchitecture.png", "Fig 4 · NMP engine microarchitecture"),
       ("3b8c0ea1-Fig5_ASE_and_Fetch_Planner.png", "Fig 5 · ASE and fetch planner"), ("6578fea7-Fig6_Coalescer_and_Stream_Router.png", "Fig 6 · Coalescer and stream router"),
       ("453a239b-Fig7_PlaneSerial_Lane_and_Fold.png", "Fig 7 · Plane-serial lane and fold")]
pg = ["<div class='pg' style='padding-top:50mm;text-align:center'><div style='font-size:28pt;font-weight:bold'>Appendix · history</div>"
      "<p style='font-size:13pt'>These are earlier figure sets, kept for the record. <b>They are superseded by S1–S10 wherever they differ:</b></p>"
      "<ul style='text-align:left;max-width:180mm;margin:0 auto'>"
      "<li>offset-binary + midpoint → sign-magnitude;</li><li>fold unit → operand table;</li>"
      "<li>tag FIFO and keep/drop logic → tag-free router;</li><li>fixed Θ → Θ = 0 by default;</li>"
      "<li>{4,2,skip} → {4,skip} / nested {8,4,skip};</li><li>a global tier set → per-matrix descriptors.</li></ul>"
      "<p style='font-size:12pt'>The A2 set (Arch1–2, Ckt1–5) comes first, then the first proposal (Fig 1–7).</p></div>"]
for k, (f, t) in enumerate(old):
    sep = "" if k == len(old) - 1 else " class='pg'"
    pg.append(f"<div{sep}><div style='font-size:14pt;font-weight:bold'>{t} <span class='tag'>superseded</span></div>"
              f"<img src='{img(up + f)}' style='max-width:100%;max-height:160mm;display:block;margin:4px auto'></div>")
pdf(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{pg[0]}</body></html>", OUT + "p4a_divider.pdf", landscape=True)
pdf(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{''.join(pg[1:])}</body></html>", OUT + "p4b_old.pdf", landscape=True)
# ---------------- merge ----------------
from pypdf import PdfWriter, PdfReader
w = PdfWriter()
parts = [(OUT + "p0_cover.pdf", "Cover and index"), (OUT + "p1_figs.pdf", "Part A · Solid architecture set S1–S10"),
         (OUT + "p2_spec.pdf", "Part B · A3 architecture specification"), (up + "8fe82324-BitSieve_Day1_2026-11-29.pdf", "Part C · Day-1 report (29 Nov)"),
         (OUT + "p4a_divider.pdf", "Appendix · history"), (up + "2fc45b80-BitSieve_Final_Figures.pdf", "Appendix · A2 figure set (Arch1–2, Ckt1–5)"),
         (OUT + "p4b_old.pdf", "Appendix · first proposal Fig 1–7")]
for f, t in parts:
    start = len(w.pages); w.append(PdfReader(f)); w.add_outline_item(t, start)
w.add_metadata({"/Title": "BitSieve — everything so far (29 Nov – 5 Dec 2026)", "/Author": "Khalid Ahmed Elzubair Ahmed (FYP2, UTM)"})
dst = OUT + "BitSieve_Everything_2026-12-05.pdf"
w.write(dst); print("pages", len(PdfReader(dst).pages), os.path.getsize(dst) // 1024, "KB")
for f, t in parts: print(t, len(PdfReader(f).pages))
