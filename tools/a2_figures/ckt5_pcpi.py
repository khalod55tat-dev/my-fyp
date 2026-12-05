from ckt import Ckt
d = Ckt("Ckt5_PCPI_Custom_Instructions_and_BW_Monitor", 1560, 700)
PUR = "#9673a6"; RED = "#b85450"
d.lbl(20, 8, "Ckt-5 · RISC-V integration: PCPI custom-instruction decoder + bandwidth / UBR monitor  (the CPU is the control plane; weights never pass through it)", 13, w=1500, bold=True, h=20)
# ========== (a) encoding ==========
d.panel(20, 40, 880, 160, "(a) Four custom-0 instructions (R-type, opcode 0001011)", "purple", fill="#f8f3fa")
d.box(40, 70, 840, 120,
      "<table border='1' cellpadding='3' style='font-size:10px;border-collapse:collapse;width:100%'>"
      "<tr style='background:#e1d5e7'><th>31…25<br>funct7</th><th>24…20<br>rs2</th><th>19…15<br>rs1</th><th>14…12<br>funct3</th><th>11…7<br>rd</th><th>6…0<br>opcode</th><th>mnemonic</th><th>action</th></tr>"
      "<tr><td>0</td><td>reg#</td><td>value</td><td>000</td><td>x0</td><td>0001011</td><td><b>bs.cfg</b></td><td>CSR[rs2] ← rs1 (base, d_in, d_out, N4, N24, Θ, mode)</td></tr>"
      "<tr><td>0</td><td>—</td><td>mat id</td><td>001</td><td>x0</td><td>0001011</td><td><b>bs.run</b></td><td>start one GEMV (front-end + replay)</td></tr>"
      "<tr><td>0</td><td>—</td><td>—</td><td>010</td><td>rd</td><td>0001011</td><td><b>bs.wait</b></td><td>stall the core until done; rd ← status</td></tr>"
      "<tr><td>0</td><td>—</td><td>ctr#</td><td>011</td><td>rd</td><td>0001011</td><td><b>bs.stat</b></td><td>rd ← monitor counter[rs1]</td></tr></table>",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=none;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=0;")
# ========== (b) decoder ==========
d.panel(20, 215, 880, 470, "(b) PCPI decoder  (PicoRV32 co-processor port, ENABLE_PCPI = 1)", "purple", fill="#f8f3fa")
OPC = d.blk(60, 260, 120, 40, "insn[6:0] = 0001011 ?", "white", 9, bold=True)
d.lbl(30, 240, "pcpi_insn", 9, bold=True, w=60)
d.wire((40, 280), None, OPC, "l", bus=True)
AH = d.gate(220, 255, "and", 2, 50, 34, label="hit")
d.lbl(150, 312, "pcpi_valid", 9, w=60)
d.wire(OPC, "r", AH, "i0", pts=[(200, 280), (200, 263.5)])
d.wire((205, 322), None, AH, "i1", pts=[(205, 280.5)])
DEC = d.blk(100, 380, 70, 120, "DEC<br>2 → 4<br>(funct3)", "white", 9)
d.lbl(26, 412, "insn[13:12]<br>(insn[14] = 0)", 8, w=70, h=24)
d.wire((40, 450), None, DEC, "l", bus=True)
JH = d.dot(300, 272)
d.wire(AH, "o", JH, "c", arrow=False)
names = ["cfg", "run", "wait", "stat"]
G = {}
for k, n in enumerate(names):
    y = 380 + 15 + k * 30
    g = d.gate(320, y - 8.5 - 4, "and", 2, 46, 25, label="")
    d.wire(DEC, "r", g, "i1", pts=[(250, y + 2), (250, g.at("i1")[1])] if False else None, extra="") if False else None
    jh = d.dot(300, g.at("i0")[1]); d.wire(jh, "c", g, "i0")
    G[n] = g
d.wire(JH, "c", (300, G["stat"].at("i0")[1]), None, arrow=False)
for k, n in enumerate(names):
    yo = 380 + 120 * (k + .5) / 4
    d.wire((170, yo), None, G[n], "i1", pts=[(230 + 8 * k, yo), (230 + 8 * k, G[n].at("i1")[1])])
    d.lbl(369, G[n].at("o")[1] - 15, n, 9, bold=True, w=30)
# outputs
CSR = d.blk(470, 245, 150, 60, "<b>CSR file</b><br>we = cfg, addr = rs2[3:0], data = rs1", "purple", 9)
d.wire(G["cfg"], "o", CSR, "b", pts=[(440, G["cfg"].at("o")[1]), (440, 330), (545, 330)], label="we")
ST = d.blk(660, 245, 120, 60, "<b>start pulse</b><br>→ engine FSM", "purple", 9)
d.wire(G["run"], "o", ST, "b", pts=[(455, G["run"].at("o")[1]), (455, 340), (720, 340)])
AW = d.gate(520, 470, "and", 2, 46, 30, label="pcpi_wait")
JW = d.dot(470, G["wait"].at("o")[1])
d.wire(G["wait"], "o", JW, "c", arrow=False)
d.wire(JW, "c", AW, "i0", pts=[(470, 477.5)])
d.lbl(440, 505, "busy", 9, w=30)
JB = d.dot(490, 515)
d.wire((470, 515), None, JB, "c", arrow=False)
d.wire(JB, "c", AW, "i1", pts=[(490, 492.5)])
INV = d.inv(520, 545, 32, 18)
d.wire(JB, "c", INV, "i0", pts=[(490, 554)])
AR = d.gate(600, 540, "and", 2, 46, 30)
d.wire(JW, "c", AR, "i0", pts=[(470, 440), (585, 440), (585, 547.5)])
d.wire(INV, "o", AR, "i1", pts=[(575, 554), (575, 562.5)])
OR4 = d.gate(700, 400, "or", 4, 54, 60, label="pcpi_ready")
d.wire(G["cfg"], "o", OR4, "i0", pts=[(430, G["cfg"].at("o")[1]), (430, 375), (680, 375), (680, OR4.at("i0")[1])])
d.wire(G["run"], "o", OR4, "i1", pts=[(450, G["run"].at("o")[1]), (450, 385), (672, 385), (672, OR4.at("i1")[1])])
JS = d.dot(500, G["stat"].at("o")[1])
d.wire(G["stat"], "o", JS, "c", arrow=False)
d.wire(JS, "c", OR4, "i2", pts=[(500, 400), (664, 400), (664, OR4.at("i2")[1])])
d.wire(AR, "o", OR4, "i3", pts=[(660, 555), (660, OR4.at("i3")[1])])
OR2 = d.gate(700, 590, "or", 2, 46, 30, label="pcpi_wr")
d.wire(JW, "c", OR2, "i0", pts=[(470, 597.5)])
d.wire(JS, "c", OR2, "i1", pts=[(500, 612.5)])
d.wire(OR4, "o", (880, 430), None, color=PUR)
d.wire(AW, "o", (880, 485), None, color=PUR)
d.wire(OR2, "o", (880, 605), None, color=PUR)
d.lbl(560, 640, "PicoRV32 traps unless pcpi_wait or pcpi_ready rises within 16 cycles — bs.wait raises pcpi_wait at once.", 8, w=330, h=26, color="#555555")

# ========== (c) monitor ==========
d.panel(920, 40, 620, 645, "(c) Bandwidth / UBR monitor  (read with bs.stat)", "purple", fill="#f8f3fa")
ev = [("BEATS_TOTAL", "valid", "every beat from MIG"),
      ("BEATS_PLANNED", "valid ∧ planned", "beats the budget asked for"),
      ("BEATS_PROMOTED", "valid ∧ promo", "gap-fill beats put to use"),
      ("BURSTS", "arvalid ∧ arready", "AXI read bursts issued"),
      ("CYC_BUSY", "busy", "engine cycles"),
      ("CYC_STALL", "busy ∧ ¬valid", "waiting on DRAM")]
for k, (n, e, why) in enumerate(ev):
    y = 80 + k * 62
    d.lbl(935, y + 8, e, 9, w=110, align="right")
    g = d.gate(1055, y + 4, "and", 2, 40, 26)
    d.wire((1048, y + 10.5), None, g, "i0", arrow=False)
    d.lbl(1000, y + 24, "en_mon", 7, w=40, color="#777777", align="right")
    d.wire((1048, y + 23.5), None, g, "i1", arrow=False)
    c = d.reg(1130, y, 110, 36, f"<b>{n}</b><br>32-b ctr", fill="#e1d5e7", size=8)
    d.wire(g, "o", c, "l", label="+1")
    d.lbl(1132, y + 38, why, 8, w=200, color="#555555")
    d.wire(c, "r", (1385, y + 18), None, bus=True, arrow=False)
    d.wire((1385, y + 18), None, (1400, y + 18), None, bus=True, arrow=True)
MXS = d.tmux(1400, 80, 40, 360, "8:1", size=10)
d.wire((1420, 470), None, MXS, "s")
d.lbl(1395, 472, "rs1 (ctr#)", 9, w=60)
d.wire(MXS, "r", (1530, 260), None, bus=True, color=PUR, label="pcpi_rd")
d.box(935, 500, 590, 175,
      "<b>The three bandwidth numbers, measured in hardware</b><br>"
      "• Peak: DDR3 spec (1.6 GB/s on A7-Lite, to be confirmed by a STREAM-style test)<br>"
      "• Achieved = 16 B · BEATS_TOTAL / (CYC_BUSY · t_clk)<br>"
      "• Useful = 16 B · (BEATS_PLANNED + BEATS_PROMOTED) / (CYC_BUSY · t_clk)<br>"
      "UBR = useful / achieved (= 100 % with promotion; = PLANNED / TOTAL without).<br>"
      "b_eff = 2 · (BEATS_PLANNED / 16) / (d_in · tiles);  bursts and stalls validate the Θ choice.<br>"
      "<i>Same counters on FPGA and in RTL simulation, so the numbers in the thesis come from one source.</i>",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=8;")
d.save("../drawio/Ckt5_PCPI_Custom_Instructions_and_BW_Monitor.drawio")
