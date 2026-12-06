"""Build an A4 PDF from a markdown report + figure list (one figure per page, inserted at <!-- FIGURES -->).
usage: python3 tools/report/mkreport.py report.md figs.json out.pdf
figs.json: [{"png": "path", "caption": "Figure R6.1 (format F3). ..."}, ...]   (paths relative to the repo root)"""
import sys, os, json, base64, subprocess, markdown
md, figs, out = sys.argv[1:4]
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
body = markdown.markdown(open(md, encoding="utf-8").read(), extensions=["tables", "fenced_code"])
pages = []
for f in json.load(open(figs)):
    data = base64.b64encode(open(os.path.join(ROOT, f["png"]), "rb").read()).decode()
    pages.append(f'<div class="fig"><img src="data:image/png;base64,{data}"><p class="cap">{f["caption"]}</p></div>')
body = body.replace("<!-- FIGURES -->", "\n".join(pages)) if "<!-- FIGURES -->" in body else body + "\n".join(pages)
css = """body{font-family:'Liberation Serif',serif;font-size:10.5pt;line-height:1.35;color:#111}
h1{font-size:19pt;margin:0 0 4px} h2{font-size:13.5pt;border-bottom:1.5px solid #1b8db6;padding-bottom:2px;margin-top:16px}
h3{font-size:11.5pt;margin-bottom:4px} table{border-collapse:collapse;margin:6px 0;font-size:9.5pt} td,th{border:1px solid #999;padding:3px 6px}
th{background:#eef5f9} code{font-size:9pt;background:#f3f3f3;padding:0 2px} a{color:#1b5f8c;word-break:break-all}
.fig{page-break-before:always;text-align:center} .fig img{max-width:100%;max-height:235mm;object-fit:contain}
.cap{font-size:10pt;text-align:left;margin-top:6px} p > img{max-height:80mm;max-width:100%;display:block;margin:6px auto}"""
html = out.replace(".pdf", ".html")
open(html, "w", encoding="utf-8").write(f"<!doctype html><html><head><meta charset='utf-8'><base href='file://{os.path.dirname(os.path.abspath(md))}/'><style>{css}</style></head><body>{body}</body></html>")
subprocess.run(["node", os.path.join(ROOT, "tools/report/html2pdf.js"), html, out], check=True); os.remove(html)
