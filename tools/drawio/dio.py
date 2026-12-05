"""Tiny helper to build draw.io (mxGraph) diagrams programmatically.

Every diagram is saved as an editable .drawio file (uncompressed XML), using
draw.io's standard palette so it looks like a normal draw.io figure.
"""
from xml.sax.saxutils import escape

FONT = "fontFamily=Helvetica;"

# draw.io default palette (fill, stroke)
PAL = {
    "blue":   ("#dae8fc", "#6c8ebf"),   # control / processor
    "green":  ("#d5e8d4", "#82b366"),   # compute datapath
    "orange": ("#ffe6cc", "#d79b00"),   # off-chip / memory controller
    "yellow": ("#fff2cc", "#d6b656"),   # on-chip storage / buffers
    "red":    ("#f8cecc", "#b85450"),   # proposed contribution
    "purple": ("#e1d5e7", "#9673a6"),   # interconnect / IO
    "grey":   ("#f5f5f5", "#666666"),   # neutral
    "white":  ("#ffffff", "#000000"),
    "dark":   ("#333333", "#000000"),
}


def box_style(color="white", rounded=1, bold=False, size=11, dashed=False,
              sw=1, valign="middle", align="center", extra=""):
    f, s = PAL[color]
    st = (f"rounded={rounded};whiteSpace=wrap;html=1;fillColor={f};strokeColor={s};"
          f"{FONT}fontSize={size};verticalAlign={valign};align={align};strokeWidth={sw};arcSize=8;fontColor=#000000;")
    if bold:
        st += "fontStyle=1;"
    if dashed:
        st += "dashed=1;"
    return st + extra


def container_style(color="grey", dashed=True, size=12, fill=None):
    f, s = PAL[color]
    if fill is not None:
        f = fill
    st = (f"rounded=1;whiteSpace=wrap;html=1;fillColor={f};strokeColor={s};{FONT}"
          f"fontSize={size};verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;"
          f"fontStyle=1;arcSize=3;strokeWidth=1.5;fontColor=#333333;")
    if dashed:
        st += "dashed=1;dashPattern=6 3;"
    return st


def edge_style(kind="data", extra=""):
    base = (f"edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;{FONT}fontSize=10;"
            "endArrow=block;endFill=1;labelBackgroundColor=#ffffff;fontColor=#222222;")
    if kind == "data":
        st = base + "strokeWidth=1.5;strokeColor=#000000;"
    elif kind == "ctrl":
        st = base + "strokeWidth=1.2;strokeColor=#6c8ebf;dashed=1;"
    elif kind == "stream":      # compact bit-plane stream (the important one)
        st = base + "strokeWidth=3.5;strokeColor=#d79b00;"
    elif kind == "bus":         # the DRAM bus (bottleneck)
        st = base + "strokeWidth=5;strokeColor=#b85450;"
    elif kind == "result":
        st = base + "strokeWidth=2;strokeColor=#82b366;"
    elif kind == "plain":
        st = base + "strokeWidth=1;strokeColor=#666666;endArrow=none;"
    else:
        st = base
    return st + extra


TEXT = (f"text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;{FONT}"
        "fontSize=11;strokeColor=none;fillColor=none;fontColor=#000000;")


class Diagram:
    def __init__(self, name, width, height):
        self.name = name
        self.w, self.h = width, height
        self.cells = []
        self._n = 0

    def _id(self, prefix):
        self._n += 1
        return f"{prefix}{self._n}"

    def box(self, x, y, w, h, label, style, cid=None):
        cid = cid or self._id("v")
        self.cells.append(("v", cid, x, y, w, h, label, style))
        return cid

    def text(self, x, y, w, h, label, size=11, align="left", extra=""):
        st = TEXT.replace("fontSize=11", f"fontSize={size}").replace("align=left", f"align={align}") + extra
        return self.box(x, y, w, h, label, st)

    def edge(self, src, tgt, label="", kind="data", pts=None, exit=None, entry=None,
             extra="", sp=None, tp=None):
        cid = self._id("e")
        st = edge_style(kind, extra)
        if exit:
            st += f"exitX={exit[0]};exitY={exit[1]};exitDx=0;exitDy=0;"
        if entry:
            st += f"entryX={entry[0]};entryY={entry[1]};entryDx=0;entryDy=0;"
        self.cells.append(("e", cid, src, tgt, label, st, pts or [], sp, tp))
        return cid

    def xml(self):
        out = ['<mxfile host="app.diagrams.net" type="device">',
               f'<diagram id="{self.name}" name="{escape(self.name)}">',
               f'<mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" guides="1" '
               f'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
               f'pageWidth="{self.w}" pageHeight="{self.h}" math="0" shadow="0" background="#ffffff">',
               '<root>', '<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
        q = {'"': "&quot;"}
        for c in self.cells:
            if c[0] == "v":
                _, cid, x, y, w, h, label, style = c
                out.append(f'<mxCell id="{cid}" value="{escape(label, q)}" style="{escape(style, q)}" '
                           f'vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" '
                           f'height="{h}" as="geometry"/></mxCell>')
            else:
                _, cid, src, tgt, label, style, pts, sp, tp = c
                attrs = f'id="{cid}" value="{escape(label, q)}" style="{escape(style, q)}" edge="1" parent="1"'
                if src:
                    attrs += f' source="{src}"'
                if tgt:
                    attrs += f' target="{tgt}"'
                geo = '<mxGeometry relative="1" as="geometry">'
                if sp:
                    geo += f'<mxPoint x="{sp[0]}" y="{sp[1]}" as="sourcePoint"/>'
                if tp:
                    geo += f'<mxPoint x="{tp[0]}" y="{tp[1]}" as="targetPoint"/>'
                if pts:
                    geo += '<Array as="points">' + "".join(
                        f'<mxPoint x="{px}" y="{py}"/>' for px, py in pts) + '</Array>'
                geo += '</mxGeometry>'
                out.append(f'<mxCell {attrs}>{geo}</mxCell>')
        out += ['</root>', '</mxGraphModel>', '</diagram>', '</mxfile>']
        return "\n".join(out)

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.xml())
