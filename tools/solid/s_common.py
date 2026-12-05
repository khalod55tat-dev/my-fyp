import sys; sys.path.insert(0, "/home/claude/day1/tools")
from zstyle import *
OUT = "/home/claude/solid/drawio/"
SKIPC, LOC, HIC = "#d9d9d9", ORANGE, CRIMSON     # tier colours: skip / lo (4-b) / hi (8-b)
def title(d, x, y, s, w, size=16):
    d.zt(x, y, s, size, w=w, bold=True)
def legend(d, x, y, items, size=12, step=None):
    cx = x
    for fill, text in items:
        w = 7.0 * len(text) + 24
        d.chip(cx, y, fill, text, size=size, w=w - 18)
        cx += (step or w + 14)
