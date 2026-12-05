"""Gate-level / microarchitecture drawing helpers on top of dio.Diagram.
All shapes are standard draw.io shapes (electrical logic gates, mux2, flexArrow...),
so the .drawio files open and stay editable in draw.io / diagrams.net."""
from dio import Diagram, PAL, box_style, container_style, TEXT, FONT

WIRE = ("edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;" + FONT +
        "fontSize=9;fontColor=#222222;labelBackgroundColor=#ffffff;"
        "endArrow=classicThin;endFill=1;endSize=5;strokeColor=#000000;")
GATE = ("html=1;shape=mxgraph.electrical.logic_gates.logic_gate;fillColor=#ffffff;strokeColor=#000000;"
        "verticalLabelPosition=bottom;verticalAlign=top;" + FONT + "fontSize=9;fontColor=#444444;")

class P:   # a placed part: id + geometry + named ports {name: (fx, fy, dx, dy)}
    def __init__(self, cid, x, y, w, h, ports):
        self.id, self.x, self.y, self.w, self.h, self.ports = cid, x, y, w, h, ports
        self.want = None
    def at(self, port):
        fx, fy, dx, dy = (self.want or self.ports)[port]
        return (self.x + fx * self.w + dx, self.y + fy * self.h + dy)

STD4 = {"l": (0, .5, 0, 0), "r": (1, .5, 0, 0), "t": (.5, 0, 0, 0), "b": (.5, 1, 0, 0)}

class Ckt(Diagram):
    # ---------------- parts ----------------
    def gate(self, x, y, op="and", n=2, w=50, h=34, neg=False, label=""):
        st = GATE + f"operation={op};numInputs={n};" + ("negating=1;negSize=0.15;" if neg else "")
        cid = self.box(x, y, w, h, label, st)
        ports = {"o": (1, .5, 0, 0)}
        for k in range(n): ports[f"i{k}"] = (0, (k + .5) / n, 0, 0)
        return P(cid, x, y, w, h, ports)

    def inv(self, x, y, w=36, h=20, label=""):
        cid = self.box(x, y, w, h, label, "html=1;shape=mxgraph.electrical.logic_gates.buffer2;negating=1;"
                       "fillColor=#ffffff;strokeColor=#000000;verticalLabelPosition=bottom;verticalAlign=top;" + FONT + "fontSize=9;")
        return P(cid, x, y, w, h, {"i0": (0, .5, 0, 0), "o": (1, .5, 0, 0)})

    def mux(self, x, y, sel=1, w=40, h=70, label="", fill="#ffffff"):
        n = 2 ** sel
        cid = self.box(x, y, w, h, label, f"shape=mxgraph.electrical.abstract.mux2;html=1;operation=mux;selectorPins={sel};"
                       f"fillColor={fill};strokeColor=#000000;" + FONT + "fontSize=9;fontColor=#000000;")
        ports = {"o": (1, .5, 0, -5)}
        for c in range(n):
            f = (c + .5) / n; ports[f"i{c}"] = (0, f, 0, 3 - 16 * f)
        for c in range(sel):
            f = (c + .5) / sel; ports[f"s{c}"] = (f, 1, 10 - 20 * f, 0)
        return P(cid, x, y, w, h, ports)

    def tmux(self, x, y, w=34, h=60, label="", fill="#ffffff", size=9):
        """generic trapezoid mux symbol (any width), bus in/out"""
        cid = self.box(x, y, w, h, label, "shape=trapezoid;perimeter=trapezoidPerimeter;direction=south;size=0.2;html=1;"
                       f"whiteSpace=wrap;fillColor={fill};strokeColor=#000000;" + FONT + f"fontSize={size};fontColor=#000000;")
        # direction=south rotates constraints: desired (X, Y) -> constraint (Y, 1 - X)
        want = dict(STD4, i0=(0, .3, 0, 0), i1=(0, .7, 0, 0), s=(.5, .92, 0, 0))
        ports = {k: (v[1], 1 - v[0], 0, 0) for k, v in want.items()}
        p = P(cid, x, y, w, h, ports); p.want = want
        return p

    def reg(self, x, y, w=44, h=40, label="", fill="#f5f5f5", size=9, en=False):
        cid = self.box(x, y, w, h, label, f"rounded=0;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=#000000;"
                       + FONT + f"fontSize={size};fontColor=#000000;verticalAlign=top;spacingTop=-2;")
        tw = min(12, w * .4)
        self.box(x + w / 2 - tw / 2, y + h - 7, tw, 7, "", "triangle;direction=north;html=1;fillColor=none;strokeColor=#000000;strokeWidth=1;")
        return P(cid, x, y, w, h, dict(STD4, l0=(0, .3, 0, 0), l1=(0, .7, 0, 0), r0=(1, .3, 0, 0), r1=(1, .7, 0, 0)))

    def op(self, x, y, sym="+", d=26, fill="#ffffff", size=13):
        cid = self.box(x, y, d, d, sym, f"shape=ellipse;perimeter=ellipsePerimeter;html=1;fillColor={fill};strokeColor=#000000;"
                       + FONT + f"fontSize={size};fontStyle=1;fontColor=#000000;")
        return P(cid, x, y, d, d, dict(STD4))

    def blk(self, x, y, w, h, label, color="white", size=9, bold=False, dashed=False, extra="", rounded=0):
        cid = self.box(x, y, w, h, label, box_style(color, rounded=rounded, bold=bold, size=size, dashed=dashed, extra=extra))
        return P(cid, x, y, w, h, dict(STD4, l0=(0, .25, 0, 0), l1=(0, .75, 0, 0), r0=(1, .25, 0, 0), r1=(1, .75, 0, 0),
                                       t0=(.25, 0, 0, 0), t1=(.75, 0, 0, 0), b0=(.25, 1, 0, 0), b1=(.75, 1, 0, 0)))

    def stack(self, x, y, w, h, label, color="white", n=2, off=5, size=9, bold=False):
        for k in range(n, 0, -1):
            self.box(x + k * off, y - k * off, w, h, "", box_style(color, rounded=0, size=size))
        return self.blk(x, y, w, h, label, color, size, bold)

    def dot(self, x, y, r=3.5):
        cid = self.box(x - r, y - r, 2 * r, 2 * r, "", "shape=ellipse;perimeter=ellipsePerimeter;html=1;fillColor=#000000;strokeColor=#000000;")
        return P(cid, x - r, y - r, 2 * r, 2 * r, {"c": (.5, .5, 0, 0)})

    def lbl(self, x, y, s, size=9, w=None, align="left", color="#000000", bold=False, italic=False, h=14):
        w = w or max(20, 6 * len(s))
        st = (f"text;html=1;align={align};verticalAlign=middle;whiteSpace=wrap;" + FONT +
              f"fontSize={size};fontColor={color};strokeColor=none;fillColor=none;spacing=0;" +
              (f"fontStyle={(1 if bold else 0) + (2 if italic else 0)};"))
        return self.box(x, y, w, h, s, st)

    def panel(self, x, y, w, h, title, color="grey", fill=None, dashed=True, size=11):
        return self.box(x, y, w, h, title, container_style(color, dashed=dashed, size=size, fill=fill))

    # ---------------- wires ----------------
    def wire(self, a, ap, b, bp, pts=None, label="", bus=False, color="#000000", arrow=True, extra="", lpos=None):
        st = WIRE + f"strokeColor={color};strokeWidth={2.2 if bus else 1.2};" + ("" if arrow else "endArrow=none;")
        src = tgt = None; sp = tp = None
        if isinstance(a, P):
            fx, fy, dx, dy = a.ports[ap]; src = a.id
            st += f"exitX={fx};exitY={fy};exitDx={dx};exitDy={dy};exitPerimeter=0;"
        else: sp = a
        if isinstance(b, P):
            fx, fy, dx, dy = b.ports[bp]; tgt = b.id
            st += f"entryX={fx};entryY={fy};entryDx={dx};entryDy={dy};entryPerimeter=0;"
        else: tp = b
        if lpos is not None: st += f"labelPosition=center;"
        cid = self.edge(src, tgt, label, kind="raw", pts=pts, extra="", sp=sp, tp=tp)
        # replace style (Diagram.edge builds a default style); patch last cell
        c = list(self.cells[-1]); c[5] = st + extra; self.cells[-1] = tuple(c)
        return cid

    def fat(self, a, ap, b, bp, label="", color=("#ffe6cc", "#d79b00"), width=14, pts=None, size=10):
        st = (f"shape=flexArrow;html=1;rounded=0;endArrow=block;endWidth=12;endSize=5;width={width};"
              f"fillColor={color[0]};strokeColor={color[1]};" + FONT + f"fontSize={size};fontStyle=1;fontColor=#000000;"
              "labelBackgroundColor=none;edgeStyle=orthogonalEdgeStyle;")
        src = tgt = None; sp = tp = None
        if isinstance(a, P):
            fx, fy, dx, dy = a.ports[ap]; src = a.id; st += f"exitX={fx};exitY={fy};exitDx={dx};exitDy={dy};exitPerimeter=0;"
        else: sp = a
        if isinstance(b, P):
            fx, fy, dx, dy = b.ports[bp]; tgt = b.id; st += f"entryX={fx};entryY={fy};entryDx={dx};entryDy={dy};entryPerimeter=0;"
        else: tp = b
        self.edge(src, tgt, label, kind="raw", pts=pts, sp=sp, tp=tp)
        c = list(self.cells[-1]); c[5] = st; self.cells[-1] = tuple(c)

    def line(self, p0, p1, color="#6c8ebf", dash="12 4 2 4", sw=1.5):
        self.edge(None, None, "", kind="raw", sp=p0, tp=p1)
        c = list(self.cells[-1]); c[5] = (f"endArrow=none;html=1;strokeColor={color};strokeWidth={sw};dashed=1;dashPattern={dash};")
        self.cells[-1] = tuple(c)
