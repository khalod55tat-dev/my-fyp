"""Build the daily-run PDF: report .md -> A4 HTML (images inlined, one figure per page at <!-- FIGURES -->) -> PDF (Playwright).
usage: python3 mkreport.py <report.md> <out.pdf> <figures.json>   figures.json = [[png, caption], ...] (paths relative to repo root)"""
import sys, os, re, json, base64, subprocess, markdown
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
md_path, out_pdf, figs = sys.argv[1], sys.argv[2], json.load(open(sys.argv[3]))
md = open(md_path, encoding="utf-8").read(); base = os.path.dirname(os.path.abspath(md_path))
def b64(p): return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()
def img(m):
    p = os.path.normpath(os.path.join(base, m.group(2))); return f'<img class="inl" src="{b64(p)}">'
md = re.sub(r"!\[(.*?)\]\((.*?)\)", img, md)
fig_html = "".join(f'<div class="fig"><img src="{b64(os.path.join(ROOT, p))}"><p class="cap">{c}</p></div>' for p, c in figs)
html = markdown.markdown(md, extensions=["tables"]).replace("<!-- FIGURES -->", '<h2>Figures</h2>' + fig_html)
html = html.replace("<p><!-- FIGURES --></p>", '<h2>Figures</h2>' + fig_html)
css = """@page{size:A4;margin:14mm 13mm} body{font-family:'Liberation Serif',serif;font-size:10.5pt;line-height:1.35;color:#111}
h1{font-size:18pt;color:#0d4f6c;border-bottom:2px solid #1b8db6;padding-bottom:4px} h2,h3{page-break-after:avoid} h2{font-size:13.5pt;color:#0d4f6c;margin-top:16px}
h3{font-size:11.5pt;color:#a0526e} table{page-break-inside:avoid;border-collapse:collapse;font-size:8.6pt;margin:6px 0;width:100%} th,td{border:1px solid #bbb;padding:2px 4px}
th{background:#e8f3f8} img.inl{max-width:100%;max-height:105mm;display:block;margin:6px auto} a{color:#1b8db6;word-break:break-all} code{font-size:9pt}
.fig{page-break-before:always;text-align:center} .fig img{max-width:100%;max-height:230mm} .cap{font-size:10pt;text-align:left}"""
h = os.path.splitext(out_pdf)[0] + ".html"
open(h, "w", encoding="utf-8").write(f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{html}</body></html>")
subprocess.run(["node", os.path.join(os.path.dirname(__file__), "html2pdf.js"), h, out_pdf], check=True); os.remove(h); print("pdf", out_pdf)
