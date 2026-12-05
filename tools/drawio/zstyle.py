"""Zafri-thesis drawing style for draw.io (flat solid blocks, Times font, teal hardware, orange = our contribution,
maroon = algorithm phase, dotted panels with titles, bold black block arrows, grids of small squares)."""
from ckt import Ckt, P, STD4
F = "fontFamily=Times New Roman;"
TEAL, TEAL_D, TEAL_BG = "#1b8db6", "#0d6f8c", "#c9e6f0"
ORANGE, ORANGE_L, CRIMSON = "#f2603d", "#f9b3a0", "#c8174e"
MAROON, MAUVE_BG = "#6b1030", "#d8bfca"
PURPLE, GREEN, BLACK, GREY = "#9b3fe0", "#1d8c2a", "#000000", "#8a8a8a"
class Z(Ckt):
    def zb(self, x, y, w, h, label="", fill=TEAL, fc="#ffffff", size=13, bold=False, stroke="none", rounded=0, extra="", italic=False):
        st = (f"rounded={rounded};arcSize=12;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};" + F +
              f"fontSize={size};fontColor={fc};fontStyle={(1 if bold else 0) + (2 if italic else 0)};" + extra)
        return P(self.box(x, y, w, h, label, st), x, y, w, h, dict(STD4, l0=(0, .3, 0, 0), l1=(0, .7, 0, 0), r0=(1, .3, 0, 0),
                 r1=(1, .7, 0, 0), t0=(.3, 0, 0, 0), t1=(.7, 0, 0, 0), b0=(.3, 1, 0, 0), b1=(.7, 1, 0, 0)))
    def zt(self, x, y, s, size=13, w=None, color="#000000", align="center", bold=False, italic=False, h=None):
        w = w or max(30, 7.2 * len(s)); h = h or size + 8
        return self.box(x, y, w, h, s, f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;strokeColor=none;fillColor=none;" + F +
                        f"fontSize={size};fontColor={color};fontStyle={(1 if bold else 0) + (2 if italic else 0)};spacing=0;")
    def zpanel(self, x, y, w, h, title="", color="#000000", dash="2 3", fill="none", tsize=14, tpos="top", tcolor=None, sw=1.5):
        self.box(x, y, w, h, "", f"rounded=0;html=1;fillColor={fill};strokeColor={color};dashed={1 if dash else 0};"
                 + (f"dashPattern={dash};" if dash else "") + f"strokeWidth={sw};")
        if title:
            if tpos == "top": self.zt(x, y - tsize - 10, title, tsize, w=w, color=tcolor or color)
            elif tpos == "inside": self.zt(x + 6, y + 4, title, tsize, w=w - 12, color=tcolor or color, align="left")
            elif tpos == "bottom": self.zt(x, y + h + 2, title, tsize, w=w, color=tcolor or color)
    def bg(self, x, y, w, h, fill):
        self.box(x, y, w, h, "", f"rounded=0;html=1;fillColor={fill};strokeColor=none;")
    def grid(self, x, y, rows, cols, cell=9, gap=2, color=lambda r, c: TEAL_D, stroke="none"):
        for r in range(rows):
            for c in range(cols):
                f = color(r, c)
                if f is None: continue
                self.box(x + c * (cell + gap), y + r * (cell + gap), cell, cell, "", f"rounded=0;html=1;fillColor={f};strokeColor={stroke};")
        return (x, y, cols * (cell + gap) - gap, rows * (cell + gap) - gap)
    def brackets(self, x, y, w, h, pad=6, sw=2):
        self.box(x - pad, y - pad, 8, h + 2 * pad, "", f"shape=partialRectangle;right=0;html=1;fillColor=none;strokeColor=#000000;strokeWidth={sw};")
        self.box(x + w + pad - 8, y - pad, 8, h + 2 * pad, "", f"shape=partialRectangle;left=0;html=1;fillColor=none;strokeColor=#000000;strokeWidth={sw};")
    def barrow(self, p0, p1, label="", width=14, color=BLACK, size=13, pts=None):
        """bold black block arrow (his signature)"""
        self.edge(None, None, label, kind="raw", sp=p0, tp=p1, pts=pts)
        c = list(self.cells[-1]); c[5] = (f"shape=flexArrow;html=1;endArrow=block;endWidth={width*0.9};endSize={width*0.32};width={width*0.55};"
                                          f"fillColor={color};strokeColor={color};" + F + f"fontSize={size};fontColor=#000000;labelBackgroundColor=none;"
                                          "edgeStyle=none;"); self.cells[-1] = tuple(c)
    def zline(self, a, ap, b, bp, color=BLACK, sw=2, label="", pts=None, arrow=True, size=11, dashed=False):
        cid = self.wire(a, ap, b, bp, pts=pts, label=label, arrow=arrow)
        c = list(self.cells[-1]); c[5] = c[5].replace("strokeColor=#000000;", "") + (f"strokeColor={color};strokeWidth={sw};" + F + f"fontSize={size};"
              "endArrow=open;endSize=7;" + ("dashed=1;" if dashed else "")) + ("" if arrow else "endArrow=none;")
        self.cells[-1] = tuple(c)
    def pill(self, x, y, w, h, label, size=15):
        return self.zb(x, y, w, h, label, fill=BLACK, size=size, rounded=1, extra="arcSize=50;")
    def chassis(self, x, y, w, h, cpu="CPU", mem="Memory", storage="Storage", bus="System Bus", cache="L1 Cache",
                engine_cells=0, engine_label="", wall=False):
        """his 'computer' motif: double teal frame, notches, comb on the right, CPU / cache / bus / storage / memory blocks"""
        self.box(x, y, w, h, "", f"rounded=0;html=1;fillColor=#ffffff;strokeColor={TEAL};strokeWidth=5;")
        self.box(x + 12, y + 12, w - 24, h * 0.40, "", f"rounded=0;html=1;fillColor=none;strokeColor={TEAL};strokeWidth=3;")
        for nx in (x + w * 0.35, x + w * 0.55):
            self.box(nx, y + 6, w * 0.1, 6, "", f"rounded=0;html=1;fillColor={TEAL};strokeColor=none;")
        for k in range(int(h / 9)):
            self.box(x + w + 2, y + 6 + k * 9, 8, 2, "", f"rounded=0;html=1;fillColor={TEAL};strokeColor=none;")
        CPU = self.zb(x + 30, y + 24, w - 60, h * 0.40 - 22, cpu, size=14)
        self.zb(x + w - 4, y + h * 0.44, 30, 16, "IO", size=10)
        CA = self.zb(x + 12, y + h * 0.44, w - 24, h * 0.075, cache, size=11)
        BU = self.zb(x + 12, y + h * 0.60, w - 24, h * 0.075, bus, size=11)
        for k in range(3):
            self.zt(x + w * 0.62 + k * 16, y + h * 0.52, "↕", 13, w=14, color=TEAL)
        ST = self.zb(x + 12, y + h * 0.72, w * 0.40, h * 0.22, storage, size=12)
        ME = self.zb(x + w * 0.52, y + h * 0.72, w * 0.48 - 12, h * 0.22, mem, size=12, extra="verticalAlign=top;spacingTop=1;")
        for k in range(3):
            self.zt(x + w * 0.70 + k * 16, y + h * 0.665, "↕", 13, w=14, color=TEAL)
        self.zline(ST, "r", ME, "l", color=TEAL, sw=1.5)
        if wall:
            self.zb(x + w * 0.52, y + h * 0.665, 70, 14, "Memory Wall", fill="#c7c7d6", fc=MAROON, size=9, stroke="#8a2050")
        if engine_cells:
            cw = min(12, (w * 0.48 - 70) / engine_cells - 3)
            ex = x + w * 0.52 + 6; ey = y + h * 0.72 + h * 0.22 - 17
            self.zb(ex, ey, 46, 13, engine_label or "NMP", fill="#9a9a9a", size=9)
            for k in range(engine_cells):
                self.box(ex + 52 + k * (cw + 3), ey, cw, 13, "", f"rounded=0;html=1;fillColor={ORANGE};strokeColor=none;")
        return dict(CPU=CPU, CA=CA, BU=BU, ST=ST, ME=ME)

# ---- Day-2 additions: diamond, bit-cell rows, circles, legend chips ----
def _diamond(self, x, y, w, h, label="", fill=MAROON, fc="#ffffff", size=12):
    st = (f"rhombus;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;" + F + f"fontSize={size};fontColor={fc};")
    return P(self.box(x, y, w, h, label, st), x, y, w, h, dict(STD4))
def _bits(self, x, y, bits, cell=18, fills=None, fc="#ffffff", size=11, gap=1):
    """a row of bit cells; fills = list of colours per bit (None -> light grey, black text)"""
    for k, b in enumerate(bits):
        f = (fills[k] if fills else TEAL_D) or "#e6e6e6"
        self.zb(x + k * (cell + gap), y, cell, cell, b, fill=f, fc=(fc if f != "#e6e6e6" else "#555555"), size=size)
    return x + len(bits) * (cell + gap)
def _circ(self, x, y, d, label="", fill=ORANGE, fc="#ffffff", size=14):
    st = (f"ellipse;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=none;" + F + f"fontSize={size};fontColor={fc};fontStyle=1;")
    return P(self.box(x, y, d, d, label, st), x, y, d, d, dict(STD4))
def _chip(self, x, y, fill, text, size=12, w=None):
    self.box(x, y + 3, 14, 14, "", f"rounded=0;html=1;fillColor={fill};strokeColor=none;")
    self.zt(x + 18, y, text, size, w=w or 7 * len(text), align="left")
Z.diamond = _diamond; Z.bits = _bits; Z.circ = _circ; Z.chip = _chip
# html labels: turn "\n" into line breaks
_box0 = Z.box
def _box(self, x, y, w, h, label, style, cid=None):
    return _box0(self, x, y, w, h, label.replace("\n", "<br>") if isinstance(label, str) else label, style, cid)
Z.box = _box
