#!/usr/bin/env python3
"""基板のチェックのリストを PNG にする。テスターで見るのは電源を入れる前の最小限（壊れる所）だけで、
残りは XIAO をつないで boardtest（ピンのショートを調べるファーム）と fanctl で調べる（docs/perfboard.md の「導通チェック」「つないで調べる」）。

    python3 tools/perfboard_checklist.py                      まっさらなリスト
    python3 tools/perfboard_checklist.py --ok 1-3 --ng 4      結果を書き込む（OK に ✓、NG に ✗）

出力：docs/perfboard_checklist.svg / .png   リスト
      docs/perfboard_probe.svg / .png       ① の 1〜3 でテスターを当てる所（部品面から見た図）
      docs/perfboard_connect.svg / .png     ③ の 5・7・9 のつなぎ方（部品面から見た図）
      docs/perfboard_led.svg / .png         ボタンの LED が光らないときの切り分け（テスターのダイオードのモード）
      docs/perfboard_led_joint.svg / .png   LED の足と線のつながり（ブザー）
      docs/perfboard_button_led.svg / .png  はんだ付けの前のボタンの LED にテスターを当てる所
      docs/perfboard_button_swap.svg / .png ボタンの付け替え（裏で外す所、表で挿す向き）
      docs/perfboard_power.svg / .png       J1 で電源を入れたとき XIAO の 5V と J2 の 12V が来ているか（直流の V）
      docs/perfboard_supply.svg / .png      XIAO とファンを抜いて J1 から来る電圧を測る（直流の V）
"""
import sys

import perfboard_diagram as pd
from perfboard_diagram import (J1, J2, MM, OUT, P, R, R1, R3, ROWS, T, U1_BOT, U1_TOP, VIEW, all_pads, board, dot, parts,
                               ptext, render, svg_doc, tag, text_w)

PREP = [
    "テスターで見るのは ① と ② だけ。電源を入れたときに XIAO や LCD が壊れる所（当てる所は別の図）",
    "③ からは XIAO をつないで、ショートやつながりを私がシリアルと Wi-Fi で調べる",
    "結果は番号で教えてください（例：「1〜4 OK」）",
]

# (見出し, テスターのモードなど, [(すること, メモ)])
SECTIONS = [
    ("① テスター", "ブザー。XIAO は抜いたまま、ケーブルも全部外したまま", [
        ("黒を J1 の +12V に当てたまま、赤で XIAO のソケットの穴 14 個と J2 の PWM を順に触る",
         "どれも鳴り続けない。GND の穴で一瞬ピッと鳴ってすぐ止まるのは OK（C1 に電気がたまるだけ）"),
        ("黒を J1 の +5V に当てたまま、赤で XIAO のソケットの 5V 以外の穴 13 個を順に触る", "どれも鳴らない"),
        ("XIAO の 3V3 の穴 ↔ XIAO の GND の穴", "鳴らない"),
    ]),
    ("② AC アダプタの電圧", "直流の V", [
        ("アダプタを DC ジャックに挿して + と − の間を測る（J1 は基板に挿さない）", "13V くらいまでなら OK（C1 が 16V のため）"),
    ]),
    ("③ つないで調べる", "ここからは私が見る", [
        ("XIAO をソケットに挿し（USB が左）、USB で Mac につなぐ。LCD・ファン・J1 は挿さない",
         "ボタンはまだ押さない。私が試験用のファーム（boardtest）を書き込んで、XIAO の 11 本のピンのショートを調べる"),
        ("言われたらボタンを何回か押す", "押している間だけボタンの LED が光るか見る"),
        ("USB を抜いて LCD を挿し、USB を挿し直す", "画面に何が出たか教えてください（上から赤・緑・青、真ん中に白い四角と TEST が出るはず）"),
        ("私が fanctl を書き戻す", "LCD にいつもの画面が出るか見る"),
        ("USB を抜く。ファンを GND の印に合わせて挿し、最後に J1 を挿して電源を入れる",
         "私が Wi-Fi で回転数を見ながら、ファンの速さを変える"),
    ]),
]

# ① の 1〜3 でテスターを当てる所。(黒, [赤で触る所], {所: 図に添えるひとこと})
# 名前は XIAO のピン名（ソケットの穴）。J1・J2 は頭に付ける。LED+・LED− はボタンの LED の足（付け根に当てる）
SOCKET = U1_TOP + U1_BOT
SOCKET_NAMES = {n for n, _ in SOCKET}
LED_LEGS = {k: p for _, p, k in pd.SW1 if k.startswith("LED")}
HOLES = dict(SOCKET + [("J1 " + n, p) for n, p in J1] + [("J2 " + n, p) for n, p in J2]
             + [("R1 右の足", R1[1]), ("R3 左の足", R3[0]), ("R3 右の足", R3[1])] + list(LED_LEGS.items()))
PROBES = [
    ("J1 +12V", [n for n, _ in SOCKET] + ["J2 PWM"], {"GND": "一瞬ピッは OK"}),
    ("J1 +5V", [n for n, _ in SOCKET if n != "5V"], {"5V": "ここは飛ばす"}),
    ("GND", ["3V3"], {}),
]
TAG_STYLE = {"black": ("#111", "#fff", "#111"), "red": ("#fff", "#c62828", "#e53935"), None: ("#f2f2f2", "#aaa", "#ccc")}


def wrap(t, size, width):
    """幅に入るように折る。読点・閉じかっこ・空白のあとで折れればそこで"""
    lines, cur = [], ""
    for ch in t:
        if cur and text_w(cur + ch, size) > width:
            cut = max(cur.rfind(c) for c in "、。）） ") + 1
            if cut < len(cur) * 0.6:
                cut = len(cur)
            lines.append(cur[:cut])
            cur = cur[cut:]
        cur += ch
    return lines + [cur]


def parse(arg):
    """'1-10,12' → {1, …, 10, 12}"""
    out = set()
    for part in arg.replace("〜", "-").split(","):
        if "-" in part:
            a, b = part.split("-")
            out |= set(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def sheet(ok, ng):
    W = 900
    n_all = sum(len(items) for _, _, items in SECTIONS)
    s = [ptext(30, 46, "基板のチェック", 26, "#111", 700)]
    status = f"済み {len(ok | ng)} / {n_all}"
    if ng:
        status += f"　NG {len(ng)}（{'・'.join(map(str, sorted(ng)))}）"
    s.append(ptext(W - 30, 46, status, 17, "#b03a2e" if ng else "#2e7d32", 700, "end"))
    y = 82
    for t in PREP:
        s.append(ptext(34, y, "・" + t, 14, "#444"))
        y += 23
    no = 0
    for title, mode, items in SECTIONS:
        y += 22
        s.append(ptext(30, y, title, 19, "#111", 700))
        s.append(ptext(30 + text_w(title, 19) + 8, y, f"（{mode}）", 14, "#666"))
        y += 14
        for text, note in items:
            no += 1
            tl = wrap(text, 16, W - 104 - 34)
            nl = wrap(note, 13, W - 104 - 34) if note else []
            h = 34 + 22 * (len(tl) - 1) + 19 * len(nl)
            top = y
            if no in ng:
                s.append(f'<rect x="24" y="{top}" width="{W - 48}" height="{h}" rx="6" fill="#fde7e7"/>')
            elif no in ok:
                s.append(f'<rect x="24" y="{top}" width="{W - 48}" height="{h}" rx="6" fill="#eef6ee"/>')
            cy = top + 21
            s.append(ptext(62, cy + 5, str(no), 15, "#5a4a1a", 700, "end"))
            s.append(f'<rect x="72" y="{cy - 10}" width="20" height="20" rx="3" fill="#fff" stroke="#777" stroke-width="1.5"/>')
            if no in ok:
                s.append(f'<path d="M75,{cy} L80.5,{cy + 6} L90,{cy - 7}" fill="none" stroke="#2e7d32" stroke-width="3.2" '
                         f'stroke-linecap="round" stroke-linejoin="round"/>')
            if no in ng:
                s.append(f'<path d="M75,{cy - 7} L89,{cy + 7} M75,{cy + 7} L89,{cy - 7}" stroke="#d50000" stroke-width="3.2" '
                         f'stroke-linecap="round"/>')
            ink = "#b71c1c" if no in ng else "#777" if no in ok else "#111"
            for k, t in enumerate(tl):
                s.append(ptext(104, cy + 5 + 22 * k, t, 16, ink, 700 if no in ng else 400))
            for k, t in enumerate(nl):
                s.append(ptext(104, cy + 5 + 22 * (len(tl) - 1) + 20 + 19 * k, t, 13, "#777" if no in ok else "#555"))
            y += h + 2
    y += 20
    return svg_doc(W, y, "".join(s)), W, y


def black_mark(c, r):
    return dot(c, r, 0.44, "#111", "#fff", 0.07) + T(c, r + 0.02, "黒", 0.36, "#fff", 700)


def red_ring(c, r):
    return dot(c, r, 0.42, "none", "#fff", 0.22) + dot(c, r, 0.42, "none", "#ff3b30", 0.12)


def probe_scene(black, reds, notes, xiao=False):
    """部品面の図に、黒を当てる所（黒丸）と赤で触る所（赤い輪）を描く。xiao=False なら XIAO は抜いた所"""
    s = [f'<g opacity="0.7">{board(used=all_pads())}{parts(xiao=xiao)}</g>']
    (c0, r0), (c1, r1) = U1_TOP[0][1], U1_BOT[-1][1]
    if not xiao:
        w, hh = 21.0 * MM, 17.8 * MM
        cx, cy = (c0 + c1) / 2, (r0 + r1) / 2
        s.append(R(cx - w / 2, cy - hh / 2, w, hh, "none", "#2f7d32", 0.05, 0.3, ' stroke-dasharray="6,4"'))
        s.append(T(cx, cy, "XIAO は抜いておく", 0.34, "#2f7d32", 700))
    for name, (c, r) in HOLES.items():
        role = "black" if name == black else "red" if name in reds else None
        on_socket = name in SOCKET_NAMES
        if role is None and not on_socket:  # ソケットのほかは、当てる所だけ印を付ける
            continue
        if role == "black":
            s.append(black_mark(c, r))
        elif role == "red":
            s.append(red_ring(c, r))
        # 札はソケットの上の列・下の端の行・LED+（ボタンの下の段）は下に、ほかは上に
        dy = 0.68 if (on_socket and r == r0) or r == ROWS or name == "LED+" else -0.68
        label = name if on_socket or name[0] in "RL" else name.split(" ")[-1]  # 抵抗の足は「R3 右の足」のまま
        s.append(tag(c, r + dy, label, 0.32, *TAG_STYLE[role]))
        if name in notes:
            s.append(tag(c, r + dy * 1.72, notes[name], 0.3, "#fff8e1", "#6d4c00", "#e0c070"))
    return "".join(s)


# ③ の 5・7・9 のつなぎ方。(③ の中の何番目, [(札の場所, 札の文, 色, 囲む所)])
# 囲む所は (x0, y0, x1, y1)（部品面の座標）か None
BOX_J1 = (0.9, 0.55, 5.1, 3.05)
BOX_J2 = (2.35, 3.4, 6.65, 4.6)
BOX_LCD = (9.9, -0.1, 12.5, 9.1)
BOX_USB = (-0.3, 11.25, 1.3, 12.75)
TAG_ON, TAG_OFF, TAG_LAST, TAG_NO = (("#e8f5e9", "#1b5e20", "#43a047"), ("#f2f2f2", "#777", "#bbb"),
                                     ("#fff3e0", "#e65100", "#fb8c00"), ("#ffebee", "#c62828", "#e53935"))
CONNECT = [
    (0, [((4, 10.3), "XIAO を挿す（USB が左）", TAG_ON, None),
         ((2.45, 12), "USB で Mac へ", TAG_ON, BOX_USB),
         ((3, 0.2), "挿さない", TAG_OFF, BOX_J1),
         ((4.5, 5.05), "挿さない", TAG_OFF, BOX_J2),
         ((11.2, 9.6), "LCD は挿さない", TAG_OFF, BOX_LCD),
         ((12, 13.3), "まだ押さない", TAG_NO, None)]),
    (2, [((2.9, 12), "1 抜く → 3 挿し直す", TAG_LAST, BOX_USB),
         ((11.2, 9.6), "2 LCD を挿す", TAG_ON, BOX_LCD),
         ((3, 0.2), "挿さない", TAG_OFF, BOX_J1),
         ((4.5, 5.05), "挿さない", TAG_OFF, BOX_J2)]),
    (4, [((2.3, 12), "1 USB を抜く", TAG_NO, BOX_USB),
         ((4.5, 5.05), "2 ファンを挿す（GND を左）", TAG_ON, BOX_J2),
         ((3, 0.2), "3 最後に J1 を挿す", TAG_LAST, BOX_J1),
         ((11.2, 9.6), "LCD は挿したまま", TAG_ON, BOX_LCD)]),
]


def connect_scene(marks):
    """部品面の図に、挿す・挿さないの札を付ける"""
    s = [f'<g opacity="0.75">{board(used=all_pads())}{parts()}</g>']
    for _, _, (_, _, edge), box in marks:
        if box:
            bx0, by0, bx1, by1 = box
            s.append(R(bx0, by0, bx1 - bx0, by1 - by0, "none", edge, 0.08, 0.15, ' stroke-dasharray="6,4"'))
    for (x, y), t, style, _ in marks:
        s.append(tag(x, y, t, 0.3, *style))
    return "".join(s)


def panel_sheet(title, sub, legend, panels, footer=""):
    """基板の図を 3 つ横に並べる。panels は [(番号, すること, メモ, 図)]"""
    k = 0.85  # 基板の図の縮尺
    x0, y0, x1, y1 = VIEW
    pw, ph = (x1 - x0) * P * k, (y1 - y0 + 0.7) * P * k  # 下の列の番号が VIEW の外へ出る分を足す
    gap = 28
    W = 60 + len(panels) * pw + (len(panels) - 1) * gap
    s = [ptext(30, 46, title, 26, "#111", 700), ptext(30, 74, sub, 15, "#555"), legend]
    heads = [(wrap(text, 16, pw - 44), wrap(note, 13, pw - 44)) for _, text, note, _ in panels]
    head_h = max(22 * len(tl) + 19 * len(nl) for tl, nl in heads) + 14
    top = 138 if legend else 104
    for i, ((no, _, _, scene), (tl, nl)) in enumerate(zip(panels, heads)):
        px = 30 + i * (pw + gap)
        s.append(f'<rect x="{px - 8}" y="{top - 8}" width="{pw + 16}" height="{head_h + ph + 16}" rx="10" '
                 f'fill="none" stroke="#d6d0b8" stroke-width="1.5"/>')
        s.append(f'<circle cx="{px + 14}" cy="{top + 14}" r="14" fill="#5a4a1a"/>')
        s.append(ptext(px + 14, top + 20, str(no), 17, "#fff", 700, "middle"))
        for j, t in enumerate(tl):
            s.append(ptext(px + 40, top + 20 + 22 * j, t, 16, "#111"))
        for j, t in enumerate(nl):
            s.append(ptext(px + 40, top + 20 + 22 * (len(tl) - 1) + 21 + 19 * j, t, 13, "#555"))
        s.append(f'<g transform="translate({px - x0 * P * k:.1f},{top + head_h - y0 * P * k:.1f}) scale({k})">'
                 f'{scene}</g>')
    H = top + head_h + ph + (52 if footer else 24)
    if footer:
        s.append(ptext(30, H - 18, footer, 14, "#444"))
    return svg_doc(W, H, "".join(s)), W, H


def probe_sheet():
    legend = ('<circle cx="42" cy="104" r="11" fill="#111" stroke="#fff" stroke-width="2.5"/>'
              + ptext(42, 109, "黒", 13, "#fff", 700, "middle") + ptext(60, 109, "黒を当てたまま", 15, "#111", 700)
              + '<circle cx="202" cy="104" r="10" fill="none" stroke="#ff3b30" stroke-width="4"/>'
              + ptext(220, 109, "赤で順に触る（札が赤い所）", 15, "#111", 700))
    panels = [(i + 1, text, note, probe_scene(*probe)) for i, ((text, note), probe) in enumerate(zip(SECTIONS[0][2], PROBES))]
    return panel_sheet("テスターを当てる所（表から見た図）",
                       "テスターはブザー。XIAO は抜いたまま、ケーブルも全部外したまま。ソケットの穴にプローブを差し込む",
                       legend, panels,
                       "② の 4 は基板を使わない。DC ジャックに AC アダプタを挿して、ジャックの + と − の間を測る（J1 は基板に挿さない）")


def connect_sheet():
    first = sum(len(items) for _, _, items in SECTIONS[:2]) + 1  # ③ の最初の番号
    items = SECTIONS[2][2]
    panels = [(first + i, *items[i], connect_scene(marks)) for i, marks in CONNECT]
    return panel_sheet("つなぎ方（表から見た図）",
                       "札の番号の順に。USB と J1 は同時につながない（XIAO の 5V に、USB と降圧ボードの両方が入るため）",
                       "", panels)

# ボタンの LED が光らないとき（ボタンは数えられているのに光らない）。D6 → R3 → LED → GND のどこが切れているかを、
# テスターのダイオードのモードで A から順に見る。(すること, メモ, 黒, [赤])
LED_CHECK = [
    ("黒を J2 の GND に当てたまま、赤を XIAO の D6 の穴に当てる",
     "数字が 1.6〜2.3 くらい出て、ボタンの LED がうっすら光れば、基板は合っている（XIAO の D6 の足とソケットの当たりが悪い → XIAO を挿し直す）。"
     "数字が出ない（OL）なら B へ",
     "J2 GND", ["D6"]),
    ("黒を J2 の GND に当てたまま、赤を R3 の右の足に当てる",
     "数字が出て LED が光れば、LED の側は合っている。切れているのは D6 の穴から R3 までの間（線か R3 のはんだ）。OL なら C へ",
     "J2 GND", ["R3 右の足"]),
    ("B の逆。赤を J2 の GND、黒を R3 の右の足に当てる",
     "これで数字が出て LED が光るなら、LED が逆向き（ボタンが 180 度回って付いている）。A〜C どれも OL なら、LED の足か、LED の − と GND の間のはんだ",
     "R3 右の足", ["J2 GND"]),
    ("テスターの確かめ。赤を R1 の右の足（Q1 の B）、黒を J2 の GND に当てる",
     "ふつうのテスターなら 0.6〜0.7 くらい（トランジスタの B と E の間）。C で出た数字が LED として低すぎるのか、テスターの癖なのかを見分ける",
     "J2 GND", ["R1 右の足"]),
]


def led_sheet():
    legend = ('<circle cx="42" cy="104" r="11" fill="#111" stroke="#fff" stroke-width="2.5"/>'
              + ptext(42, 109, "黒", 13, "#fff", 700, "middle") + ptext(60, 109, "黒を当てる", 15, "#111", 700)
              + '<circle cx="172" cy="104" r="10" fill="none" stroke="#ff3b30" stroke-width="4"/>'
              + ptext(190, 109, "赤を当てる", 15, "#111", 700))
    panels = [(no, text, note, probe_scene(black, reds, {}))
              for no, (text, note, black, reds) in zip("ABCD", LED_CHECK)]
    return panel_sheet("ボタンの LED が光らないとき（表から見た図）",
                       "USB を抜いて XIAO も抜く。テスターはダイオードのモード（→|─ の印。ブザーと同じ所のこともある）。A から順に",
                       legend, panels)


def button_led_sheet():
    """はんだ付けの前のボタン（LS601-CR）の LED に、テスターを両向きで当てる図。横から見た図（mm を px に）"""
    k = 22  # 1mm の長さ（px）
    pw, gap = 430, 28
    W = 60 + 2 * pw + gap
    s = [ptext(30, 46, "予備のボタンの LED を調べる（はんだ付けの前に）", 26, "#111", 700),
         ptext(30, 74, "ダイオードのモード。細くてまっすぐな LED の足 2 本にだけ当てる（平たいスイッチの足には当てない）", 15, "#555")]
    top = 104
    for i, (red, text) in enumerate((("short", "赤を短い足、黒を長い足に当てる"), ("long", "赤を長い足、黒を短い足に当てる"))):
        px = 30 + i * (pw + gap)
        ph = 380
        s.append(f'<rect x="{px - 8}" y="{top - 8}" width="{pw + 16}" height="{ph}" rx="10" fill="none" stroke="#d6d0b8" stroke-width="1.5"/>')
        s.append(f'<circle cx="{px + 14}" cy="{top + 14}" r="14" fill="#5a4a1a"/>')
        s.append(ptext(px + 14, top + 20, str(i + 1), 17, "#fff", 700, "middle"))
        s.append(ptext(px + 40, top + 20, text, 16, "#111"))
        cx, by = px + pw / 2, top + 44 + 5.6 * k  # 体の下の面
        # キャップと体
        s.append(f'<rect x="{cx - 2.2 * k}" y="{by - 5.6 * k}" width="{4.4 * k}" height="{1.6 * k}" rx="8" fill="#e04848" stroke="#8a1c1c" stroke-width="2"/>')
        s.append(f'<rect x="{cx - 3 * k}" y="{by - 4 * k}" width="{6 * k}" height="{4 * k}" rx="4" fill="#2b2b2b" stroke="#000" stroke-width="2"/>')
        # LED の足。左が短い・右が長い（向きはどちらでもよい）
        for dx, ln, name in ((-2.8, 4.2, "short"), (2.8, 5.8, "long")):
            x = cx + dx * k
            s.append(f'<rect x="{x - 0.25 * k}" y="{by}" width="{0.5 * k}" height="{ln * k}" fill="#f2c94c" stroke="#8a6d12" stroke-width="1.5"/>')
            tip = by + ln * k
            label = "短い足" if name == "short" else "長い足"
            s.append(ptext(x, tip + 52, label, 15, "#5a4a1a", 700, "middle"))
            if name == ("short" if red == "short" else "long"):
                s.append(f'<circle cx="{x}" cy="{tip + 12}" r="13" fill="none" stroke="#fff" stroke-width="7"/>'
                         f'<circle cx="{x}" cy="{tip + 12}" r="13" fill="none" stroke="#ff3b30" stroke-width="4"/>')
                s.append(ptext(x + 22, tip + 17, "赤", 15, "#c62828", 700))
            else:
                s.append(f'<circle cx="{x}" cy="{tip + 12}" r="14" fill="#111" stroke="#fff" stroke-width="2.5"/>')
                s.append(ptext(x, tip + 17, "黒", 13, "#fff", 700, "middle"))
    H = top + 380 + 70
    s.append(ptext(30, H - 44, "数字が 1.6〜2V くらい出て、LED がうっすら光ったほうで、赤が当たっている足が +。もう一方は OL（数字が出ない）のはず", 15, "#111", 700))
    s.append(ptext(30, H - 20, "1 と 2 の数字と、光ったかどうかを教えてください", 15, "#444"))
    return svg_doc(W, H, "".join(s)), W, H


# ボタンの付け替え。基板の右下だけを大きく描く（部品面の座標。はんだ面は左右を入れ替えて切り出す）
SWAP_REGION = (8.6, 12.3, 14.75, 18.4)


def zoom(scene, region, w, x, y, bottom=False):
    """scene の region の所だけを、幅 w で (x, y) に置く。高さも返す"""
    x0, y0, x1, y1 = region
    if bottom:
        x0, x1 = pd.COLS + 1 - x1, pd.COLS + 1 - x0
    h = w * (y1 - y0) / (x1 - x0)
    return (f'<svg x="{x}" y="{y}" width="{w}" height="{h:.1f}" '
            f'viewBox="{x0 * P:.1f} {y0 * P:.1f} {(x1 - x0) * P:.1f} {(y1 - y0) * P:.1f}">{scene}</svg>'), h


def swap_scenes():
    top = (board(used=all_pads()) + parts()
           + tag(12, 16.47, "長い足（+）", 0.26, *TAG_ON) + tag(12, 13.55, "短い足（−）", 0.26, *TAG_OFF))
    bot = pd.scene("wiring")  # はんだ面（pd.scene の中で左右を入れ替え、終わると元に戻る）
    pd.side = "bottom"
    names = {"SW": "D4", "GND": "GND", "LED+": "LED+", "LED−": "LED−"}
    for _, (c, r), k in pd.SW1:
        bot += dot(c, r, 0.36, "none", "#ff3b30", 0.09)
        t = names.get(k, "空き")  # 札は輪の上に描き直す（はんだ面の図の札より分かりやすい名前で）
        bot += (tag(c, r - 0.42, t, 0.22, "#eeeeee", "#888", "#aaa") if t == "空き" else tag(c, r - 0.42, t, 0.24))
    pd.side = "top"
    return top, bot


def button_swap_sheet():
    pw, gap = 470, 28
    W = 60 + 2 * pw + gap
    top_s, bot_s = swap_scenes()
    panels = [
        ("1", "裏：古いボタンの 6 か所（赤い輪）のはんだを取って、ボタンを抜く",
         "古いボタンは傷んでいるので、こわして外してよい（本体を割って、足を 1 本ずつ温めて抜く）。ここには線が 4 本付いている"
         "（D4・GND・LED+ は R3 から・LED− は GND）。外れても、新しいボタンの足と一緒に付け直せばよい。裏から見た図なので左右が反対",
         bot_s, True),
        ("2", "表：新しいボタンを、長い足（+）を下（R3 の側）にして挿す",
         "LED の足は曲げない。スイッチの足は前と同じに曲げる（左右は内へ、上下は少し広げる）。LED の足は 1 本 3 秒以内で手早く付ける",
         top_s, False),
    ]
    heads = [(wrap(t, 16, pw - 44), wrap(n, 13, pw - 44)) for _, t, n, _, _ in panels]
    head_h = max(22 * len(tl) + 19 * len(nl) for tl, nl in heads) + 14
    s = [ptext(30, 46, "ボタンの付け替え", 26, "#111", 700),
         ptext(30, 74, "USB と XIAO は抜いたまま。基板の右下（ボタンのまわり）だけを大きくした図", 15, "#555")]
    top = 104
    ph = 0
    for i, ((no, _, _, scene, bottom), (tl, nl)) in enumerate(zip(panels, heads)):
        px = 30 + i * (pw + gap)
        svg, ph = zoom(scene, SWAP_REGION, pw, px, top + head_h, bottom)
        s.append(f'<rect x="{px - 8}" y="{top - 8}" width="{pw + 16}" height="{head_h + ph + 16:.1f}" rx="10" '
                 f'fill="none" stroke="#d6d0b8" stroke-width="1.5"/>')
        s.append(f'<circle cx="{px + 14}" cy="{top + 14}" r="14" fill="#5a4a1a"/>')
        s.append(ptext(px + 14, top + 20, no, 17, "#fff", 700, "middle"))
        for j, t in enumerate(tl):
            s.append(ptext(px + 40, top + 20 + 22 * j, t, 16, "#111"))
        for j, t in enumerate(nl):
            s.append(ptext(px + 40, top + 20 + 22 * (len(tl) - 1) + 21 + 19 * j, t, 13, "#555"))
        s.append(svg)
    H = top + head_h + ph + 76
    s.append(ptext(30, H - 44, "付けたら：XIAO は抜いたまま、テスターのダイオードのモードで、黒を J2 の GND、赤を R3 の右の足に当てる"
                   "", 15, "#111", 700))
    s.append(ptext(30, H - 20, "1.6〜2V くらい出て LED がうっすら光れば OK。そのあと XIAO を挿して USB をつなぐと、私がボタンと LED を見る", 15, "#444"))
    return svg_doc(W, H, "".join(s)), W, H


# LED の足の付け根に直に当てると光るのに、B（R3 の右の足と GND）で光らないとき。LED の足とはんだ面の線の間を、ブザーで見る
LED_JOINT = [
    ("黒を R3 の右の足、赤を LED の + の足の付け根（ボタンの下の段の真ん中）に当てる",
     "鳴れば OK。鳴らなければ、LED の + の足と R3 から来る線（はんだ面）のはんだがつながっていない → 付け直す",
     "R3 右の足", ["LED+"]),
    ("黒を J2 の GND、赤を LED の − の足の付け根（ボタンの上の段の真ん中）に当てる",
     "鳴れば OK。鳴らなければ、LED の − の足と GND の線（はんだ面）のはんだがつながっていない → 付け直す",
     "J2 GND", ["LED−"]),
    ("黒を R3 の左の足、赤を XIAO の D6 の穴に当てる",
     "鳴れば OK。鳴らなければ、D6 から R3 の左の足までの線のはんだ",
     "R3 左の足", ["D6"]),
]


def led_joint_sheet():
    legend = ('<circle cx="42" cy="104" r="11" fill="#111" stroke="#fff" stroke-width="2.5"/>'
              + ptext(42, 109, "黒", 13, "#fff", 700, "middle")
              + ptext(60, 109, "黒を当てる", 15, "#111", 700)
              + '<circle cx="172" cy="104" r="10" fill="none" stroke="#ff3b30" stroke-width="4"/>'
              + ptext(190, 109, "赤を当てる", 15, "#111", 700))
    panels = [(no, text, note, probe_scene(black, reds, {}))
              for no, (text, note, black, reds) in zip("EFG", LED_JOINT)]
    return panel_sheet("LED のつながりを調べる（表から見た図）",
                       "USB と XIAO は抜いたまま。テスターはブザー（導通）。LED の足の付け根は、ボタンと基板のすき間から当てる",
                       legend, panels)


# J1 で電源を入れたとき、XIAO の 5V と J2 の 12V が来ているかを、電源を入れたまま測る。
# (すること, メモ, 黒, [赤])
POWER_CHECK = [
    ("黒を XIAO の GND、赤を XIAO の 5V に当てる",
     "4.8〜5.2V なら OK。0V なら降圧ボードの 5V が来ていない。5.5V より高いときは、すぐ J1 を抜く",
     "GND", ["5V"]),
    ("黒を J2 の GND、赤を J2 の +12V に当てる（ファンは抜いたまま）",
     "12V くらいなら OK。0V に近いなら、12V が来ていない（ファンを挿しても回らない）",
     "J2 GND", ["J2 +12V"]),
]


def power_sheet():
    legend = ('<circle cx="42" cy="104" r="11" fill="#111" stroke="#fff" stroke-width="2.5"/>'
              + ptext(42, 109, "黒", 13, "#fff", 700, "middle") + ptext(60, 109, "黒を当てる", 15, "#111", 700)
              + '<circle cx="172" cy="104" r="10" fill="none" stroke="#ff3b30" stroke-width="4"/>'
              + ptext(190, 109, "赤を当てる", 15, "#111", 700))
    panels = [(no, text, note, probe_scene(black, reds, {}, xiao=True))
              for no, (text, note, black, reds) in zip("12", POWER_CHECK)]
    return panel_sheet("5V と 12V が来ているか（表から見た図）",
                       "テスターは直流の V。J1 を挿して電源を入れたまま。XIAO は挿したまま、XIAO の足の頭に当てる",
                       legend, panels,
                       "5V と GND は隣どうし。プローブの先が 2 本の足に同時に触れないように")


# J1 からの電圧を、XIAO とファンを抜いて測る（XIAO に 12V が入るのを避けるため）。(すること, メモ, 黒, [赤], {札})
SUPPLY_CHECK = [
    ("黒を J2 の GND に当てたまま、赤を XIAO のソケットの 5V の穴に差し込む",
     "4.8〜5.2V なら OK。12V くらいなら、J1 の線の +5V と +12V が入れ違っている",
     "J2 GND", ["5V"], {"5V": "5V くらい"}),
    ("黒は J2 の GND のまま、赤を J2 の +12V に当てる",
     "12V くらいなら OK。5V くらいなら入れ違い。数字が上がったり下がったりするなら、電源が入ったり切れたりしている",
     "J2 GND", ["J2 +12V"], {}),  # 札は J1 にかぶるので付けない
]


def supply_sheet():
    legend = ('<circle cx="42" cy="104" r="11" fill="#111" stroke="#fff" stroke-width="2.5"/>'
              + ptext(42, 109, "黒", 13, "#fff", 700, "middle") + ptext(60, 109, "黒を当てる", 15, "#111", 700)
              + '<circle cx="172" cy="104" r="10" fill="none" stroke="#ff3b30" stroke-width="4"/>'
              + ptext(190, 109, "赤を当てる", 15, "#111", 700))
    panels = [(no, text, note, probe_scene(black, reds, tags))
              for no, (text, note, black, reds, tags) in zip("12", SUPPLY_CHECK)]
    return panel_sheet("J1 から来る電圧（表から見た図）",
                       "J1 を抜き、XIAO とファンも抜いてから、J1 だけ挿して電源を入れる。テスターは直流の V。USB はつながない",
                       legend, panels,
                       "測り終わったら J1 を抜く。XIAO とファンは、電圧が合っていると分かるまで挿さない")


if __name__ == "__main__":
    args = sys.argv[1:]
    ok = parse(args[args.index("--ok") + 1]) if "--ok" in args else set()
    ng = parse(args[args.index("--ng") + 1]) if "--ng" in args else set()
    render(OUT / "perfboard_checklist", *sheet(ok - ng, ng))
    render(OUT / "perfboard_probe", *probe_sheet())
    render(OUT / "perfboard_connect", *connect_sheet())
    render(OUT / "perfboard_led", *led_sheet())
    render(OUT / "perfboard_led_joint", *led_joint_sheet())
    render(OUT / "perfboard_button_led", *button_led_sheet())
    render(OUT / "perfboard_button_swap", *button_swap_sheet())
    render(OUT / "perfboard_power", *power_sheet())
    render(OUT / "perfboard_supply", *supply_sheet())
