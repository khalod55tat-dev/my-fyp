"""Regenerate the solid set S1-S9 (draw.io) and pack them as one compressed multi-page file for the project / draw.io.
usage: python3 pack_solid.py            (expects the s*.py scripts next to this file and zstyle/ckt/dio in /home/claude/day1/tools)
S10 is a matplotlib chart: python3 s10_chart.py"""
import subprocess, glob, os, re, zlib, base64, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = "/home/claude/solid/drawio/"
os.makedirs(OUT, exist_ok=True)
for s in sorted(glob.glob(os.path.join(HERE, "s[1-9]_*.py"))):
    subprocess.run(["python3", s], check=True, cwd=HERE, stdout=subprocess.DEVNULL)
pages = []
for f in sorted(glob.glob(OUT + "S[1-9]_*.drawio")):
    x = open(f, encoding="utf-8").read()
    name = re.search(r'<diagram id="([^"]+)"', x).group(1)
    model = x[x.index("<mxGraphModel"): x.index("</mxGraphModel>") + len("</mxGraphModel>")]
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    data = base64.b64encode(c.compress(urllib.parse.quote(model, safe="").encode()) + c.flush()).decode()
    pages.append(f'<diagram id="{name}" name="{name}">{data}</diagram>')
dst = OUT + "BitSieve_Solid_Set.drawio"
open(dst, "w").write('<mxfile host="app.diagrams.net" type="device">\n' + "\n".join(pages) + "\n</mxfile>\n")
print("packed", len(pages), "pages ->", dst, os.path.getsize(dst), "bytes")
