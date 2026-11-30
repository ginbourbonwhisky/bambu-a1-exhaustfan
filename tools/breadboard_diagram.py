#!/usr/bin/env python3
"""ブレッドボード配線図を SVG で描き、Chrome（ヘッドレス）で PNG にする。

    python3 tools/breadboard_diagram.py

出力（docs/）
    breadboard.svg / .png        全体図と配線表
    breadboard_steps.svg / .png  手順ごとの図（その手順で挿すものだけ色付き）

配置を変えるときは「部品と配線」の節の座標（列の文字と行番号）を書き換える。
"""
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

P = 26  # 穴の間隔（px）。座標はすべて「穴いくつ分」で書く
FONT = "'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP',sans-serif"

# ---- ブレッドボードの座標 ----
COLX = dict(zip("abcde", (3, 4, 5, 6, 7)))
COLX.update(zip("fghij", (10, 11, 12, 13, 14)))
LG, L3, R3, RG = 0.6, 1.6, 15.4, 16.4  # 左GND, 左3V3, 右3V3, 右GND レール
ROWS = 30
VIEW = (-9.8, -3.0, 26.2, 33.4)  # 図の範囲 x0, y0, x1, y1

C = dict(
    gnd="#262626", v33="#d62828", v12="#f08c00", d1="#f2c200", pwm="#1e7be0",
    tach="#2e9d4a", scl="#8e44ad", sda="#3f51b5", dc="#00897b",
    enca="#e91e63", encb="#8d6e63", encsw="#9e9e9e", cable="#4a4a4a",
)


def h(name):
    """'c12' → (5, 12)"""
    return COLX[name[0]], int(name[1:])


def dark(c, k=0.62):
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (int(r * k), int(g * k), int(b * k))


def text_w(s, size):
    return sum(size if ord(ch) > 0x2000 else size * 0.66 for ch in s)


# ---- 描画の部品 ----
def R(x, y, w, hh, fill, stroke="none", sw=0.05, rx=0.0, extra=""):
    return (f'<rect x="{x * P:.1f}" y="{y * P:.1f}" width="{w * P:.1f}" height="{hh * P:.1f}" '
            f'rx="{rx * P:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw * P:.1f}"{extra}/>')


def T(x, y, s, size=0.45, fill="#222", weight=400, anchor="start"):
    return (f'<text x="{x * P:.1f}" y="{y * P:.1f}" font-size="{size * P:.1f}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}" dominant-baseline="central">{escape(s)}</text>')


def dot(x, y, r, fill, stroke="#222", sw=0.05):
    return (f'<circle cx="{x * P:.1f}" cy="{y * P:.1f}" r="{r * P:.1f}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw * P:.1f}"/>')


def line(pts, color, width, extra=""):
    d = "M" + " L".join(f"{x * P:.1f},{y * P:.1f}" for x, y in pts)
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width * P:.1f}" '
            f'stroke-linecap="round" stroke-linejoin="round"{extra}/>')


def wire(pts, color, ends=(0, -1), dashed=False, width=0.3):
    dash = f' stroke-dasharray="{0.55 * P:.0f},{0.35 * P:.0f}"' if dashed else ""
    s = [line(pts, "#ffffff", width + 0.2, ' opacity="0.85"'),
         line(pts, dark(color), width + 0.08, dash),
         line(pts, color, width, dash)]
    for i in ends:
        s.append(dot(*pts[i], 0.2, color, dark(color, 0.45), 0.06))
    return "".join(s)


def tag(x, y, s, size=0.46):
    w = text_w(s, size) + 0.32
    return (R(x - w / 2, y - 0.31, w, 0.62, "#ffffff", "#333", 0.05, 0.12)
            + T(x, y + 0.02, s, size, "#111", 700, "middle"))


def callout(x, y, lines_, target=None, w=None, fill="#ffffff", stroke="#555"):
    """左上 (x, y) の吹き出し。lines_ = [(文字, 大きさ, 太さ, 色)]"""
    hh = sum(sz * 1.45 for _, sz, _, _ in lines_) + 0.3
    if w is None:
        w = max(text_w(s, sz) for s, sz, _, _ in lines_) + 0.5
    s = []
    if target:
        tx, ty = target
        sx = x if tx < x else x + w
        s.append(line([(sx, y + hh / 2), (tx, ty)], "#555", 0.05, ' stroke-dasharray="3,2"'))
        s.append(dot(tx, ty, 0.09, "#555", "#555", 0.01))
    s.append(R(x, y, w, hh, fill, stroke, 0.05, 0.18, ' fill-opacity="0.96"'))
    cy = y + 0.15
    for txt, sz, wt, col in lines_:
        cy += sz * 1.45
        s.append(T(x + 0.25, cy - sz * 0.72, txt, sz, col, wt))
    return "".join(s)


def resistor_v(x, y1, y2, bands):
    """縦向きの抵抗（足は (x, y1)〜(x, y2)）"""
    m = (y1 + y2) / 2
    s = [line([(x, y1), (x, y2)], "#9a9a9a", 0.08),
         dot(x, y1, 0.13, "#bdbdbd", "#666", 0.04), dot(x, y2, 0.13, "#bdbdbd", "#666", 0.04),
         R(x - 0.3, m - 1.0, 0.6, 2.0, "#e9cfa4", "#9c7c4f", 0.05, 0.28)]
    for i, b in enumerate(bands):
        yy = m - 0.68 + i * 0.4 + (0.12 if i == 3 else 0)
        s.append(R(x - 0.3, yy, 0.6, 0.15, b))
    return "".join(s)


def resistor_h(x1, x2, y, bands):
    """横向きの抵抗（足は (x1, y)〜(x2, y)）"""
    m = (x1 + x2) / 2
    s = [line([(x1, y), (x2, y)], "#9a9a9a", 0.08),
         dot(x1, y, 0.13, "#bdbdbd", "#666", 0.04), dot(x2, y, 0.13, "#bdbdbd", "#666", 0.04),
         R(m - 0.45, y - 0.24, 0.9, 0.48, "#e9cfa4", "#9c7c4f", 0.05, 0.2)]
    for i, b in enumerate(bands):
        xx = m - 0.32 + i * 0.17 + (0.06 if i == 3 else 0)
        s.append(R(xx, y - 0.24, 0.08, 0.48, b))
    return "".join(s)


BANDS_4K7 = ("#f2c200", "#7b3fa0", "#d32f2f", "#c9a227")  # 黄 紫 赤 金


# ---- ブレッドボード本体 ----
def board():
    s = [R(-0.5, -1.5, 18.0, 33.0, "#f6f2e9", "#cbbf9f", 0.06, 0.5),
         R(7.6, -1.3, 1.8, 32.6, "#e7dfcb")]
    for x, kind in ((LG, "gnd"), (L3, "v33"), (R3, "v33"), (RG, "gnd")):
        tint, col = ("#e2ebf9", "#3b6fd1") if kind == "gnd" else ("#fbe3e3", "#d62828")
        s.append(R(x - 0.42, 0.45, 0.84, 30.1, tint, rx=0.3))
        lx = x - 0.42 if x in (LG, R3) else x + 0.42
        s.append(line([(lx, 0.5), (lx, 30.5)], col, 0.07))
        s.append(T(x, -0.75, "GND" if kind == "gnd" else "3V3", 0.36, col, 700, "middle"))
    for col, x in COLX.items():
        s.append(T(x, 0.12, col, 0.46, "#8a8170", 700, "middle"))
        s.append(T(x, 30.95, col, 0.46, "#8a8170", 700, "middle"))
    for r in range(1, ROWS + 1):
        for x in list(COLX.values()) + [LG, L3, R3, RG]:
            s.append(R(x - 0.14, r - 0.14, 0.28, 0.28, "#5f5a50", rx=0.05))
        bold = r % 5 == 0 or r == 1
        s.append(T(8.5, r, str(r), 0.4 if bold else 0.34, "#5e5645" if bold else "#a39a85",
                   700 if bold else 400, "middle"))
    return "".join(s)


# ---- 部品と配線（手順番号つき） ----
items = []  # (手順, 種類, 描画関数(mode) → svg, 薄く描くのを自分でやるか)  mode: 'all' | 'panel' | 'dim'
LAYERS = ("band", "part", "device", "wire", "callout", "tag")


def add(step, kind, svg, own_dim=False):
    items.append((step, kind, svg if callable(svg) else (lambda m, s=svg: s), own_dim))


# ① 電源レール（下の端でつなぐ。穴の上を通らないよう板の外を回して描く）
add(1, "wire", wire([(LG, 29), (LG, 32.6), (RG, 32.6), (RG, 29)], C["gnd"]))
add(1, "wire", wire([(L3, 30), (L3, 32.0), (R3, 32.0), (R3, 30)], C["v33"]))


# ② XIAO（ピン列の間隔は 15.24mm = 6穴分。左ピン d列・右ピン h列）
def xiao(ghost=False):
    # 挿し済みとして薄く描くときも不透明にして、下の穴が透けないようにする
    body, edge, ink, pin, sub = (("#2f7d32", "#1f5a22", "#ffffff", "#f2c94c", "#cfe6cf") if not ghost else
                                 ("#e3ece3", "#b9cbb9", "#93a993", "#e9dfbf", "#a9bca9"))
    s = [R(5.45, 1.85, 7.1, 8.3, body, edge, 0.06, 0.35),
         R(8.0, 0.9, 2.0, 1.6, "#e2e2e2" if ghost else "#b8b8b8", "#7a7a7a" if not ghost else "#c4c4c4", 0.05, 0.25),
         T(9.0, 1.65, "USB-C", 0.38, "#aaa" if ghost else "#333", 700, "middle"),
         T(9.0, 5.3, "XIAO", 0.62, ink, 700, "middle"),
         T(9.0, 6.15, "ESP32C3", 0.5, ink, 700, "middle")]
    left = ("D0", "D1", "D2", "D3", "D4", "D5", "D6")
    right = ("5V", "GND", "3V3", "D10", "D9", "D8", "D7")
    for i, (a, b) in enumerate(zip(left, right)):
        r = 3 + i
        s.append(R(6 - 0.21, r - 0.21, 0.42, 0.42, pin, "#8a6d12" if not ghost else "#cbbf95", 0.05, 0.06))
        s.append(R(12 - 0.21, r - 0.21, 0.42, 0.42, pin, "#8a6d12" if not ghost else "#cbbf95", 0.05, 0.06))
        s.append(T(6.4, r, a, 0.42, ink, 700))
        s.append(T(11.6, r, b, 0.42, ink, 700, "end"))
    s.append(T(10.15, 3, "未使用", 0.3, sub, 400, "end"))
    return "".join(s)


add(2, "part", lambda m: xiao(ghost=(m == "dim")), own_dim=True)
add(2, "wire", wire([h("j4"), (RG, 4)], C["gnd"]))
add(2, "wire", wire([h("j5"), (R3, 5)], C["v33"]))
add(2, "tag", tag(13.3, 4, "j4"))
add(2, "tag", tag(13.3, 5, "j5"))


# ③ LCD（ピン列を右に向けて描く）
def lcd():
    s = [T(-9.4, 2.35, "1.3インチ LCD（オス–メスジャンパ）", 0.42, "#333", 700),
         R(-9.4, 3.0, 6.3, 9.2, "#1f4e9c", "#163a75", 0.06, 0.35),
         R(-8.9, 4.0, 3.5, 7.2, "#111", rx=0.12),
         T(-7.15, 7.2, "ST7789", 0.42, "#8a8a8a", 400, "middle"),
         T(-7.15, 8.0, "240×240", 0.36, "#8a8a8a", 400, "middle")]
    for i, n in enumerate(("GND", "VCC", "SCL", "SDA", "RES", "DC", "BLK")):
        r = 5 + i
        s.append(R(-3.66, r - 0.21, 0.42, 0.42, "#f2c94c", "#8a6d12", 0.05, 0.06))
        s.append(T(-3.95, r, n, 0.4, "#ffffff", 700, "end"))
    return "".join(s)


add(3, "device", lcd())
LX = -3.45
add(3, "wire", wire([(LX, 5), (LG, 5)], C["gnd"], ends=(-1,)))
add(3, "wire", wire([(LX, 6), (L3, 6)], C["v33"], ends=(-1,)))
add(3, "wire", wire([(LX, 7), h("a7")], C["scl"], ends=(-1,)))
add(3, "wire", wire([(LX, 8), h("a8")], C["sda"], ends=(-1,)))
add(3, "wire", wire([(LX, 9), (L3, 9)], C["v33"], ends=(-1,)))
add(3, "wire", wire([(LX, 10), (2.2, 10), (2.65, 9), h("a9")], C["dc"], ends=(-1,)))
add(3, "wire", wire([(LX, 11), (L3, 11)], C["v33"], ends=(-1,)))
for r in (7, 8, 9):
    add(3, "tag", tag(3.78, r, f"a{r}"))

# ④ ファン駆動：D1 → R1 → Q1(B)、Q1(C) → ファンPWM、Q1(E) → GND
add(4, "part", resistor_v(6, 12, 16, BANDS_4K7))


def q1():
    # 平らな面を右（中央の溝）へ向けると、上から B・C・E
    s = ['<path d="M{0:.1f},{1:.1f} L{0:.1f},{2:.1f} A{3:.1f},{4:.1f} 0 0 1 {0:.1f},{1:.1f} Z" '
         'fill="#262626" stroke="#000" stroke-width="1.2"/>'.format(
             7.4 * P, 15.45 * P, 18.55 * P, 0.98 * P, 1.55 * P),
         line([(7.4, 15.55), (7.4, 18.45)], "#bdbdbd", 0.08)]
    for r, n in ((16, "B"), (17, "C"), (18, "E")):
        s.append(T(6.92, r, n, 0.46, "#ffffff", 700, "middle"))
    return "".join(s)


add(4, "part", q1())
add(4, "wire", wire([h("c4"), h("c12")], C["d1"]))
add(4, "wire", wire([h("c17"), h("c21")], C["pwm"]))
add(4, "wire", wire([h("a18"), (LG, 18)], C["gnd"]))
add(4, "tag", tag(4.15, 4, "c4"))
add(4, "tag", tag(4.05, 12, "c12"))
add(4, "tag", tag(4.05, 17, "c17"))
add(4, "tag", tag(4.05, 21, "c21"))
add(4, "tag", tag(3.15, 18.78, "a18"))
add(4, "callout", callout(9.8, 12.1, [("R1 4.7kΩ（d12〜d16）", 0.44, 700, "#111"),
                                      ("色帯：黄・紫・赤・金", 0.38, 400, "#444")], target=(6.3, 14)))
add(4, "callout", callout(9.8, 15.5, [("Q1 2SC2120Y（e16〜e18）", 0.44, 700, "#111"),
                                      ("平らな面を右へ。上から B・C・E", 0.38, 400, "#444")],
                          target=(7.45, 17)))

# ⑤ ファンのコネクタ・回転数（TACH）
add(5, "band", R(2.55, 22.56, 7.0, 0.88, "#f08c00", "#f08c00", 0.04, 0.15, ' fill-opacity="0.28"'))


def fan_header():
    s = [R(6.1, 20.42, 1.8, 4.16, "#2b2b2b", "#000", 0.05, 0.15)]
    for r, n in ((21, "④PWM"), (22, "③TACH"), (23, "②+12V"), (24, "①GND")):
        s.append(dot(6.38, r, 0.08, "#d9b44a", "#d9b44a", 0.01))
        s.append(T(7.08, r, n, 0.31, "#ffffff", 700, "middle"))
    return "".join(s)


def fan():
    s = [T(19.6, 22.0, "ファン ARCTIC P12 Pro PST", 0.42, "#333", 700),
         R(19.6, 22.6, 6.0, 6.6, "#eceff1", "#607d8b", 0.06, 0.4),
         dot(22.6, 25.9, 2.6, "#cfd8dc", "#78909c", 0.06),
         dot(22.6, 25.9, 0.8, "#78909c", "#546e7a", 0.05)]
    for ang in range(0, 360, 60):
        s.append(f'<ellipse cx="0" cy="{-1.6 * P:.1f}" rx="{0.42 * P:.1f}" ry="{0.85 * P:.1f}" fill="#90a4ae" '
                 f'transform="translate({22.6 * P:.1f},{25.9 * P:.1f}) rotate({ang + 20})"/>')
    return "".join(s)


add(5, "device", fan())
add(5, "wire", wire([(7.0, 24.6), (7.0, 26.35), (19.6, 26.35)], C["cable"], ends=(), width=0.34))
add(5, "part", fan_header())
add(5, "part", resistor_h(L3, 3, 22, BANDS_4K7))
add(5, "wire", wire([h("b5"), h("b22")], C["tach"]))
add(5, "wire", wire([h("a24"), (LG, 24)], C["gnd"]))
add(5, "tag", tag(3.15, 5, "b5"))
add(5, "tag", tag(4.95, 22, "b22"))
add(5, "tag", tag(3.15, 24.78, "a24"))
add(5, "callout", callout(9.8, 18.9, [("ファン 4ピン（e21〜e24）", 0.44, 700, "#111"),
                                      ("①GND が下になる向きで挿す", 0.38, 400, "#444")],
                          target=(7.9, 21.0)))
add(5, "callout", callout(9.8, 22.2, [("⚠ 23行目は 12V", 0.46, 700, "#b35f00"),
                                      ("ほかの行・レールに入れない", 0.38, 400, "#444")],
                          fill="#fff4e5", stroke="#f08c00"))
add(5, "callout", callout(-8.9, 18.9, [("R2 4.7kΩ（a22 ⇔ 3V3）", 0.44, 700, "#111"),
                                       ("TACH のプルアップ。必ず 3V3", 0.38, 400, "#444")],
                          target=(2.3, 21.75)))


# ⑥ 12V（最後に）
def adapter():
    return "".join([
        T(-9.4, 21.55, "12V ACアダプタ", 0.42, "#333", 700),
        R(-9.4, 22.2, 6.3, 5.0, "#fff4e5", "#f08c00", 0.07, 0.35),
        T(-6.6, 24.2, "DCジャック", 0.4, "#8a5a00", 700, "middle"),
        T(-6.6, 25.0, "→ ネジ端子", 0.4, "#8a5a00", 700, "middle"),
        R(-3.75, 22.6, 0.6, 0.8, "#ffffff", "#c46a00", 0.05, 0.1),
        T(-3.45, 23.0, "+", 0.5, "#c46a00", 700, "middle"),
        R(-3.75, 25.6, 0.6, 0.8, "#ffffff", "#555", 0.05, 0.1),
        T(-3.45, 26.0, "−", 0.5, "#333", 700, "middle"),
    ])


add(6, "device", adapter())
add(6, "wire", wire([(LX, 23), h("a23")], C["v12"], ends=(-1,), width=0.36))
add(6, "wire", wire([(LX, 26), (LG, 26)], C["gnd"], ends=(-1,)))
add(6, "tag", tag(4.05, 23, "a23"))


# ⑦ エンコーダ（後付け）。全体図では点線
def encoder():
    s = [T(19.6, 2.05, "ロータリーエンコーダ（後付け）", 0.42, "#333", 700),
         R(19.6, 2.6, 5.6, 9.0, "#eceff1", "#607d8b", 0.06, 0.4),
         dot(23.3, 7.6, 1.45, "#9e9e9e", "#616161", 0.06), dot(23.3, 7.6, 0.55, "#616161", "#424242", 0.04),
         T(20.15, 7.55, "反対側", 0.3, "#78909c", 400),
         line([(20.1, 7.85), (21.4, 7.85)], "#b0bec5", 0.04)]
    for r, n in ((4, "A"), (5, "C"), (6, "B"), (9, "SW1"), (10, "SW2")):
        s.append(R(19.64, r - 0.21, 0.42, 0.42, "#f2c94c", "#8a6d12", 0.05, 0.06))
        s.append(T(20.25, r, n, 0.42, "#37474f", 700))
    return "".join(s)


add(7, "device", encoder())
EX = 19.85
for pts, col, ends in (
        ([(EX, 4), (18.7, 4), (18.7, -2.2), (2.3, -2.2), (2.3, 6), h("a6")], C["enca"], (-1,)),
        ([(EX, 5), (RG, 5)], C["gnd"], (-1,)),
        ([(EX, 6), h("j6")], C["encb"], (-1,)),
        ([(EX, 9), h("j9")], C["encsw"], (-1,)),
        ([(EX, 10), (RG, 10)], C["gnd"], (-1,))):
    add(7, "wire", lambda m, p=pts, c=col, e=ends: wire(p, c, e, dashed=(m == "all")))
add(7, "tag", tag(3.78, 6, "a6"))
add(7, "tag", tag(13.3, 6, "j6"))
add(7, "tag", tag(13.3, 9, "j9"))


def scene(current=None):
    """current=None なら全体図。数字ならその手順の図（前の手順は薄く、後の手順は描かない）"""
    layers = {k: [] for k in LAYERS}
    for step, kind, f, own_dim in items:
        if current is None:
            if kind == "tag":
                continue
            layers[kind].append(f("all"))
            continue
        if step > current or (kind in ("tag", "callout") and step != current):
            continue
        if step == current:
            layers[kind].append(f("panel"))
        elif own_dim:
            layers[kind].append(f("dim"))
        else:
            layers[kind].append(f'<g opacity="0.2">{f("panel")}</g>')
    return board() + "".join("".join(layers[k]) for k in LAYERS)


# ---- 1枚目：全体図＋配線表 ----
TABLE = [
    ("① 電源レール", [("gnd", "左GND ⇔ 右GND（下の端で）"), ("v33", "左3V3 ⇔ 右3V3（下の端で）")]),
    ("② XIAO", [(None, "左ピン d3〜d9 ／ 右ピン h3〜h9（USB を上）"),
                ("gnd", "j4 → 右GNDレール"), ("v33", "j5 → 右3V3レール")]),
    ("③ LCD（オス–メスジャンパ）", [("scl", "SCL → a7"), ("sda", "SDA → a8"), ("dc", "DC → a9"),
                                  ("gnd", "GND → GNDレール"), ("v33", "VCC・RES・BLK → 3V3レール")]),
    ("④ ファン駆動", [("d1", "c4 → c12（D1 の信号）"), (None, "R1 4.7kΩ：d12〜d16"),
                    (None, "Q1：e16=B・e17=C・e18=E（平らな面を右）"),
                    ("pwm", "c17 → c21（Q1 の C → ファン PWM）"), ("gnd", "a18 → GNDレール（Q1 の E）")]),
    ("⑤ ファン・回転数", [(None, "4ピンヘッダ e21〜e24（上から PWM・TACH・+12V・GND）"),
                       ("tach", "b5 → b22（TACH → D2）"), (None, "R2 4.7kΩ：a22 ⇔ 3V3レール"),
                       ("gnd", "a24 → GNDレール（ファンの GND）")]),
    ("⑥ 12V（最後に挿す）", [("v12", "＋ → a23（この行だけ）"), ("gnd", "− → GNDレール")]),
    ("⑦ エンコーダ（後付け）", [("enca", "A → a6"), ("encb", "B → j6"), ("encsw", "SW1 → j9"),
                            ("gnd", "C（中央）・SW2 → GNDレール")]),
]
NOTES = [
    "12V は 23行目（a23〜e23）だけ。レールやほかの行に入れない",
    "12V アダプタは最後に挿す。配線を変えるときは先に抜く",
    "R2 のプルアップ先は必ず 3V3（5V・12V だと XIAO が壊れる）",
    "Q1 の足の並び（E・C・B）は実物の刻印・データシートで確認",
    "試作中は XIAO を USB 給電。5V ピン（h3）には何もつながない",
    "ファンのコネクタで隣の d 列はふさがるので、配線は a〜c 列へ",
]


def ptext(x, y, s, size=15, fill="#222", weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')


def swatch(x, y, key):
    c = C[key]
    return (f'<line x1="{x}" y1="{y}" x2="{x + 22}" y2="{y}" stroke="{dark(c)}" stroke-width="9" stroke-linecap="round"/>'
            f'<line x1="{x}" y1="{y}" x2="{x + 22}" y2="{y}" stroke="{c}" stroke-width="7" stroke-linecap="round"/>')


def diagram_group(scale, ox, oy, current=None):
    x0, y0 = VIEW[0], VIEW[1]
    return (f'<g transform="translate({ox - x0 * P * scale:.1f},{oy - y0 * P * scale:.1f}) scale({scale})">'
            f'{scene(current)}</g>')


def diagram_size(scale):
    x0, y0, x1, y1 = VIEW
    return (x1 - x0) * P * scale, (y1 - y0) * P * scale


def svg_doc(w, hh, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{hh:.0f}" '
            f'viewBox="0 0 {w:.0f} {hh:.0f}" font-family="{FONT}">'
            f'<rect width="100%" height="100%" fill="#ffffff"/>{body}</svg>')


def sheet_full():
    dw, dh = diagram_size(1.0)
    tx = 40 + dw + 40
    W = tx + 520
    s = [ptext(40, 50, "ブレッドボード配線図（XIAO ESP32C3 版）", 30, "#111", 700),
         ptext(40, 82, "縦置き・XIAO の USB を上。同じ行の a〜e、f〜j は中でつながっている。"
                       "赤線のレール＝3V3、青線のレール＝GND。", 16, "#555"),
         diagram_group(1.0, 40, 100)]
    y = 130
    s.append(ptext(tx, y, "配線表（穴の名前は「列＋行」）", 20, "#111", 700))
    y += 18
    for head, rows in TABLE:
        y += 34
        s.append(ptext(tx, y, head, 17, "#111", 700))
        for key, txt in rows:
            y += 27
            if key:
                s.append(swatch(tx + 6, y - 5, key))
            s.append(ptext(tx + 40, y, txt, 15, "#222"))
    y += 46
    s.append(f'<rect x="{tx - 12}" y="{y - 28}" width="{W - tx - 16}" height="{len(NOTES) * 27 + 44}" '
             f'rx="10" fill="#fff4e5" stroke="#f08c00"/>')
    s.append(ptext(tx, y, "注意", 17, "#b35f00", 700))
    for n in NOTES:
        y += 27
        s.append(ptext(tx, y, "・" + n, 14, "#333"))
    H = max(100 + dh + 30, y + 40)
    return svg_doc(W, H, "".join(s)), W, H


# ---- 2枚目：手順ごとの図 ----
STEPS = [
    ("電源レールをつなぐ", ["下の端で、左右の GND（青線）どうしと 3V3（赤線）どうしをつなぐ",
                         "以後「GNDレール」「3V3レール」は左右どちらでもよい"]),
    ("XIAO を挿す", ["USB を上にして、左ピンを d3〜d9、右ピンを h3〜h9 へ",
                    "j4（GND）→ 右GNDレール、j5（3V3）→ 右3V3レール",
                    "5V ピン（h3）には何もつながない"]),
    ("LCD をつなぐ", ["SCL → a7、SDA → a8、DC → a9",
                     "GND → GNDレール、VCC・RES・BLK → 3V3レール",
                     "ここで USB をつなげば LCD の表示テストができる"]),
    ("ファン駆動（R1・Q1）", ["c4 → c12 にジャンパ（D1 の PWM 信号）",
                          "R1 4.7kΩ を d12〜d16、Q1 を e16〜e18（平らな面を右）",
                          "c17 → c21（Q1 の C。21行目は次の手順でファンの PWM）",
                          "a18 → GNDレール（Q1 の E）"]),
    ("ファンのコネクタと回転数", ["4ピンヘッダを e21〜e24。ファンは ①GND が下の向き",
                             "b5 → b22（TACH を D2 へ）、R2 4.7kΩ を a22 ⇔ 3V3レール",
                             "a24 → GNDレール（ファンの GND）"]),
    ("12V をつなぐ（最後に）", ["＋ → a23（ファンの +12V の行だけ）、− → GNDレール",
                            "挿す前に 23行目にほかの線がないか確かめる",
                            "配線を変えるときは、先に 12V を抜く"]),
    ("エンコーダ（後付け）", ["A → a6、B → j6、SW1 → j9",
                          "C（中央）と SW2 → GNDレール",
                          "ファームの USE_ENCODER を 1 にする"]),
]


def sheet_steps():
    sc = 0.6
    dw, dh = diagram_size(sc)
    pw, ph = dw + 30, dh + 175
    cols = 2
    W = 30 + cols * (pw + 20)
    s = [ptext(30, 48, "ブレッドボード配線の手順（色付き＝その手順で挿すもの、薄い＝挿し済み）", 24, "#111", 700)]
    top = 76
    for i, (title, lines_) in enumerate(STEPS):
        cx = 30 + (i % cols) * (pw + 20)
        cy = top + (i // cols) * (ph + 20)
        s.append(f'<rect x="{cx}" y="{cy}" width="{pw}" height="{ph}" rx="12" fill="#ffffff" stroke="#d6d6d6"/>')
        s.append(f'<circle cx="{cx + 30}" cy="{cy + 30}" r="17" fill="#1e7be0"/>')
        s.append(ptext(cx + 30, cy + 37, str(i + 1), 20, "#fff", 700, "middle"))
        s.append(ptext(cx + 58, cy + 38, title, 21, "#111", 700))
        s.append(diagram_group(sc, cx + 15, cy + 56, current=i + 1))
        ty = cy + 56 + dh + 14
        for ln in lines_:
            ty += 26
            s.append(ptext(cx + 22, ty, "・" + ln, 16, "#222"))
    # 最後のマス：色の凡例
    i = len(STEPS)
    cx = 30 + (i % cols) * (pw + 20)
    cy = top + (i // cols) * (ph + 20)
    s.append(f'<rect x="{cx}" y="{cy}" width="{pw}" height="{ph}" rx="12" fill="#fafafa" stroke="#d6d6d6"/>')
    s.append(ptext(cx + 22, cy + 40, "線の色", 21, "#111", 700))
    legend = [("gnd", "GND"), ("v33", "3V3"), ("v12", "12V（23行目だけ）"), ("d1", "D1 → R1（PWM 信号）"),
              ("pwm", "Q1 の C → ファン PWM"), ("tach", "TACH → D2"), ("scl", "LCD SCL"),
              ("sda", "LCD SDA"), ("dc", "LCD DC"), ("enca", "エンコーダ A"), ("encb", "エンコーダ B"),
              ("encsw", "エンコーダ SW1")]
    ly = cy + 60
    for key, txt in legend:
        ly += 30
        s.append(swatch(cx + 28, ly - 5, key))
        s.append(ptext(cx + 64, ly, txt, 16, "#222"))
    ly += 50
    s.append(ptext(cx + 22, ly, "注意", 19, "#b35f00", 700))
    for n in NOTES[:4]:
        ly += 26
        s.append(ptext(cx + 22, ly, "・" + n, 14, "#333"))
    rows = (len(STEPS) + 1 + cols - 1) // cols
    H = top + rows * (ph + 20) + 10
    return svg_doc(W, H, "".join(s)), W, H


def sheet_step(n):
    """手順 n だけを大きく描いた1枚（スマホで1枚ずつめくって見る用）"""
    title, lines_ = STEPS[n - 1]
    dw, dh = diagram_size(1.0)
    W = dw + 40
    s = [f'<circle cx="44" cy="42" r="22" fill="#1e7be0"/>',
         ptext(44, 51, str(n), 26, "#fff", 700, "middle"),
         ptext(80, 52, f"{title}（{n}/{len(STEPS)}）", 28, "#111", 700),
         diagram_group(1.0, 20, 80, current=n)]
    y = 80 + dh + 10
    for ln in lines_:
        y += 36
        s.append(ptext(34, y, "・" + ln, 22, "#222"))
    return svg_doc(W, y + 30, "".join(s)), W, y + 30


def render(path, doc, w, hh, keep_svg=True):
    svg = path.with_suffix(".svg")
    svg.write_text(doc, encoding="utf-8")
    png = path.with_suffix(".png")
    if Path(CHROME).exists():
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=2", f"--window-size={int(w)},{int(hh)}",
                        f"--screenshot={png}", svg.as_uri()],
                       check=True, capture_output=True)
        if not keep_svg:
            svg.unlink()
    print(f"{png.relative_to(ROOT)}  {int(w)}×{int(hh)}")


if __name__ == "__main__":
    (OUT / "steps").mkdir(parents=True, exist_ok=True)
    render(OUT / "breadboard", *sheet_full())
    render(OUT / "breadboard_steps", *sheet_steps())
    for i in range(1, len(STEPS) + 1):
        render(OUT / "steps" / f"step{i}", *sheet_step(i), keep_svg=False)
