#!/usr/bin/env python3
"""回路図（記号で描いた図）を SVG で描き、Chrome（ヘッドレス）で PNG にする。

    python3 tools/schematic.py

出力：docs/schematic.svg / .png

ピンと部品は SPEC.md §3・§4、docs/perfboard.md と同じ。基板の上の並びではなく、つながりだけを描く。
"""
import math

from perfboard_diagram import C, OUT, ptext, render, svg_doc

W, H = 1600, 1170
INK = "#222"
NET = {"+12V": C["v12"], "+5V": C["v5"], "3V3": C["v33"]}


def wire(*pts):
    d = " ".join(f"{x},{y}" for x, y in pts)
    return f'<polyline points="{d}" fill="none" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>'


def jdot(x, y):  # 線のつながる点
    return f'<circle cx="{x}" cy="{y}" r="4.5" fill="{INK}"/>'


def gnd(x, y):  # GND の記号（上の点 x, y から下へ）
    s = wire((x, y), (x, y + 14))
    for dy, w in ((14, 28), (20, 18), (26, 8)):
        s += f'<line x1="{x - w / 2}" y1="{y + dy}" x2="{x + w / 2}" y2="{y + dy}" stroke="{INK}" stroke-width="2.2"/>'
    return s


def tag(x, y, net, anchor="end"):  # 電源の名札。anchor="end" なら右の端が x
    w = len(net) * 10 + 18
    x0 = x - w if anchor == "end" else x
    return (f'<rect x="{x0}" y="{y - 12}" width="{w}" height="24" rx="5" fill="{NET[net]}"/>'
            + ptext(x0 + w / 2, y + 5, net, 14, "#fff", 700, "middle"))


def res(x0, y, name, value):  # 横向きの抵抗（左の端 x0、長さ 56）
    return (f'<rect x="{x0}" y="{y - 9}" width="56" height="18" fill="#fff" stroke="{INK}" stroke-width="2.2"/>'
            + ptext(x0 + 28, y - 15, f"{name}  {value}", 14, INK, 700, "middle"))


def cap(x, y0):  # 縦向きの電解コンデンサ（上が +）。y0 から y0+45 まで
    return (wire((x, y0), (x, y0 + 20))
            + f'<line x1="{x - 16}" y1="{y0 + 20}" x2="{x + 16}" y2="{y0 + 20}" stroke="{INK}" stroke-width="3"/>'
            + f'<path d="M{x - 16},{y0 + 32} Q{x},{y0 + 22} {x + 16},{y0 + 32}" fill="none" stroke="{INK}" stroke-width="3"/>'
            + wire((x, y0 + 27), (x, y0 + 45))
            + ptext(x + 14, y0 + 14, "+", 14, INK, 700))


def npn(bx, by):  # NPN トランジスタ。ベースの線の左の端 bx, by。コレクタ (bx+46, by-28)、エミッタ (bx+46, by+28)
    s = f'<circle cx="{bx + 34}" cy="{by}" r="30" fill="none" stroke="{INK}" stroke-width="1.6"/>'
    s += wire((bx, by), (bx + 20, by))
    s += f'<line x1="{bx + 20}" y1="{by - 20}" x2="{bx + 20}" y2="{by + 20}" stroke="{INK}" stroke-width="3.2"/>'
    s += wire((bx + 20, by - 9), (bx + 46, by - 24), (bx + 46, by - 28))
    s += wire((bx + 20, by + 9), (bx + 46, by + 24), (bx + 46, by + 28))
    ax, ay = bx + 42, by + 21.7  # エミッタの矢印（外向き）
    a = math.atan2(15, 26)
    p = [(ax + 4 * math.cos(a), ay + 4 * math.sin(a)),
         (ax - 9 * math.cos(a) + 5 * math.sin(a), ay - 9 * math.sin(a) - 5 * math.cos(a)),
         (ax - 9 * math.cos(a) - 5 * math.sin(a), ay - 9 * math.sin(a) + 5 * math.cos(a))]
    s += '<polygon points="' + " ".join(f"{px:.1f},{py:.1f}" for px, py in p) + f'" fill="{INK}"/>'
    s += ptext(bx + 8, by - 8, "B", 12, "#666")
    s += ptext(bx + 54, by - 22, "C", 12, "#666")
    s += ptext(bx + 54, by + 32, "E", 12, "#666")
    return s


def led(x0, y):  # 横向きの LED（左がアノード +）。x0 から x0+50
    s = wire((x0, y), (x0 + 12, y)) + wire((x0 + 36, y), (x0 + 50, y))
    s += f'<polygon points="{x0 + 12},{y - 12} {x0 + 12},{y + 12} {x0 + 36},{y}" fill="#fff" stroke="{INK}" stroke-width="2.2"/>'
    s += f'<line x1="{x0 + 36}" y1="{y - 12}" x2="{x0 + 36}" y2="{y + 12}" stroke="{INK}" stroke-width="3"/>'
    for dx in (18, 28):  # 光の矢印
        x, yy = x0 + dx, y - 15
        s += f'<line x1="{x}" y1="{yy}" x2="{x + 9}" y2="{yy - 11}" stroke="{INK}" stroke-width="1.6"/>'
        s += f'<polygon points="{x + 11},{yy - 14} {x + 4},{yy - 10} {x + 9},{yy - 6}" fill="{INK}"/>'
    s += ptext(x0 + 4, y + 26, "+", 13, "#666", 700, "middle") + ptext(x0 + 46, y + 26, "−", 13, "#666", 700, "middle")
    return s


def switch(x0, y):  # 押しボタン（押すとつながる）。x0 から x0+60
    s = wire((x0, y), (x0 + 8, y)) + wire((x0 + 52, y), (x0 + 60, y))
    s += f'<circle cx="{x0 + 12}" cy="{y}" r="4" fill="#fff" stroke="{INK}" stroke-width="2"/>'
    s += f'<circle cx="{x0 + 48}" cy="{y}" r="4" fill="#fff" stroke="{INK}" stroke-width="2"/>'
    s += wire((x0 + 15, y - 3), (x0 + 50, y - 14))
    s += wire((x0 + 30, y - 9), (x0 + 30, y - 26)) + wire((x0 + 22, y - 26), (x0 + 38, y - 26))
    return s


def box(x, y, w, h, fill="#fff", dash=False):
    d = ' stroke-dasharray="8 6"' if dash else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{INK}" '
            f'stroke-width="{1.6 if dash else 2.2}"{d}/>')


def conn(x, y, rows, name, label_y):  # コネクタ（幅 40）。rows = [(y, 番号), …]
    y0, y1 = min(r for r, _ in rows) - 18, max(r for r, _ in rows) + 18
    s = box(x, y0, 40, y1 - y0, "#f4f1e8")
    for ry, n in rows:
        s += ptext(x + 20, ry + 5, str(n), 13, "#666", 700, "middle")
    return s + ptext(x + 20, label_y, name, 14, INK, 700, "middle")


def note(x, y, s, size=13, fill="#666", anchor="end"):
    return ptext(x, y, s, size, fill, 700, anchor)


b = []
b.append(ptext(40, 52, "回路図", 28, "#111", 700))
b.append(ptext(40, 84, "fanctl（Bambu Lab A1 mini の排気ファン）。点線の中がメイン基板（秋月 AE-D）。"
                       "ピンは XIAO の表記（D1〜D10）。線の交わる所はつながっていない（つながる所は黒い点）", 15, "#555"))

# ---- 電源の箱（降圧ボードと DC ジャック） ----
b.append(box(35, 240, 343, 300, "#fafafa", dash=True))
b.append(ptext(35, 230, "電源の箱（case/dcdc_case.scad）", 15, INK, 700))
b.append(box(50, 405, 60, 80, "#f4f1e8"))
b.append(ptext(80, 440, "DC", 14, INK, 700, "middle") + ptext(80, 460, "ジャック", 12, INK, 700, "middle"))
b.append(note(112, 424, "+", 14, INK, "start") + note(112, 459, "−", 14, INK, "start"))
b.append(ptext(48, 512, "← 12V アダプタ", 13, "#555", 400))
b.append(wire((110, 465), (128, 465)) + gnd(128, 465))
b.append(wire((110, 430), (140, 430), (140, 300), (170, 300)) + jdot(140, 430))
b.append(box(170, 270, 140, 100, "#e8f0fb"))
b.append(ptext(240, 305, "降圧ボード", 15, INK, 700, "middle"))
b.append(ptext(240, 325, "LM2596", 14, INK, 700, "middle"))
b.append(ptext(240, 348, "OUT を 5.0V に", 12, "#c62828", 700, "middle"))
b.append(note(143, 292, "IN+", 11, "#666", "start") + note(224, 388, "IN−", 11, "#666", "start"))
b.append(note(314, 292, "OUT+", 11, "#666", "start") + note(314, 332, "OUT−", 11, "#666", "start"))
b.append(gnd(205, 370))
b.append(wire((310, 300), (360, 300), (360, 330), (420, 330)))
b.append(wire((310, 340), (340, 340), (340, 380), (420, 380)))
b.append(wire((140, 430), (420, 430)))

# ---- メイン基板 ----
b.append(box(400, 120, 985, 830, "none", dash=True))
b.append(ptext(415, 150, "メイン基板（秋月 AE-D）", 17, INK, 700))

# J1 電源
b.append(conn(420, 0, [(330, 1), (380, 2), (430, 3)], "J1（XH 3P）", 302))
b.append(wire((460, 330), (640, 330)) + ptext(560, 322, "+5V", 13, NET["+5V"], 700, "middle"))
b.append(wire((460, 380), (590, 380)) + gnd(590, 380))
b.append(wire((460, 430), (505, 430)) + jdot(490, 430) + tag(505, 430, "+12V", "start"))
b.append(wire((490, 430), (490, 500)) + cap(490, 500) + gnd(490, 545))
b.append(note(518, 534, "C1", 13, "#666", "start") + note(518, 552, "100µF 16V", 13, "#666", "start"))

# XIAO
XL, XR, XT, XB = 640, 820, 300, 890
b.append(box(XL, XT, XR - XL, XB - XT, "#eef6ee"))
b.append(ptext(730, 590, "XIAO", 22, INK, 700, "middle"))
b.append(ptext(730, 616, "ESP32C3", 17, INK, 700, "middle"))
b.append(ptext(730, 646, "D0・D5・D8・D9 は", 12, "#666", 400, "middle"))
b.append(ptext(730, 662, "つながない", 12, "#666", 400, "middle"))
for name, y in (("5V", 330), ("3V3", 480)):
    b.append(note(XL + 8, y + 5, name, 14, INK, "start"))
for name, y in (("D10", 330), ("D7", 420), ("D6", 520), ("D4", 600), ("D3", 720), ("D2", 750), ("D1", 830)):
    b.append(note(XR - 8, y + 5, name, 14, INK))
b.append(note(730, XB - 10, "GND", 14, INK, "middle"))
b.append(gnd(730, XB))
b.append(wire((XL, 480), (605, 480)) + tag(605, 480, "3V3"))

# ファン：PWM（R1・Q1）と TACH（R2）
b.append(wire((XR, 330), (860, 330)) + res(860, 330, "R1", "4.7kΩ") + wire((916, 330), (990, 330)))
b.append(npn(990, 330))
b.append(ptext(1086, 326, "Q1", 15, INK, 700) + ptext(1086, 346, "2SC2120Y", 13, INK, 400))
b.append(wire((1036, 302), (1036, 180), (1300, 180)) + note(1292, 172, "PWM", 13))
b.append(gnd(1036, 358))
b.append(wire((XR, 420), (1180, 420), (1180, 220), (1300, 220)) + jdot(1180, 420) + note(1292, 212, "TACH", 13))
b.append(wire((1180, 420), (1198, 420)) + res(1198, 420, "R2", "4.7kΩ") + wire((1254, 420), (1270, 420)))
b.append(tag(1270, 420, "3V3", "start"))
b.append(wire((1300, 260), (1255, 260)) + tag(1255, 260, "+12V"))
b.append(wire((1300, 300), (1270, 300)) + gnd(1270, 300))
b.append(conn(1300, 0, [(180, 4), (220, 3), (260, 2), (300, 1)], "", 150))
b.append(note(1340, 150, "J2（ピンヘッダ 4P）", 14, INK))

# ボタン（SW1 の中の LED とスイッチ）
b.append(box(962, 488, 88, 137, "none", dash=True))
b.append(ptext(1006, 478, "SW1（LED 付きボタン LS601-CR）", 14, INK, 700, "middle"))
b.append(wire((XR, 520), (870, 520)) + res(870, 520, "R3", "330Ω") + wire((926, 520), (980, 520)))
b.append(led(980, 520) + wire((1030, 520), (1070, 520)) + gnd(1070, 520))
b.append(wire((XR, 600), (975, 600)) + switch(975, 600) + wire((1035, 600), (1070, 600)) + gnd(1070, 600))

# LCD のコネクタ
b.append(wire((1100, 660), (1000, 660)) + gnd(1000, 660))
b.append(wire((1100, 690), (1085, 690)) + tag(1085, 690, "3V3"))
b.append(wire((XR, 720), (1100, 720)) + note(1092, 712, "SCL", 12))
b.append(wire((XR, 750), (1100, 750)) + note(1092, 742, "SDA", 12))
b.append(wire((1100, 780), (1085, 780)) + tag(1085, 780, "3V3"))
b.append(wire((XR, 830), (1100, 830)) + note(1092, 822, "DC", 12))
b.append(wire((1100, 860), (1085, 860)) + tag(1085, 860, "3V3"))
b.append(conn(1100, 0, [(660, 1), (690, 2), (720, 3), (750, 4), (780, 5)], "", 632))
b.append(note(1150, 646, "J3a（XH 5P）", 14, INK, "start"))
b.append(conn(1100, 0, [(830, 1), (860, 2)], "J3b（XH 2P）", 910))

# ---- 基板の外：ファンと LCD（ケーブルでつなぐ） ----
b.append(ptext(1500, 150, "ファン", 16, INK, 700, "middle"))
b.append(box(1420, 162, 160, 156, "#f3eefb"))
for y, s in ((180, "4  PWM"), (220, "3  TACH"), (260, "2  +12V"), (300, "1  GND")):
    b.append(f'<line x1="1340" y1="{y}" x2="1420" y2="{y}" stroke="#777" stroke-width="2"/>')
    b.append(ptext(1432, y + 5, s, 14, INK, 700))
b.append(ptext(1500, 340, "ARCTIC P12 Pro PST", 13, "#555", 400, "middle"))
b.append(ptext(1500, 358, "4 ピン PWM・12V 0.33A", 13, "#555", 400, "middle"))

b.append(ptext(1500, 632, "LCD（なくても動く）", 16, INK, 700, "middle"))
b.append(box(1420, 642, 160, 236, "#f3eefb"))
for y, s in ((660, "GND"), (690, "VCC"), (720, "SCL"), (750, "SDA"), (780, "RES"), (830, "DC"), (860, "BLK")):
    b.append(f'<line x1="1140" y1="{y}" x2="1420" y2="{y}" stroke="#777" stroke-width="2"/>')
    b.append(ptext(1432, y + 5, s, 14, INK, 700))
b.append(ptext(1500, 900, "1.3 インチ ST7789", 13, "#555", 400, "middle"))
b.append(ptext(1500, 918, "240×240・CS なし", 13, "#555", 400, "middle"))

# ---- 注意 ----
NOTES = [
    "Q1 がオンになるとファンの PWM が LOW になる（信号が反対になる）。ファームで反対にして出している",
    "R2（TACH の引き上げ）は必ず 3V3 へ。5V や 12V につなぐと XIAO が壊れる",
    "降圧ボード（LM2596）は、基板につなぐ前に OUT を 5.0V に合わせる（買ったときは決まっていない）",
    "USB で書き込むときは J1 を抜く（XIAO の 5V と USB を同時につながない）",
    "J2 は向きの目印のないピンヘッダ。ファンの 1 番（GND）を左に挿す",
    "SW1 のスイッチは対角の 2 本だけ使う。LED は長い足が +",
]
b.append(ptext(40, 990, "気をつけること", 18, "#111", 700))
for i, s in enumerate(NOTES):
    b.append(ptext(56, 1022 + i * 25, "・" + s, 15, "#222"))

render(OUT / "schematic", svg_doc(W, H, "".join(b)), W, H)
