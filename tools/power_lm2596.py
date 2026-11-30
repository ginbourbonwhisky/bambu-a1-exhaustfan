"""降圧ボード（LM2596 の可変のモジュール）を 5.0V に合わせる所と、J1 のケーブルのつなぎ方の図

    python3 tools/power_lm2596.py

出力：docs/power_lm2596.svg / .png     5.0V に合わせる所と J1 のケーブルのつなぎ方
      docs/power_cable.svg / .png       J1 のケーブルの 3 本を、基板の側と降圧ボードの側でブザーで調べる
"""
from perfboard_diagram import OUT, ptext, render, svg_doc

C12, C5, CG = "#e53935", "#fb8c00", "#222"  # 線の色：+12V・+5V・GND

# 部品の場所（各パネルの左上からの px）
MOD = (120, 330, 320, 140)                   # 降圧ボード x, y, 幅, 高さ
PADS = {"OUT−": (138, 360), "OUT+": (138, 440), "IN−": (422, 360), "IN+": (422, 440)}
JACK = (430, 196, 90, 64)                    # DC ジャック
JACK_PLUS, JACK_MINUS = (450, 260), (500, 260)
J1 = (90, 210, 160, 46)                      # J1 のハウジング（表から見た向き）
J1_HOLES = {"+5V": 120, "GND": 170, "+12V": 220}


def wire(d, color):
    return (f'<path d="{d}" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round"/>'
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="5" stroke-linecap="round"/>')


def label(x, y, s, fill, ink, edge, size=13):
    w = len(s) * size * 0.62 + 14 if s.isascii() else len(s) * size + 14
    return (f'<rect x="{x - w / 2:.0f}" y="{y - 11}" width="{w:.0f}" height="22" rx="5" fill="{fill}" '
            f'stroke="{edge}" stroke-width="1.5"/>' + ptext(x, y + 5, s, size, ink, 700, "middle"))


def module(pot_mark):
    x, y, w, h = MOD
    s = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#1f5fa8" stroke="#123d7a" stroke-width="2"/>',
         f'<circle cx="250" cy="400" r="34" fill="#2b2b2b"/>', ptext(250, 405, "330", 13, "#ddd", 700, "middle"),
         f'<rect x="330" y="402" width="52" height="44" rx="3" fill="#111"/>',
         ptext(356, 428, "LM2596", 9, "#bbb", 700, "middle"),
         f'<rect x="290" y="338" width="62" height="26" rx="3" fill="#2a6fd6" stroke="#0d2f66" stroke-width="1.5"/>',
         f'<circle cx="303" cy="351" r="8" fill="#d4af37" stroke="#7a5d10" stroke-width="1.5"/>',
         f'<path d="M298,351 L308,351" stroke="#7a5d10" stroke-width="2"/>']
    for name, (px, py) in PADS.items():
        s.append(f'<circle cx="{px}" cy="{py}" r="10" fill="#d9b44a" stroke="#8a6d1a" stroke-width="2"/>')
        if px < 300:
            s.append(ptext(px + 18, py + 5, name, 13, "#fff", 700))
        else:  # IN の線は上から来るので、名前はボードの右の外に
            s.append(ptext(px + 26, py + 5, name, 13, "#123d7a", 700))
    if pot_mark:
        s.append('<circle cx="303" cy="351" r="15" fill="none" stroke="#ff3b30" stroke-width="3" stroke-dasharray="4,3"/>')
        s.append(label(303, 314, "このねじを回す", "#fff8e1", "#6d4c00", "#e0c070"))
    return "".join(s)


def jack():
    x, y, w, h = JACK
    s = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#555" stroke="#333" stroke-width="2"/>',
         f'<circle cx="{x + w / 2}" cy="{y + 26}" r="14" fill="#222" stroke="#888" stroke-width="2"/>',
         ptext(x + w / 2, y - 10, "DC ジャック", 13, "#333", 700, "middle")]
    for (px, py), t in ((JACK_PLUS, "+"), (JACK_MINUS, "−")):
        s.append(f'<rect x="{px - 6}" y="{py - 8}" width="12" height="12" fill="#c0c0c0" stroke="#666"/>')
        s.append(ptext(px, py - 14, t, 15, "#fff", 700, "middle"))
    return "".join(s)


def input_wires():
    (mx, my), (px, py) = PADS["IN−"], PADS["IN+"]
    return (wire(f"M{JACK_MINUS[0]},{JACK_MINUS[1]} C{JACK_MINUS[0]},310 {mx},300 {mx},{my}", CG)
            + wire(f"M{JACK_PLUS[0]},{JACK_PLUS[1]} C{JACK_PLUS[0]},330 396,350 396,395 S{px},420 {px},{py}", C12))


def j1_housing():
    x, y, w, h = J1
    s = [ptext(x + w / 2, y - 34, "J1 へ（基板に挿して表から見た向き）", 13, "#333", 700, "middle"),
         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="#f6f2e4" stroke="#8a8166" stroke-width="2"/>']
    for name, hx in J1_HOLES.items():
        s.append(f'<rect x="{hx - 9}" y="{y + 14}" width="18" height="18" rx="2" fill="#4a4a4a"/>')
        s.append(ptext(hx, y - 10, name, 12, "#333", 700, "middle"))
    return "".join(s)


def j1_wires():
    x, y, w, h = J1
    bot = y + h
    (ox, oy), (gx, gy) = PADS["OUT+"], PADS["OUT−"]
    h5, hg, h12 = J1_HOLES["+5V"], J1_HOLES["GND"], J1_HOLES["+12V"]
    return (wire(f"M{ox},{oy} L95,{oy} L95,290 C95,272 {h5},276 {h5},{bot - 10}", C5)
            + wire(f"M{gx},{gy} C{gx},300 {hg},310 {hg},{bot - 10}", CG)
            + wire(f"M{JACK_PLUS[0]},{JACK_PLUS[1]} C{JACK_PLUS[0]},305 {h12},300 {h12},{bot - 10}", C12)
            + label(95, 385, "+5V", "#fff3e0", "#e65100", C5) + label(160, 300, "GND", "#eee", "#111", CG)
            + label(335, 292, "+12V", "#ffebee", "#c62828", C12))


def probes():
    (bx, by), (rx, ry) = PADS["OUT−"], PADS["OUT+"]
    return (f'<circle cx="{bx}" cy="{by}" r="14" fill="#111" stroke="#fff" stroke-width="3"/>'
            + ptext(bx, by + 5, "黒", 13, "#fff", 700, "middle")
            + f'<circle cx="{rx}" cy="{ry}" r="15" fill="none" stroke="#fff" stroke-width="7"/>'
            + f'<circle cx="{rx}" cy="{ry}" r="15" fill="none" stroke="#ff3b30" stroke-width="4"/>'
            + label(rx, ry + 34, "5.0V にする", "#fff8e1", "#6d4c00", "#e0c070"))


PANELS = [
    ("1", "降圧ボードを 5.0V に合わせる",
     ["AC アダプタを DC ジャックに挿す。J1 は基板に挿さない",
      "テスターは直流の V。黒を OUT−、赤を OUT+ に当てたまま、ねじをゆっくり回す",
      "ねじは何十回も回せる型。10 回くらい回すまで数字が動かないこともある",
      "数字が上がったら、逆へ回す"],
     lambda: module(True) + jack() + input_wires() + probes()),
    ("2", "J1 のケーブルのつなぎ方",
     ["+12V は DC ジャックの +（IN+ と同じ所）から、GND は OUT−、+5V は OUT+ から",
      "今のケーブルとくらべて、違う所を直す"],
     lambda: module(False) + jack() + input_wires() + j1_housing() + j1_wires()),
]


def sheet():
    pw, ph, gap, lift = 600, 460, 28, 60  # lift：図を上へ寄せる分
    W, top = 60 + 2 * pw + gap, 100
    s = [ptext(30, 46, "降圧ボード（LM2596）の合わせ方とつなぎ方", 26, "#111", 700),
         ptext(30, 74, "このボードは出す電圧をねじで変える型。買ったときの電圧は決まっていないので、基板につなぐ前に 5.0V に合わせる", 15, "#555")]
    for i, (no, title, notes, draw) in enumerate(PANELS):
        px = 30 + i * (pw + gap)
        s.append(f'<rect x="{px - 8}" y="{top - 8}" width="{pw + 16}" height="{ph + 16}" rx="10" '
                 f'fill="none" stroke="#d6d0b8" stroke-width="1.5"/>')
        s.append(f'<circle cx="{px + 14}" cy="{top + 14}" r="14" fill="#5a4a1a"/>')
        s.append(ptext(px + 14, top + 20, no, 17, "#fff", 700, "middle"))
        s.append(ptext(px + 40, top + 20, title, 17, "#111", 700))
        for j, t in enumerate(notes):
            s.append(ptext(px + 40, top + 44 + 19 * j, t, 13, "#555"))
        s.append(f'<g transform="translate({px},{top - lift})">{draw()}</g>')
    H = top + ph + 52
    s.append(ptext(30, H - 18, "+ と − の並びはボードによって違う。ボードに印刷された IN+・IN−・OUT+・OUT− の文字で見分ける。"
                   "IN− と OUT− はボードの中でつながっている", 14, "#444"))
    return svg_doc(W, H, "".join(s)), W, H


# J1 のケーブルの 3 本が、端から端までつながっているか（ブザー）。(線, すること, 基板の側, 降圧ボードの側)
CABLE_CHECK = [
    ("+5V の線", "黒を降圧ボードの OUT+、赤を XIAO のソケットの 5V の穴に当てる", "5V", PADS["OUT+"]),
    ("GND の線", "黒を降圧ボードの OUT−、赤を J2 の GND に当てる", "J2 GND", PADS["OUT−"]),
    ("+12V の線", "黒を DC ジャックの +、赤を J2 の +12V に当てる", "J2 +12V", JACK_PLUS),
]


def black_dot(x, y):
    return (f'<circle cx="{x}" cy="{y}" r="15" fill="#111" stroke="#fff" stroke-width="3"/>'
            + ptext(x, y + 5, "黒", 13, "#fff", 700, "middle"))


def cable_sheet():
    from perfboard_checklist import probe_scene, wrap
    from perfboard_diagram import P, VIEW
    k = 0.75  # 基板の図の縮尺
    x0, y0, x1, y1 = VIEW
    pw, bh = (x1 - x0) * P * k, (y1 - y0 + 0.7) * P * k
    mh, gap, top = 330, 28, 104  # mh：降圧ボードの図の高さ（図の y 170〜500）
    W = 60 + 3 * pw + 2 * gap
    heads = [wrap(text, 15, pw - 44) for _, text, _, _ in CABLE_CHECK]
    head_h = 34 + 21 * max(len(h) for h in heads)
    s = [ptext(30, 46, "J1 のケーブルの線が切れていないか（表から見た図）", 26, "#111", 700),
         ptext(30, 74, "テスターはブザー。AC アダプタは抜く。J1 のケーブルは基板に挿したまま。XIAO とファンは抜いたまま", 15, "#555")]
    for i, ((name, _, red, (bx, by)), lines) in enumerate(zip(CABLE_CHECK, heads)):
        px = 30 + i * (pw + gap)
        s.append(f'<rect x="{px - 8}" y="{top - 8}" width="{pw + 16}" height="{head_h + bh + mh + 16}" rx="10" '
                 f'fill="none" stroke="#d6d0b8" stroke-width="1.5"/>')
        s.append(f'<circle cx="{px + 14}" cy="{top + 14}" r="14" fill="#5a4a1a"/>')
        s.append(ptext(px + 14, top + 20, str(i + 1), 17, "#fff", 700, "middle"))
        s.append(ptext(px + 40, top + 20, name, 17, "#111", 700))
        for j, t in enumerate(lines):
            s.append(ptext(px + 40, top + 44 + 21 * j, t, 15, "#333"))
        s.append(f'<g transform="translate({px - x0 * P * k:.1f},{top + head_h - y0 * P * k:.1f}) scale({k})">'
                 f'{probe_scene(None, [red], {})}</g>')
        dx, dy = px + (pw - 440) / 2 - 90, top + head_h + bh - 170
        s.append(f'<g transform="translate({dx:.1f},{dy:.1f})">{module(False)}{jack()}{input_wires()}'
                 f'{black_dot(bx, by)}</g>')
        s.append(ptext(px + pw / 2, top + head_h + bh + mh - 4, "降圧ボード（J1 のケーブルで基板とつながったまま）",
                       13, "#555", 700, "middle"))
    H = top + head_h + bh + mh + 60
    s.append(ptext(30, H - 22, "鳴り続ければ OK。鳴らない線は、切れているか（端子のかしめ・はんだ）、別の所につながっている", 15, "#444"))
    return svg_doc(W, H, "".join(s)), W, H


if __name__ == "__main__":
    render(OUT / "power_lm2596", *sheet())
    render(OUT / "power_cable", *cable_sheet())
