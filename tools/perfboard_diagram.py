#!/usr/bin/env python3
"""ユニバーサル基板（秋月 AE-D）の配置図と配線図を SVG で描き、Chrome（ヘッドレス）で PNG にする。

    python3 tools/perfboard_diagram.py

出力（docs/）
    perfboard_parts.svg / .png   部品面（上から見た図）。部品の置き場所と向き
    perfboard_wiring.svg / .png  はんだ面（裏返した図。左右が反対になる）。線のつなぎ方

はんだ付けの進み具合（付け終わった線に ✗）
    python3 tools/perfboard_diagram.py --done D10,PWM
    → perfboard_progress.svg / .png だけを出す。名前は線の色の表（LEGEND）のもの

座標は「穴いくつ分」。部品面から見て左から 1〜14 列、上から 1〜17 行。
配置を変えるときは「部品」と「配線」の節の座標を書き換え、
先に python3 tools/perfboard_check.py で重なり・ショート・つなぎ忘れを確かめる。
"""
import math
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

P = 40  # 穴の間隔（px）
FONT = "'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP',sans-serif"

# ---- 基板（AE-D：36.0×47.0mm、2.54mm ピッチで 14列×17行） ----
COLS, ROWS = 14, 17
MM = 1 / 2.54
EDGE = (1 - (36.0 - 33.02) / 2 * MM, 1 - (47.0 - 40.64) / 2 * MM,
        COLS + (36.0 - 33.02) / 2 * MM, ROWS + (47.0 - 40.64) / 2 * MM)  # x0, y0, x1, y1
MOUNT = [(7.5, 1), (7.5, 17)]  # 取付穴 Φ3.2（7・8列の間）。その分の穴はない
NO_HOLE = {(7, 1), (8, 1), (7, 17), (8, 17)}

C = dict(
    gnd="#262626", v33="#d62828", v12="#f08c00", v5="#c2185b", d1="#f2c200", pwm="#1e7be0",
    tach="#2e9d4a", scl="#8e44ad", sda="#3f51b5", dc="#00897b",
    sw="#8d6e63", led="#e91e63",
)

side = "top"  # 描いている面。"top"＝部品面、"bottom"＝はんだ面（左右反転）
DONE = set()  # 付け終わった線（LEGEND の名前）。--done で渡す。進み具合の図だけで使う


def X(x):
    return x if side == "top" else COLS + 1 - x


def dark(c, k=0.62):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * k), int(g * k), int(b * k))


def text_w(s, size):
    return sum(size if ord(ch) > 0x2000 else size * 0.62 for ch in s)


# ---- 描画の部品（x は部品面の座標で渡す。はんだ面では X() が左右を入れ替える） ----
def R(x, y, w, hh, fill, stroke="none", sw=0.05, rx=0.0, extra=""):
    x0 = min(X(x), X(x + w))
    return (f'<rect x="{x0 * P:.1f}" y="{y * P:.1f}" width="{w * P:.1f}" height="{hh * P:.1f}" '
            f'rx="{rx * P:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw * P:.1f}"{extra}/>')


def T(x, y, s, size=0.4, fill="#222", weight=400, anchor="middle"):
    if side == "bottom":
        anchor = {"start": "end", "end": "start"}.get(anchor, anchor)
    return (f'<text x="{X(x) * P:.1f}" y="{y * P:.1f}" font-size="{size * P:.1f}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}" dominant-baseline="central">{escape(s)}</text>')


def dot(x, y, r, fill, stroke="#222", sw=0.05, extra=""):
    return (f'<circle cx="{X(x) * P:.1f}" cy="{y * P:.1f}" r="{r * P:.1f}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw * P:.1f}"{extra}/>')


def line(pts, color, width, extra=""):
    d = "M" + " L".join(f"{X(x) * P:.1f},{y * P:.1f}" for x, y in pts)
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width * P:.1f}" '
            f'stroke-linecap="round" stroke-linejoin="round"{extra}/>')


def tag(x, y, s, size=0.3, fill="#ffffff", ink="#111", stroke="#333"):
    w = text_w(s, size) + 0.2
    return (R(x - w / 2, y - 0.2, w, 0.4, fill, stroke, 0.03, 0.08)
            + T(x, y + 0.01, s, size, ink, 700))


# ---- 基板本体 ----
def board(used=()):
    x0, y0, x1, y1 = EDGE
    s = [R(x0, y0, x1 - x0, y1 - y0, "#e9e3c4", "#a89c6a", 0.06, 0.15)]
    for c in range(1, COLS + 1):
        s.append(T(c, y0 - 0.45, str(c), 0.3, "#9a9070"))
        s.append(T(c, y1 + 0.45, str(c), 0.3, "#9a9070"))
    for r in range(1, ROWS + 1):
        s.append(T(x0 - (1.45 if side == "top" else 0.45), r, str(r), 0.3, "#9a9070"))  # 部品面は XIAO が左の端から出るので外へ
        s.append(T(x1 + 0.45, r, str(r), 0.3, "#9a9070"))
    for c in range(1, COLS + 1):
        for r in range(1, ROWS + 1):
            if (c, r) in NO_HOLE:
                continue
            on = (c, r) in used
            s.append(dot(c, r, 0.3, "#e0ad55" if on else "#e6cf9c", "#b8862f" if on else "#cdb27a", 0.04))
            s.append(dot(c, r, 0.13, "#5b5240", "none", 0))
    for mx, my in MOUNT:
        s.append(dot(mx, my, 1.08, "none", "#9a9070", 0.04, ' stroke-dasharray="4,3"'))
        s.append(dot(mx, my, 0.63, "#ffffff", "#8a8060", 0.06))
        s.append(T(mx, my, "Φ3.2", 0.26, "#8a8060"))
    return "".join(s)


# ---- 部品の形（部品面に描く） ----
def pin_dots(pins, fill="#f2c94c"):
    return "".join(dot(c, r, 0.17, fill, "#8a6d12", 0.04) for _, (c, r) in pins)


def socket(pins):
    """ピンソケット 1列（XIAO 用）"""
    cs = [c for _, (c, _) in pins]
    r = pins[0][1][1]
    return R(min(cs) - 0.48, r - 0.48, max(cs) - min(cs) + 0.96, 0.96, "#3a3a3a", "#111", 0.04, 0.08) + \
        "".join(R(c - 0.16, r - 0.16, 0.32, 0.32, "#111") for c in cs)


def xiao_outline(top, bot):
    """XIAO の外形（ソケットに挿したときの位置。USB は左）"""
    c0, c1 = top[0][1][0], top[-1][1][0]
    r0, r1 = top[0][1][1], bot[0][1][1]
    w, hh = 21.0 * MM, 17.8 * MM
    cx, cy = (c0 + c1) / 2, (r0 + r1) / 2
    return (R(cx - w / 2, cy - hh / 2, w, hh, "#2f7d32", "#1f5a22", 0.05, 0.3, ' fill-opacity="0.18"')
            + R(cx - w / 2 - 0.5, cy - 0.6, 1.25, 1.2, "#cfcfcf", "#777", 0.04, 0.15, ' fill-opacity="0.85"')
            + T(cx - w / 2 + 0.1, cy, "USB", 0.3, "#333", 700))


def xh(pins, back, name):
    """JST-XH（トップ型）。back＝ハウジングの背中の向き（'u','d','l','r'）。1番ピンに▲"""
    cs = [c for _, (c, _) in pins]
    rs = [r for _, (_, r) in pins]
    e = 0.96  # 端のピンからハウジングの端まで
    if back in "ud":
        x0, x1 = min(cs) - e, max(cs) + e
        y0, y1 = (min(rs) - 0.93, min(rs) + 1.34) if back == "u" else (min(rs) - 1.34, min(rs) + 0.93)
    else:
        y0, y1 = min(rs) - e, max(rs) + e
        x0, x1 = (min(cs) - 0.93, min(cs) + 1.34) if back == "l" else (min(cs) - 1.34, min(cs) + 0.93)
    s = [R(x0, y0, x1 - x0, y1 - y0, "#f3efe2", "#8c8470", 0.05, 0.08)]
    # ツメ（背中と反対側）の目印
    if back in "ud":
        ly = y1 - 0.12 if back == "u" else y0 + 0.12
        s.append(line([(x0 + 0.4, ly), (x1 - 0.4, ly)], "#b9b09a", 0.08))
    else:
        lx = x1 - 0.12 if back == "l" else x0 + 0.12
        s.append(line([(lx, y0 + 0.4), (lx, y1 - 0.4)], "#b9b09a", 0.08))
    s.append(pin_dots(pins))
    for n, (pc, pr) in pins:  # ピン名（ハウジングのツメ側に小さく）
        if back in "ud":
            s.append(T(pc, pr + (-0.42 if back == "u" else 0.42), n.lstrip("+"), 0.17, "#6b6250", 700))  # ▲ と反対側
        else:
            s.append(T(pc + (0.62 if back == "l" else -0.62), pr, n.lstrip("+"), 0.17, "#6b6250", 700))
    c, r = pins[0][1]
    below = back == "u" or (back in "lr" and r == max(rs))  # 1 番ピンが下の端なら ▲ も下に
    s.append(f'<path d="M{X(c) * P:.1f},{(r - 0.5) * P:.1f} l{-0.13 * P:.1f},{-0.2 * P:.1f} h{0.26 * P:.1f} Z" fill="#c0392b"/>'
             if not below else
             f'<path d="M{X(c) * P:.1f},{(r + 0.5) * P:.1f} l{-0.13 * P:.1f},{0.2 * P:.1f} h{0.26 * P:.1f} Z" fill="#c0392b"/>')
    return "".join(s)


def header(pins):
    """ピンヘッダ（オス）1列"""
    cs = [c for _, (c, _) in pins]
    rs = [r for _, (_, r) in pins]
    return (R(min(cs) - 0.48, min(rs) - 0.48, max(cs) - min(cs) + 0.96, max(rs) - min(rs) + 0.96,
              "#2b2b2b", "#000", 0.04, 0.06)
            + "".join(R(c - 0.12, r - 0.12, 0.24, 0.24, "#d9b44a") for _, (c, r) in pins))


def resistor(a, b, bands=("#f2c200", "#7b3fa0", "#d32f2f", "#c9a227")):
    (x1, y1), (x2, y2) = a, b
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    s = [line([a, b], "#9a9a9a", 0.08), dot(*a, 0.12, "#bdbdbd", "#666", 0.04), dot(*b, 0.12, "#bdbdbd", "#666", 0.04)]
    if x1 == x2:
        s.append(R(mx - 0.3, my - 1.0, 0.6, 2.0, "#e9cfa4", "#9c7c4f", 0.05, 0.28))
        s += [R(mx - 0.3, my - 0.68 + i * 0.4 + (0.12 if i == 3 else 0), 0.6, 0.15, c) for i, c in enumerate(bands)]
    else:
        s.append(R(mx - 1.0, my - 0.3, 2.0, 0.6, "#e9cfa4", "#9c7c4f", 0.05, 0.28))
        s += [R(mx - 0.68 + i * 0.4 + (0.12 if i == 3 else 0), my - 0.3, 0.15, 0.6, c) for i, c in enumerate(bands)]
    return "".join(s)


def button(pins):
    """LED 付きボタン LS601（上から見た図）。足はどれも体の下からまっすぐ穴へ入る"""
    sw = [p for n, p, _ in pins if not n.startswith("LED")]
    cx = sum(c for c, _ in sw) / 4
    cy = sum(r for _, r in sw) / 4
    b = 6.0 * MM / 2
    s = [R(cx - b, cy - b, 2 * b, 2 * b, "#2b2b2b", "#000", 0.05, 0.14, ' fill-opacity="0.9"')]
    s.append(dot(cx, cy, 0.78, "#e04848", "#8a1c1c", 0.05, ' fill-opacity="0.9"'))
    for n, (c, r), _ in pins:
        if n.startswith("LED"):
            s.append(dot(c, r, 0.12, "#bdbdbd", "#666", 0.04))
            s.append(T(c - 0.4, r, "+" if n == "LED+" else "−", 0.36, "#fff", 700))
        else:
            s.append(R(c - 0.13, r - 0.13, 0.26, 0.26, "#d9d9d9" if n == "SW" else "#8a8a8a", "#555", 0.03))
    return "".join(s)


def to92(pins, flat):
    """TO-92（足は縦一列）。flat＝平らな面の向き 'l' / 'r'"""
    c = pins[0][1][0]
    r0, r1 = pins[0][1][1], pins[-1][1][1]
    fx = c + (0.45 if flat == "r" else -0.45)
    bx = c + (-0.75 if flat == "r" else 0.75)
    sweep = 1 if (flat == "r") == (side == "top") else 0
    s = [f'<path d="M{X(fx) * P:.1f},{(r0 - 0.55) * P:.1f} L{X(fx) * P:.1f},{(r1 + 0.55) * P:.1f} '
         f'A{abs(fx - bx) * P:.1f},{(r1 - r0 + 1.1) / 2 * P:.1f} 0 0 {sweep} {X(fx) * P:.1f},{(r0 - 0.55) * P:.1f} Z" '
         f'fill="#262626" stroke="#000" stroke-width="2"/>']
    for n, (cc, rr) in pins:
        s.append(dot(cc, rr, 0.12, "#bdbdbd", "#666", 0.04))
        s.append(T(cc + (-0.42 if flat == "r" else 0.42), rr, n, 0.32, "#fff", 700))
    return "".join(s)


def ecap(plus, minus):
    """電解コンデンサ（上から見た円。白い帯が −）"""
    (x1, y1), (x2, y2) = plus, minus
    cx, cy, rr = (x1 + x2) / 2, (y1 + y2) / 2, 6.3 / 2 * MM
    ux, uy = (x2 - x1), (y2 - y1)  # + から − への向き（長さ 1）
    cid = f"cc{int(cx * 10)}{int(cy * 10)}"
    k = rr * 0.62  # 帯の内側の端（中心から）
    bx, by = cx + ux * k, cy + uy * k
    bw, bh = (rr, 2 * rr) if ux else (2 * rr, rr)
    bx0 = bx if ux > 0 else (bx - bw if ux < 0 else cx - rr)
    by0 = by if uy > 0 else (by - bh if uy < 0 else cy - rr)
    s = [dot(cx, cy, rr, "#1f3f8f", "#0f2350", 0.05),
         f'<clipPath id="{cid}"><circle cx="{X(cx) * P:.1f}" cy="{cy * P:.1f}" r="{rr * P:.1f}"/></clipPath>',
         R(bx0, by0, bw, bh, "#d8e0f0", extra=f' clip-path="url(#{cid})"'),
         dot(*plus, 0.12, "#bdbdbd", "#666", 0.04), dot(*minus, 0.12, "#bdbdbd", "#666", 0.04),
         T(x1 - ux * 0.42, y1 - uy * 0.42, "+", 0.42, "#fff", 700)]
    return "".join(s)


# ---- 部品（部品面の座標。(列, 行)） ----
U1_TOP = list(zip(("5V", "GND", "3V3", "D10", "D9", "D8", "D7"), ((c, 9) for c in range(1, 8))))
U1_BOT = list(zip(("D0", "D1", "D2", "D3", "D4", "D5", "D6"), ((c, 15) for c in range(1, 8))))
J1 = [("+5V", (2, 2)), ("GND", (3, 2)), ("+12V", (4, 2))]                     # 電源（降圧ボードから）XH 3P
J2 = [("GND", (3, 4)), ("+12V", (4, 4)), ("TACH", (5, 4)), ("PWM", (6, 4))]  # ファン 4P ピンヘッダ（横）
J3a = list(zip(("GND", "VCC", "SCL", "SDA", "RES"), ((11, r) for r in range(1, 6))))  # LCD XH 5P（1 番 GND が上）
J3b = [("DC", (11, 8)), ("BLK", (11, 7))]                                               # LCD XH 2P（1 番 DC が下）
Q1 = [("E", (8, 4)), ("C", (8, 5)), ("B", (8, 6))]                               # 平らな面を左へ
R1 = ((4, 8), (8, 8))      # (D10 側, Q1 B 側)
R2 = ((9, 7), (5, 7))      # (3V3 側, TACH 側)
R3 = ((9, 17), (13, 17))   # (D6 側, LED 側)。寝かせる
C1 = ((3, 7), (2, 7))      # (+, −)
# ボタン LS601-CR（横向き）。スイッチの足 6.5×4.5mm → 左右は内へ寄せ、上下は少し広げて 2×2 穴分。LED の足は曲げずに真ん中の列
# (図の名前, 穴, チェック用の名前)。スイッチは対角の 2 本（左上・右下）だけ使う。中のつながり方によらず押すと導通する
SW1 = [("SW", (11, 14), "SW"), ("SW", (13, 16), "GND"), ("空き", (11, 16), "空き1"), ("空き", (13, 14), "空き2"),
       ("LED+", (12, 16), "LED+"), ("LED−", (12, 14), "LED−")]

LAYOUT = {"J1": "d", "J3a": "l", "J3b": "l", "Q1": "l"}  # コネクタの背の向き / Q1 の平らな面の向き
UNUSED = {"D0", "D5", "D8", "D9", "空き"}
LABELS = [(1.25, 3.45, "J1 電源"), (6.1, 2.6, "J2 ファン"), (13.45, 2.2, "J3a"), (13.45, 2.75, "LCD"),
          (13.45, 7.25, "J3b"), (13.45, 7.8, "LCD"), (12, 12.85, "SW1 ボタン"), (11, 17.85, "R3"),
          (3.42, 8.32, "R1"), (6.6, 6.2, "R2"), (8.35, 3.4, "Q1"), (1.5, 5.5, "C1"), (4.5, 12.5, "XIAO")]

# つながるべきピン（チェック用。名前は all_pads(ids=True) のもの）
NETS = {
    "5V": ["XIAO 5V", "J1 +5V"],
    "GND": ["XIAO GND", "J1 GND", "J2 GND", "C1 −", "Q1 E", "J3a GND", "SW1 GND", "SW1 LED−"],
    "12V": ["J1 +12V", "J2 +12V", "C1 +"],
    "3V3": ["XIAO 3V3", "R2 a", "J3a VCC", "J3a RES", "J3b BLK"],
    "D10": ["XIAO D10", "R1 a"], "BASE": ["R1 b", "Q1 B"], "PWM": ["Q1 C", "J2 PWM"],
    "TACH": ["XIAO D7", "R2 b", "J2 TACH"],
    "SCL": ["XIAO D3", "J3a SCL"], "SDA": ["XIAO D2", "J3a SDA"], "DC": ["XIAO D1", "J3b DC"],
    "SW": ["XIAO D4", "SW1 SW"], "LED": ["XIAO D6", "R3 a"], "LED+": ["R3 b", "SW1 LED+"],
}

# ---- 配線（はんだ面に被覆線で。点は部品面の座標） ----
WIRES = [
    # 電源
    ("v5", [(2, 2), (1, 2), (1, 9)]),                    # 1 列目を下りて XIAO 5V へ
    ("gnd", [(3, 2), (3, 4)]),
    ("gnd", [(3, 4), (2, 4), (2, 7)]),
    ("gnd", [(2, 7), (2, 9)]),
    ("gnd", [(3, 2), (3, 1), (6, 1), (6, 3), (8, 3)]),   # J1 の上を回って右へ
    ("gnd", [(8, 4), (8, 3)]),
    ("gnd", [(8, 3), (9, 3), (9, 1), (11, 1)]),
    ("gnd", [(11, 1), (14, 1), (14, 15), (12, 15), (12, 14)]),  # 右の端を下りてボタンへ
    ("gnd", [(13, 15), (13, 16)]),
    ("v12", [(4, 2), (4, 4)]),
    ("v12", [(4, 4), (4, 5), (3, 5), (3, 7)]),
    # ファン
    ("d1", [(4, 9), (4, 8)]),
    ("d1", [(8, 8), (8, 6)]),
    ("pwm", [(6, 4), (6, 5), (8, 5)]),
    ("tach", [(5, 4), (5, 7)]),
    ("tach", [(5, 7), (5, 8), (7, 8), (7, 9)]),
    # LCD（XIAO の下をくぐって右へ）
    ("v33", [(3, 9), (3, 10), (10, 10), (10, 7)]),
    ("v33", [(10, 7), (10, 5)]),
    ("v33", [(10, 5), (10, 2), (11, 2)]),
    ("v33", [(10, 5), (11, 5)]),
    ("v33", [(9, 7), (10, 7)]),
    ("v33", [(10, 7), (11, 7)]),
    ("dc", [(2, 15), (2, 11), (11, 11), (11, 8)]),
    ("sda", [(3, 15), (3, 12), (12, 12), (12, 4), (11, 4)]),
    ("scl", [(4, 15), (4, 13), (13, 13), (13, 3), (11, 3)]),
    # ボタン
    ("sw", [(5, 15), (5, 14), (11, 14)]),
    ("led", [(7, 15), (9, 15), (9, 17)]),
    ("led", [(13, 17), (12, 17), (12, 16)]),
]


def parts(xiao=True):
    """部品面の部品（XIAO はソケットと外形。xiao=False は XIAO を抜いた所＝ソケットだけ）"""
    s = [socket(U1_TOP), socket(U1_BOT), xiao_outline(U1_TOP, U1_BOT) if xiao else "",
         xh(J1, LAYOUT["J1"], "J1"), header(J2), xh(J3a, LAYOUT["J3a"], "J3a"), xh(J3b, LAYOUT["J3b"], "J3b"),
         resistor(*R1), resistor(*R2), resistor(*R3, ("#ef7d00", "#ef7d00", "#7a4a1e", "#c9a227")),  # 330Ω：橙橙茶
         to92(Q1, LAYOUT["Q1"]), ecap(*C1), button(SW1)]
    for n, (c, r) in J2:  # ファンのピン名（ヘッダの中に白字）
        s.append(T(c, r + 0.3, n.lstrip("+"), 0.18, "#fff", 700))
    for x, y, t in LABELS:
        if xiao or t != "XIAO":
            s.append(T(x, y, t, 0.3, "#5a4a1a", 700))
    return "".join(s)


def all_pads(ids=False):
    pads = {}
    for grp, pre in ((U1_TOP, "XIAO "), (U1_BOT, "XIAO "), (J1, "J1 "), (J2, "J2 "), (J3a, "J3a "), (J3b, "J3b "),
                     (Q1, "Q1 ")):
        for n, p in grp:
            pads[p] = pre + n
    for n, p, k in SW1:
        pads[p] = "SW1 " + (k if ids else n)
    a, b = (" a", " b") if ids else ("", "")
    pads[R1[0]], pads[R1[1]] = "R1" + a, "R1" + b
    pads[R2[0]], pads[R2[1]] = "R2" + a, "R2" + b
    pads[R3[0]], pads[R3[1]] = "R3" + a, "R3" + b
    pads[C1[0]], pads[C1[1]] = "C1 +", "C1 −"
    return pads


def wire(pts, color, width=0.22, done=False):
    s = [line(pts, "#ffffff", width + 0.16, ' opacity="0.9"'),
         line(pts, dark(color), width + 0.07), line(pts, color, width)]
    for i in (0, -1):
        s.append(dot(*pts[i], 0.16, color, dark(color, 0.45), 0.05))
    return f'<g opacity="0.35">{"".join(s)}</g>' if done else "".join(s)


def mark_at(pts, boxes, r):
    """✗ を置く所：線の上で、長さの真ん中にいちばん近く、ピン名の札（boxes）に重ならない点"""
    segs = list(zip(pts, pts[1:]))
    total = sum(math.dist(a, b) for a, b in segs)

    def at(t):
        for a, b in segs:
            n = math.dist(a, b)
            if t <= n:
                return a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n
            t -= n
        return pts[-1]

    for t in sorted((i * 0.02 for i in range(int(total / 0.02) + 1)), key=lambda t: abs(t - total / 2)):
        x, y = at(t)
        if not any(x + r > x0 and x - r < x1 and y + r > y0 and y - r < y1 for x0, y0, x1, y1 in boxes):
            return x, y
    return at(total / 2)


def cross(x, y, r=0.27, color="#d50000"):
    """付け終わった線の印（✗）"""
    a, b = [(x - r, y - r), (x + r, y + r)], [(x - r, y + r), (x + r, y - r)]
    return line(a, "#fff", 0.24) + line(b, "#fff", 0.24) + line(a, color, 0.12) + line(b, color, 0.12)


def done_keys():
    return {k for k, n, _ in LEGEND if n in DONE}


# ---- 図 ----
VIEW = (-1.3, -1.4, 15.6, 18.4)  # x0, y0, x1, y1


def scene(which):
    global side
    side = "top" if which == "parts" else "bottom"
    pads = all_pads()
    s = [board(used=pads)]
    done = done_keys() if which == "progress" else set()
    if which == "parts":
        s.append(parts())
    else:
        for key, pts in WIRES:
            s.append(wire(pts, C[key], done=key in done))
        unused = {p for p, name in pads.items() if name.split(" ", 1)[-1] in UNUSED}
        boxes = []  # 札の外形（✗ を重ねないため）
        for (c, r), name in pads.items():
            short = name.split(" ", 1)[-1]
            if short in UNUSED:
                # 空きが 3 つ並ぶ所（D8・D9・D10）は真ん中だけ下に出して重ならないようにする
                dy = 0.42 if (c - 1, r) in unused and (c + 1, r) in unused else -0.42
                t, size, args = (short if short == "空き" else short + " 空き"), 0.22, ("#eeeeee", "#888", "#aaa")
            else:
                dy, t, size, args = -0.42, short, 0.24, ()
            s.append(tag(c, r + dy, t, size, *args))
            w = text_w(t, size) + 0.2
            boxes.append((c - w / 2, r + dy - 0.2, c + w / 2, r + dy + 0.2))
        s += [cross(*mark_at(pts, boxes, 0.27)) for key, pts in WIRES if key in done]  # 札より上に描く
    side = "top"
    return "".join(s)


def svg_doc(w, hh, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{hh:.0f}" '
            f'viewBox="0 0 {w:.0f} {hh:.0f}" font-family="{FONT}">'
            f'<rect width="100%" height="100%" fill="#ffffff"/>{body}</svg>')


def ptext(x, y, s, size=15, fill="#222", weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')


# ---- 右の説明欄 ----
BOM = [
    ("XIAO", "ESP32C3。ピンソケット 7P×2 に挿す"),
    ("J1", "XH 3P 電源（+5V・GND・+12V）"),
    ("J2", "ピンヘッダ 4P ファン"),
    ("J3a", "XH 5P LCD（GND・VCC・SCL・SDA・RES）"),
    ("J3b", "XH 2P LCD（DC・BLK）"),
    ("SW1", "LED 付きボタン LS601-CR"),
    ("R1", "4.7kΩ（D10 → Q1 B）"),
    ("R2", "4.7kΩ（TACH → 3V3）"),
    ("R3", "330Ω（D6 → ボタンの LED）"),
    ("Q1", "2SC2120Y"),
    ("C1", "100µF 16V 電解"),
]
NOTE_PARTS = [
    "XIAO は左の端から 1.4mm 出る（USB は 2.7mm）",
    "XIAO の下には何も入れない",
    "Q1：平らな面を左。上から E・C・B",
    "C1：+ を右。白い帯（−）が左",
    "J2：ファンの GND を左に。基板に印",
    "SW1：LED の + の足を下（R3 側）へ",
    "R3：寝かせて付ける",
    "取付穴は図面に 2 つ。実物で確かめる",
]
LEGEND = [
    ("v5", "+5V", "J1 → XIAO 5V"),
    ("v12", "+12V", "J1 → C1 + → J2"),
    ("gnd", "GND", "J1・C1・J2・Q1 E・XIAO・LCD・SW1"),
    ("v33", "3V3", "XIAO → R2・LCD VCC/RES/BLK"),
    ("d1", "D10", "XIAO D10 → R1 → Q1 B"),
    ("pwm", "PWM", "Q1 C → J2 PWM"),
    ("tach", "TACH", "XIAO D7・R2 → J2 TACH"),
    ("scl", "SCL", "XIAO D3 → LCD SCL"),
    ("sda", "SDA", "XIAO D2 → LCD SDA"),
    ("dc", "DC", "XIAO D1 → LCD DC"),
    ("sw", "SW", "XIAO D4 → ボタン"),
    ("led", "LED", "XIAO D6 → R3 → ボタンの LED +"),
]
NOTE_WIRING = [
    "線ははんだ面に被覆線で。色は自由",
    "線はどこも交わらない",
    "12V（橙）は信号の線から離す",
    "R2 は 3V3 につなぐ（5V はダメ）",
    "D0・D5・D8・D9 は何もつながない",
    "ボタンの「空き」の足もつながない",
    "USB を挿す前に電源コネクタを抜く",
    "電源を入れる前に導通チェック",
]
PANEL_W = 380


def panel(which, x, y):
    s = []
    if which == "parts":
        s.append(ptext(x, y, "部品", 17, "#111", 700))
        for i, (n, t) in enumerate(BOM):
            yy = y + 30 + i * 25
            s += [ptext(x, yy, n, 14, "#5a4a1a", 700), ptext(x + 58, yy, t, 14, "#222")]
        y += 30 + len(BOM) * 25 + 22
        notes = NOTE_PARTS
    else:
        s.append(ptext(x, y, "線の色（図の見分け用）", 17, "#111", 700))
        for i, (k, n, t) in enumerate(LEGEND):
            yy = y + 30 + i * 25
            done = which == "progress" and n in DONE
            s += [f'<g opacity="{0.35 if done else 1}">'
                  f'<line x1="{x}" y1="{yy - 5}" x2="{x + 30}" y2="{yy - 5}" stroke="{dark(C[k])}" stroke-width="9" stroke-linecap="round"/>'
                  f'<line x1="{x}" y1="{yy - 5}" x2="{x + 30}" y2="{yy - 5}" stroke="{C[k]}" stroke-width="6" stroke-linecap="round"/></g>',
                  ptext(x + 42, yy, n, 14, "#999" if done else "#111", 700),
                  ptext(x + 92, yy, t, 13.5, "#999" if done else "#222")]
            if done:
                s.append(f'<path d="M{x + 7},{yy - 13} L{x + 23},{yy + 3} M{x + 7},{yy + 3} L{x + 23},{yy - 13}" '
                         f'stroke="#d50000" stroke-width="3.5" stroke-linecap="round"/>')
        y += 30 + len(LEGEND) * 25 + 22
        notes = NOTE_WIRING
    s.append(ptext(x, y, "気をつけること", 17, "#b03a2e", 700))
    for i, t in enumerate(notes):
        s.append(ptext(x, y + 30 + i * 25, "・" + t, 14, "#222"))
    return "".join(s)


def sheet(which, title, sub):
    x0, y0, x1, y1 = VIEW
    dw, dh = (x1 - x0) * P, (y1 - y0) * P
    W = dw + 60 + PANEL_W
    body = [ptext(30, 44, title, 26, "#111", 700), ptext(30, 72, sub, 15, "#555"),
            f'<g transform="translate({30 - x0 * P:.1f},{90 - y0 * P:.1f})">{scene(which)}</g>',
            panel(which, 30 + dw + 20, 150)]
    return svg_doc(W, 90 + dh + 20, "".join(body)), W, 90 + dh + 20


def render(path, doc, w, hh):
    svg = path.with_suffix(".svg")
    svg.write_text(doc, encoding="utf-8")
    png = path.with_suffix(".png")
    if Path(CHROME).exists():
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=2", f"--window-size={int(w)},{int(hh)}",
                        f"--screenshot={png}", svg.as_uri()],
                       check=True, capture_output=True)
    print(f"{png.relative_to(ROOT)}  {int(w)}×{int(hh)}")


if __name__ == "__main__":
    if "--done" in sys.argv:
        names = {n for n in sys.argv[sys.argv.index("--done") + 1].replace("・", ",").split(",") if n}
        table = {n.lstrip("+").upper(): n for _, n, _ in LEGEND}
        bad = [n for n in names if n.lstrip("+").upper() not in table]
        if bad:
            sys.exit(f"知らない名前：{'、'.join(bad)}（使える名前：{'、'.join(table.values())}）")
        DONE = {table[n.lstrip("+").upper()] for n in names}
        done = [n for _, n, _ in LEGEND if n in DONE]
        render(OUT / "perfboard_progress", *sheet(
            "progress", f"はんだ面の進み具合（✗ が付け終わった線）  {len(done)} / {len(LEGEND)}",
            "済み：" + "・".join(done) + "　｜　裏返した図・左右が反対"))
    else:
        render(OUT / "perfboard_parts", *sheet("parts", "基板 部品面（上から見た図）", "XIAO の USB は左。部品はこの面に挿す"))
        render(OUT / "perfboard_wiring", *sheet("wiring", "基板 はんだ面（裏返した図・左右が反対）", "線はこの面ではんだ付けする"))
