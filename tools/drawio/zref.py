"""zref.py - drawing primitives that reproduce Khalid's REFERENCE FORMATS (his screenshots, 5 Dec 2026).

F1 storyboard (Zafri Fig 2.3) · F2 hierarchy zoom (Fig 2.9) · F3 layer stack + plot (Fig 2.10)
F4 loop / agent flow (Fig 3.2) · F5 decision + system composite (Fig 3.3) · F6 CPU-microarchitecture (pastel regions)

Look rules shared by all formats (this is what the earlier "solid" set got wrong):
  * WHITE or PASTEL fills with THIN BLACK outlines are the default. Saturated solid fills are only accents
    (chassis teal, orange PIM squares, red/green routing, navy zoom arrows, highlighted cells).
  * Depth is shown with offset STACKED copies (ranks, banks, layers, tensors), not with big flat slabs.
  * Big CURVED navy arrows for zoom; thin lines with BIG BLACK TRIANGLE heads for "Correlate ->" style steps.
  * Real mini-plots (matplotlib, e.g. 3-D scatter) are embedded as images next to the diagram (F3).
  * Fonts: Times New Roman for F1-F5 (Zafri), Calibri/sans for F6 (CPU microarchitecture).
Built on zstyle.Z, so every older helper still works."""
import base64
from zstyle import *

NAVY, NAVY_D = "#1f3b73", "#16305e"
ZTEAL = "#3d8fc6"                       # Zafri chassis teal (lighter than TEAL)
RED_GRAD = ["#ef6f6a", "#f39893", "#f7c4c1"]
YELLOW_N = "#fff4a3"                    # neuron / activation box
P_FRONT, P_EXEC, P_MEM = "#f2d7d5", "#fdf2c4", "#dae8f5"   # F6 pastel regions
P_ORANGE, P_ORANGE_L, P_BLUE_LINE = "#f0883e", "#f9cfa6", "#2e75b6"
SANS = "fontFamily=Calibri;"

def _st(fill, stroke, sw, dashed, size, fc, font, extra, rounded=0, bold=False, italic=False, valign="middle", align="center"):
    return (f"rounded={rounded};arcSize=10;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth={sw};"
            + ("dashed=1;dashPattern=4 3;" if dashed is True else (f"dashed=1;dashPattern={dashed};" if dashed else ""))
            + font + f"fontSize={size};fontColor={fc};fontStyle={(1 if bold else 0) + (2 if italic else 0)};verticalAlign={valign};align={align};" + extra)

class ZR(Z):
    # ---------- generic thin-outline box (the default block in every reference format) ----------
    def ob(self, x, y, w, h, label="", fill="#ffffff", stroke="#000000", sw=1, dashed=False, size=12, fc="#000000",
           sans=False, rounded=0, bold=False, italic=False, extra="", valign="middle", align="center"):
        st = _st(fill, stroke, sw, dashed, size, fc, SANS if sans else F, extra, rounded, bold, italic, valign, align)
        return P(self.box(x, y, w, h, label, st), x, y, w, h, dict(STD4, l0=(0, .3, 0, 0), l1=(0, .7, 0, 0), r0=(1, .3, 0, 0),
                 r1=(1, .7, 0, 0), t0=(.3, 0, 0, 0), t1=(.7, 0, 0, 0), b0=(.3, 1, 0, 0), b1=(.7, 1, 0, 0)))
    # ---------- offset stacked copies (DIMM ranks, bank stacks, feature-map stacks, ALU copies) ----------
    def stack3d(self, x, y, w, h, n=3, dx=8, dy=-8, fill="#ffffff", stroke="#000000", label="", size=11, back_dashed=False,
                fills=None, sans=False, fc="#000000"):
        for k in range(n - 1, 0, -1):
            f = fills[k] if fills else fill
            self.ob(x + k * dx, y + k * dy, w, h, "", fill=f, stroke=stroke, dashed=back_dashed, sans=sans)
        return self.ob(x, y, w, h, label, fill=(fills[0] if fills else fill), stroke=stroke, size=size, sans=sans, fc=fc)
    # ---------- tensor stack with gradient squares (F1) ----------
    def tensor(self, x, y, s, n=3, c0="#6b1030", c1="#c8174e", d=10, label=""):
        for k in range(n - 1, -1, -1):
            self.box(x + k * d, y - k * d, s, s, "", f"rounded=0;html=1;fillColor={c0};gradientColor={c1};gradientDirection=north;strokeColor=#ffffff;strokeWidth=1;")
        if label: self.zt(x - 10, y - n * d - 24, label, 12, w=s + n * d + 20)
    # ---------- big curved zoom arrow (F2) ----------
    def curved(self, p0, p1, via, color=NAVY, width=22):
        self.edge(None, None, "", kind="raw", sp=p0, tp=p1, pts=[via])
        c = list(self.cells[-1]); c[5] = (f"shape=flexArrow;html=1;curved=1;endArrow=block;endWidth={width*0.9};endSize={width*0.35};width={width*0.5};"
                                          f"fillColor={color};strokeColor={color};edgeStyle=none;"); self.cells[-1] = tuple(c)
    # ---------- thin line with a big black triangle head ("Correlate ->", F3; "->" steps in F4) ----------
    def tri(self, p0, p1, label="", size=13, pts=None, sw=1.5):
        self.edge(None, None, label, kind="raw", sp=p0, tp=p1, pts=pts)
        c = list(self.cells[-1]); c[5] = (f"html=1;endArrow=block;endFill=1;endSize=22;strokeColor=#000000;strokeWidth={sw};" + F +
                                          f"fontSize={size};labelBackgroundColor=#ffffff;edgeStyle=none;"); self.cells[-1] = tuple(c)
    # ---------- curved thin arc with open head (residual arcs in F3) ----------
    def arc(self, p0, p1, via, color="#000000", sw=1.5):
        self.edge(None, None, "", kind="raw", sp=p0, tp=p1, pts=[via])
        c = list(self.cells[-1]); c[5] = (f"html=1;curved=1;endArrow=open;endSize=10;strokeColor={color};strokeWidth={sw};edgeStyle=none;")
        self.cells[-1] = tuple(c)
    # ---------- thin black connector (orthogonal) ----------
    def tl(self, a, ap, b, bp, pts=None, label="", color="#000000", sw=1.2, arrow=True, dashed=False, size=11, sans=False, both=False):
        cid = self.wire(a, ap, b, bp, pts=pts, label=label, arrow=arrow)
        c = list(self.cells[-1]); c[5] = (c[5].replace("strokeColor=#000000;", "") + f"strokeColor={color};strokeWidth={sw};"
              + (SANS if sans else F) + f"fontSize={size};endArrow={'block' if arrow else 'none'};endFill=1;endSize=6;"
              + ("startArrow=block;startFill=1;startSize=6;" if both else "") + ("dashed=1;" if dashed else ""))
        self.cells[-1] = tuple(c)
    # ---------- outlined diamond (F5: white fill, maroon outline) ----------
    def odiamond(self, x, y, w, h, label, stroke=MAROON, size=16):
        st = f"rhombus;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor={stroke};strokeWidth=2;" + F + f"fontSize={size};fontColor=#000000;"
        return P(self.box(x, y, w, h, label, st), x, y, w, h, dict(STD4))
    # ---------- matrix of small squares in brackets (F5, F1) ----------
    def bmatrix(self, x, y, rows, cols, cell=9, gap=2, color=TEAL_D, hi=None, hicolor=ORANGE):
        def col(r, c): return hicolor if hi and (r, c) in hi else color
        gx, gy, gw, gh = self.grid(x, y, rows, cols, cell=cell, gap=gap, color=col)
        self.brackets(gx, gy, gw, gh, pad=5, sw=1.5); return gx, gy, gw, gh
    # ---------- adder tree of orange (+) circles (F5 BWMS / Bit Fusion) ----------
    def adder_tree(self, x, y, levels=2, d=18, dx=46, color=ORANGE):
        nodes = []
        for lv in range(levels, -1, -1):
            n = 2 ** lv; w = dx * (2 ** levels) / n
            row = []
            for k in range(n):
                cx = x + w * k + w / 2 - d / 2; cy = y + (levels - lv) * 40
                row.append(self.circ(cx, cy, d, "+", fill=color, size=12));
            nodes.append(row)
        for a, b in zip(nodes[:-1], nodes[1:]):
            for k, p in enumerate(a):
                self.tl(p, "b", b[k // 2], "t", sw=1.2, arrow=False)
        return nodes
    # ---------- F6: pastel region, rotated label box, trapezoid, dashed ellipse, hollow arrow, legend, separators ----------
    def region(self, x, y, w, h, fill=P_FRONT, sw=2):
        return self.ob(x, y, w, h, "", fill=fill, stroke="#000000", sw=sw, sans=True)
    def vbox(self, x, y, w, h, label, fill="#ffffff", dashed=False, size=13, stroke="#000000"):
        st = _st(fill, stroke, 1, dashed, size, "#000000", SANS, "horizontal=0;")
        return P(self.box(x, y, w, h, label, st), x, y, w, h, dict(STD4))
    def trap(self, x, y, w, h, label, fill=P_ORANGE, size=14):
        st = ("shape=trapezoid;perimeter=trapezoidPerimeter;direction=south;flipV=1;size=0.18;whiteSpace=wrap;html=1;"
              f"fillColor={fill};strokeColor=#000000;" + SANS + f"fontSize={size};")
        st = (f"shape=trapezoid;perimeter=trapezoidPerimeter;flipV=1;size=0.2;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=#000000;" + SANS + f"fontSize={size};")
        return P(self.box(x, y, w, h, label, st), x, y, w, h, dict(STD4))
    def dellipse(self, x, y, w, h, label="", stroke="#000000", fill="none", dashed="4 3", size=13, sw=1.5, horizontal=True):
        st = (f"ellipse;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth={sw};dashed=1;dashPattern={dashed};" + SANS +
              f"fontSize={size};" + ("" if horizontal else "horizontal=0;"))
        return P(self.box(x, y, w, h, label, st), x, y, w, h, dict(STD4))
    def hollow(self, p0, p1, fill=P_ORANGE_L, stroke="#000000", width=20, pts=None):
        self.edge(None, None, "", kind="raw", sp=p0, tp=p1, pts=pts)
        c = list(self.cells[-1]); c[5] = (f"shape=flexArrow;html=1;endArrow=block;endWidth={width*0.6};endSize={width*0.3};width={width*0.6};"
                                          f"fillColor={fill};strokeColor={stroke};strokeWidth=1;edgeStyle=none;"); self.cells[-1] = tuple(c)
    def legend6(self, x, y, items, w=150, h=40, gap=12, size=16):
        for k, (fill, text) in enumerate(items):
            self.ob(x, y + k * (h + gap), w, h, text, fill=fill, stroke="none", size=size, sans=True)
    def separator(self, x, y0, y1, color=P_BLUE_LINE):
        self.line((x, y0), (x, y1), color=color, dash="8 3 2 3", sw=1.5)
    def itlabel(self, x, y, w, s, color=P_BLUE_LINE, size=16):
        self.box(x, y, w, 24, s, "text;html=1;align=center;verticalAlign=middle;strokeColor=none;fillColor=none;" + SANS +
                 f"fontSize={size};fontColor={color};fontStyle=2;")
    # ---------- chassis in Zafri's lighter look (F1/F5): teal frame, white gaps, teal inner blocks ----------
    def zchassis(self, x, y, w, h, cpu="CPU", engine="", engine_n=6, cache="L1/L2/L3 Cache", bus="System Bus"):
        return self.chassis(x, y, w, h, cpu=cpu, mem="Memory", storage="Storage", bus=bus, cache=cache,
                            engine_cells=engine_n if engine else 0, engine_label=engine)
    # ---------- embed a PNG (e.g. a matplotlib 3-D scatter) ----------
    def image(self, x, y, w, h, png_path):
        data = base64.b64encode(open(png_path, "rb").read()).decode()
        self.box(x, y, w, h, "", f"shape=image;html=1;verticalLabelPosition=bottom;imageAspect=1;aspect=fixed;image=data:image/png,{data};")
    # ---------- simple drawn icons (no logos): robot agent, maze environment ----------
    def icon_agent(self, x, y, s=56):
        self.ob(x, y, s, s, "", fill="#ffffff", stroke="#000000")
        self.ob(x + s * .22, y + s * .3, s * .56, s * .45, "", fill="#4d4d4d", stroke="none", rounded=1)
        for dx in (.36, .6): self.circ(x + s * dx, y + s * .42, s * .1, "", fill="#ffffff")
        self.ob(x + s * .46, y + s * .12, s * .08, s * .18, "", fill="#4d4d4d", stroke="none")
    def icon_maze(self, x, y, s=56):
        self.ob(x, y, s, s, "", fill="#ffffff", stroke="#000000", sw=2)
        for (a, b, c, d) in ((.25, 0, .25, .6), (.5, .4, .5, 1), (.75, 0, .75, .7), (.25, .6, .5, .6), (.5, .4, .75, .4)):
            self.line((x + a * s, y + b * s), (x + c * s, y + d * s), color="#000000", dash="1 0", sw=2)
