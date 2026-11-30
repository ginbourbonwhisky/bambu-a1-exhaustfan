#!/usr/bin/env python3
"""perfboard_diagram.py の配置と配線を確かめる。座標を変えたら図を作る前に走らせる。

    python3 tools/perfboard_check.py

NG       部品の重なり・はみ出し、ショート、つながっていない線、使うパッドの上を通る線、取付スペーサーに近い線、
         12V の穴の上下左右にある 3V3・5V・信号の穴（同じコネクタの中は別）、C1 の下に入る足
交差     別の線と交わるところ（被覆線なので可。少ないほどよい）
注意     パッドのすぐ横を通る線
寸法はおおよそ（穴いくつ分）: XH は端のピンから 0.96、背 0.93・前 1.34。TO-92 は幅 ±0.98。C1 はφ6.3。ねじ頭φ5.5、スペーサーφ6.4
"""
import itertools
import math
import perfboard_diagram as pd

def rect(x0, y0, x1, y1): return ("r", min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
def circ(x, y, r): return ("c", x, y, r)

def gap(a, b):
    """>0 なら離れている。<0 は重なり"""
    if a[0] == "c" and b[0] == "c":
        return math.dist(a[1:3], b[1:3]) - a[3] - b[3]
    if a[0] == "c": a, b = b, a
    if b[0] == "c":
        _, x0, y0, x1, y1 = a; _, cx, cy, r = b
        nx, ny = min(max(cx, x0), x1), min(max(cy, y0), y1)
        return math.dist((nx, ny), (cx, cy)) - r
    _, ax0, ay0, ax1, ay1 = a; _, bx0, by0, bx1, by1 = b
    dx = max(bx0 - ax1, ax0 - bx1); dy = max(by0 - ay1, ay0 - by1)
    if dx < 0 and dy < 0: return max(dx, dy)
    return math.hypot(max(dx, 0), max(dy, 0))

def span(pins):
    cs = [p[1][0] for p in pins]; rs = [p[1][1] for p in pins]
    return min(cs), min(rs), max(cs), max(rs)

def xh_fp(pins, back):
    c0, r0, c1, r1 = span(pins)
    if r0 == r1:
        y0, y1 = (r0 - 0.93, r0 + 1.34) if back == "u" else (r0 - 1.34, r0 + 0.93)  # 図と同じ: back 側が 0.93
        return rect(c0 - 0.96, y0, c1 + 0.96, y1)
    x0, x1 = (c0 - 0.93, c0 + 1.34) if back == "l" else (c0 - 1.34, c0 + 0.93)
    return rect(x0, r0 - 0.96, x1, r1 + 0.96)

def hdr_fp(pins, m=0.5, end=0.5):
    c0, r0, c1, r1 = span(pins)
    if r0 == r1: return rect(c0 - end, r0 - m, c1 + end, r0 + m)
    return rect(c0 - m, r0 - end, c0 + m, r1 + end)

def to92_fp(pins, flat):
    c0, r0, c1, r1 = span(pins)
    if c0 == c1:
        mid = (r0 + r1) / 2
        x0, x1 = (c0 - 1.0, c0 + 0.5) if flat == "r" else (c0 - 0.5, c0 + 1.0)
        return rect(x0, mid - 0.98, x1, mid + 0.98)
    mid = (c0 + c1) / 2
    y0, y1 = (r0 - 1.0, r0 + 0.5) if flat == "d" else (r0 - 0.5, r0 + 1.0)
    return rect(mid - 0.98, y0, mid + 0.98, y1)

def res_fp(a, b):
    (x1, y1), (x2, y2) = a, b
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    return rect(cx - 1.2, cy - 0.45, cx + 1.2, cy + 0.45) if y1 == y2 else rect(cx - 0.45, cy - 1.2, cx + 0.45, cy + 1.2)

L = pd.LAYOUT
sw = [p for n, p, _ in pd.SW1 if not n.startswith("LED")]
sx = sum(c for c, _ in sw) / 4; sy = sum(r for _, r in sw) / 4
FP = {  # 名前: (形, 低い部品か)
    "U1上ソケット": (hdr_fp(pd.U1_TOP), False), "U1下ソケット": (hdr_fp(pd.U1_BOT), False),
    "J1": (xh_fp(pd.J1, L["J1"]), False), "J2": (hdr_fp(pd.J2), False),
    "J3a": (xh_fp(pd.J3a, L["J3a"]), False), "J3b": (xh_fp(pd.J3b, L["J3b"]), False),
    "R1": (res_fp(*pd.R1), True), "R2": (res_fp(*pd.R2), True),
    "R3": (res_fp(*pd.R3), True),
    "SW1": (rect(min(min(c for c, _ in sw) - 0.16, sx - 1.32), sy - 1.32,
                 max(max(c for c, _ in sw) + 0.16, sx + 1.32), sy + 1.32), False),  # 体 6.7mm 角と足の、大きいほう
    "Q1": (to92_fp(pd.Q1, L["Q1"]), False),
    "C1": (circ((pd.C1[0][0] + pd.C1[1][0]) / 2, (pd.C1[0][1] + pd.C1[1][1]) / 2, 1.28), False),
    "ねじ上": (circ(*pd.MOUNT[0], 1.08), True), "ねじ下": (circ(*pd.MOUNT[1], 1.08), True),
}
PLUG = hdr_fp(pd.J2, 0.95, 0.6)
c0 = (pd.U1_TOP[0][1][0] + pd.U1_TOP[-1][1][0]) / 2
XIAO = rect(c0 - 4.13, pd.U1_TOP[0][1][1] - 0.5, c0 + 4.13, pd.U1_BOT[0][1][1] + 0.5)
ex0, ey0, ex1, ey1 = pd.EDGE
bad = []
for (n1, (f1, low1)), (n2, (f2, low2)) in itertools.combinations(FP.items(), 2):
    g = gap(f1, f2)
    if g < 0.02: bad.append(f"重なり {n1} × {n2}: {g:+.2f}")
for n, (f, low) in FP.items():
    if n == "J2": continue
    if not low and gap(PLUG, f) < 0: bad.append(f"ファンのプラグ × {n}: {gap(PLUG, f):+.2f}")
    if n.startswith("ねじ") or n.startswith("U1"): continue
    if not low and gap(XIAO, f) < 0: bad.append(f"XIAO の下 × {n}（背が高い）")
    if f[0] == "r" and (f[1] < ex0 or f[2] < ey0 or f[3] > ex1 or f[4] > ey1): bad.append(f"はみ出し {n}")

# ---- 配線 ----
pads = pd.all_pads(ids=True)
NET = pd.NETS
pad_net = {}
for net, names in NET.items():
    for nm in names:
        p = [k for k, v in pads.items() if v == nm]
        assert len(p) == 1, nm
        pad_net[p[0]] = net
allpins = {p for _, p in pd.U1_TOP + pd.U1_BOT} | set(pads)

key = lambda p: (round(p[0], 2), round(p[1], 2))
parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b): parent[find(a)] = find(b)

segs = []
for wi, (_, pts) in enumerate(pd.WIRES):
    for a, b in zip(pts, pts[1:]):
        segs.append((wi, a, b)); union(key(a), key(b))
        if a[0] != b[0] and a[1] != b[1]: bad.append(f"斜めの線 {a}→{b}")

def on_seg(p, a, b, strict=True):
    (px, py), (ax, ay), (bx, by) = p, a, b
    if abs((bx - ax) * (py - ay) - (by - ay) * (px - ax)) > 1e-6: return False
    if not (min(ax, bx) - 1e-6 <= px <= max(ax, bx) + 1e-6 and min(ay, by) - 1e-6 <= py <= max(ay, by) + 1e-6): return False
    return not strict or (key(p) != key(a) and key(p) != key(b))

verts = {key(p) for _, pts in pd.WIRES for p in pts}
for v in verts:
    for wi, a, b in segs:
        if on_seg(v, a, b): union(v, key(a))

def dseg(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    L2 = (bx - ax) ** 2 + (by - ay) ** 2
    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L2))
    return math.dist(p, (ax + t * (bx - ax), ay + t * (by - ay)))

groups = {}
for p, net in pad_net.items():
    if key(p) not in parent: bad.append(f"線がない {pads[p]}"); continue
    groups.setdefault(find(key(p)), set()).add(net)
for g, nets in groups.items():
    if len(nets) > 1: bad.append(f"ショート {sorted(nets)}")
for net in NET:
    gs = {find(key(p)) for p, n in pad_net.items() if n == net and key(p) in parent}
    if len(gs) > 1: bad.append(f"つながっていない {net}: {len(gs)} かたまり")

warn = []
for wi, a, b in segs:
    g = find(key(a))
    for p in allpins:
        if key(p) in verts and find(key(p)) == g: continue
        d = dseg(p, a, b)
        if d < 0.05: bad.append(f"使うパッドの上を通る {pd.WIRES[wi][0]} {a}→{b} @ {p} {pads.get(p, 'XIAO')}")
        elif d < 0.55 and (p in pads or p in {q for _, q in pd.U1_TOP + pd.U1_BOT}): warn.append(f"パッドに近い {pd.WIRES[wi][0]} {a}→{b} @ {p} {pads.get(p, 'XIAO')} d={d:.2f}")
    for m in pd.MOUNT:
        if dseg(m, a, b) < 1.45: bad.append(f"スペーサーに近い {pd.WIRES[wi][0]} {a}→{b}")

def inter(a, b, c, d):
    def o(p, q, r): return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = o(c, d, a), o(c, d, b), o(a, b, c), o(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4: return True
    return any(on_seg(p, *s, strict=False) for p, s in ((a, (c, d)), (b, (c, d)), (c, (a, b)), (d, (a, b))))

cross = []
for (w1, a, b), (w2, c, d) in itertools.combinations(segs, 2):
    if find(key(a)) == find(key(c)): continue
    if inter(a, b, c, d): cross.append(f"{pd.WIRES[w1][0]} {a}→{b} × {pd.WIRES[w2][0]} {c}→{d}")

# 12V の穴の上下左右に 3V3・5V・信号の穴を置かない（同じコネクタの中の並びは別）
xiao_names = {p: "XIAO " + n for n, p in pd.U1_TOP + pd.U1_BOT}
for p, net in pad_net.items():
    if net != "12V": continue
    for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        q = (p[0] + dc, p[1] + dr)
        if q not in allpins or pad_net.get(q) in ("12V", "GND"): continue
        nq = pads.get(q) or xiao_names.get(q, "?")
        if pads[p].split()[0] == nq.split()[0] and pads[p].startswith("J"): continue
        bad.append(f"12V の隣 {pads[p]} × {nq}")
# C1 の本体の円の中に、ほかの部品の足を置かない
cc = ((pd.C1[0][0] + pd.C1[1][0]) / 2, (pd.C1[0][1] + pd.C1[1][1]) / 2)
for p in allpins:
    if p in pd.C1: continue
    if math.dist(p, cc) < 1.28: bad.append(f"C1 の下に足 {pads.get(p) or xiao_names.get(p, '?')}")

tot = sum(math.dist(a, b) for _, a, b in segs)
print("NG:", *bad, sep="\n  ") if bad else print("NG: なし")
print(f"交差 {len(cross)}:", *cross, sep="\n  ")
print(f"注意 {len(warn)}:", *warn, sep="\n  ")
print(f"線の長さ合計 {tot:.1f} 穴分 / {len(pd.WIRES)} 本")
