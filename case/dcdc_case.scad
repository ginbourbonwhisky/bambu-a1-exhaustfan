// 降圧ボード（LM2596 のモジュール）のケース
//
// 部品は 2 つ：base（下の箱）、lid（ふた）
// 書き出し（例）：OpenSCAD -D 'part="base"' -o dcdc_base.stl dcdc_case.scad
//   part は assembly / exploded / closed / base / lid / view_*（説明図用）
//   base・lid は刷る向きで出る（ふたは上の面が下）
//
// 片方の短い壁に DC ジャック（マルシン MJ-14/15）、もう片方の短い壁に J1 へ行く 3 本（5V・GND・12V）をまとめて通す穴 1 つ。
// 内側は 60×25×17.5mm。ジャックは壁のまん中、その両側の角に、ふたを留めるねじの柱（M3）。線の穴は奥に寄せる。
// 線の側はボードが壁の近くまで来て柱を立てられないので、ふたのツメを壁の内側のくぼみに引っ掛ける
// （ふたを斜めにしてツメを先に入れ、ジャックの側を下ろしてねじを締める）
// ボードは対角の取付穴 2 つ（Φ3）で、床から立てた柱に M3×6 のねじで留める
// （1 回目は柱が 1.5mm で下穴が浅く、ねじが効かなかった。2026-11-27 に柱を 4mm・Φ7 にした）
// ふたのねじの頭はザグリに沈める（2026-11-30。そのためにふたを 1.6mm から 4.4mm に厚くした。箱の形は変えていない）
//
// 座標：箱の内側の、ジャックの側・手前・床の上の面が原点。x はジャックから線の穴の方へ、
// y は奥、z は上。12V の線は、ボードの奥の溝を通って線の穴の側へ行く
// ボードの外形は出品ページの 43×21×14mm、取付穴と部品の位置は出品ページの写真から読んだ（2026-11-23）。
// 写真の向き（IN が左、IN+・OUT+ が上）で、上を奥にして置く。実物で測ったら下の数字を直す

part = "assembly";

$fn = 48;
E = 0.01;

// ---- 降圧ボード（LM2596 のモジュール） ----
MB_L = 43; MB_W = 21; MB_T = 1.6;   // 長さ・幅・基板の厚さ
MB_H = 14;                          // 裏に出た足の先から、いちばん高い部品（コンデンサ）の上まで（出品ページの高さ）
MB_PIN = 1.5;                       // 基板の裏に出た足とはんだ（目安）
MB_CLR = 0.4;                       // まわりのすき間
MB_HOLES = [[6.5, MB_W - 2.5], [MB_L - 6.5, 2.5]];  // 取付穴 Φ3（実物で確かめた）。位置はボードの IN の側・手前の角から。間隔 30×16
STAND = 4;                          // 床から基板の裏まで。柱の高さ（ねじが効く深さを取る）
POST_D = 7; POST_PILOT = 2.7;       // ボードを留める柱と、M3 のねじの下穴（PETG でも入れやすいよう少し太め）
POST_BOTTOM = 0.6;                  // 下穴の下に残す床（下穴の深さは 5mm。M3×6 で 4.4mm 効く。M3×8 は底を突き抜ける）

// ---- DC ジャック（マルシン MJ-14/15。図面 MJ14R） ----
JK_HOLE = 8.2;      // 取付穴（図面の参考寸法。M8×0.75）
JK_FLANGE = 10;     // 外に出るつば Φ10×4
JK_NUT = 11.6;      // 六角ナット（二面幅 10）の対角＋すき間
JK_IN = 12;         // 壁の内側から後ろの端子の先まで（ねじの側 8＋端子 1.9＋4.1−壁 2）
// ねじの長さが 4.5mm でナットが 2mm なので、壁は 2.5mm まで

// ---- J1 へ行く線の穴（3 本まとめて） ----
WIRE_D = 4;         // AWG22 の線（外径 1.6mm くらい）3 本で約 3.5mm

// ---- ケース ----
IL = 60; IW = 25; IH = 17.5;        // 内側の長さ・幅・高さ（床からふたの裏まで）
WALL = 2; FLOOR = 1.6; LID = 4.4;  // ふたはねじ頭のザグリの分だけ厚い
RO = 3;                             // 外の角の丸み
FIT = 0.25;                         // はめ合いのすき間
LIP = 1.2; LIP_H = 1.5;             // ふたの返し（壁の内側に入る）の厚さと高さ
JZ = 14;                            // ジャックの側の空き（ジャックの奥行き 12＋端子に線をはんだ付けする分）
OZ = IL - JZ - MB_L - 2 * MB_CLR;   // 線の穴の側の空き（2.2）
CH = IW - MB_W - 2 * MB_CLR;        // ボードの奥の、12V の線を通す溝の幅（3.2）
ZB = STAND; ZT = STAND + MB_T;      // 基板の裏・表
TOP = STAND + MB_H - MB_PIN;        // いちばん高い部品の上（16.5。ふたの裏まで 1mm）
MB_X0 = JZ + MB_CLR; MB_Y0 = MB_CLR;  // ボードの角（ジャックの側・手前）
assert(OZ >= 2 && CH >= 3 && IH - TOP >= 0.5, "ボードが入らない");

JK = [IW / 2, 8.75];                // ジャックの中心（y, z）。壁のまん中（ナットの上は返しの下まで 1.4mm）
WIRE = [IW - 6, 10.5];              // 線の穴の中心（y, z）。奥に寄せる、基板の表より上

// ふたのねじ：M3×12 を 2 本、ふたの上からジャックの側の角の柱にねじ込む（下穴の深さ 11mm に 10.6mm 効く）
SCREW_HOLE = 3.4; SCREW_PILOT = 2.5; BOSS_D = 6.5;
CB_D = 6.5; CB_DEPTH = 3;          // ねじ頭のザグリ（なべ・キャップの頭 Φ5.5・高さ 3mm まで沈む）。頭の下にふたが 1.4mm 残る
BOSSES = [[BOSS_D / 2 - 0.5, BOSS_D / 2 - 0.5], [BOSS_D / 2 - 0.5, IW - BOSS_D / 2 + 0.5]];  // 壁に 0.5mm 食い込ませる（面が接するだけだと形が閉じない）

// 線の側のツメ：返しを下へ伸ばした板の先に、外向きのツメ。線の側の壁の内側のくぼみに入る
TAB_Y = [2.5, 13.5];                // ツメの幅（y）。線の穴をよけて手前に
TONGUE = 3.6;                       // ツメを付ける板の長さ（ふたの裏から下へ）
TAB_OUT = 1; TAB_H = 1;             // ツメの出（壁に 0.75mm 掛かる）と高さ
TAB_Z = IH - TONGUE + 0.2;          // ツメの下の面
RC_DEPTH = 1;                       // くぼみの深さ（壁は 1mm 残る）。ツメの上に 0.7mm（ふたを 20° 傾けて入れる分）、下に 0.3mm 空ける


TXT = "Liberation Sans:style=Bold"; TXT_SIZE = 1.8; TXT_DEPTH = 0.4;  // 文字の高さは約 2.4mm

// ---- 形の道具 ----
module rbox(x0, y0, x1, y1, z0, z1, r) {
  translate([0, 0, z0]) linear_extrude(z1 - z0)
    offset(r = r) offset(delta = -r) translate([x0, y0]) square([x1 - x0, y1 - y0]);
}
// 壁の外の面に文字を刻む。face は "in"（ジャックの側、x = -WALL）か "out"（線の穴の側、x = IL + WALL）。
// 外から見て正しく読める向き
module engrave(face, y, z, s) {
  if (face == "in")
    translate([-WALL - E, y, z]) rotate([90, 0, -90]) mirror([0, 0, 1])
      linear_extrude(TXT_DEPTH + E) text(s, size = TXT_SIZE, font = TXT, halign = "center", valign = "center");
  else
    translate([IL + WALL + E, y, z]) rotate([90, 0, 90]) mirror([0, 0, 1])
      linear_extrude(TXT_DEPTH + E) text(s, size = TXT_SIZE, font = TXT, halign = "center", valign = "center");
}

// ---- 下の箱 ----
module base() {
  difference() {
    union() {
      difference() {
        rbox(-WALL, -WALL, IL + WALL, IW + WALL, -FLOOR, IH, RO);
        rbox(0, 0, IL, IW, 0, IH + 1, RO - WALL);
      }
      for (b = BOSSES) translate([b[0], b[1], -E]) cylinder(d = BOSS_D, h = IH + E);
      for (h = MB_HOLES) translate([MB_X0 + h[0], MB_Y0 + h[1], -E]) cylinder(d = POST_D, h = ZB + E);  // ボードの柱
    }
    // DC ジャックの穴
    translate([-WALL - 1, JK[0], JK[1]]) rotate([0, 90, 0]) cylinder(d = JK_HOLE, h = WALL + 2);
    // 上は文字が入らないので横に 2 段で
    engrave("in", JK[0] + JK_FLANGE / 2 + 3.4, JK[1] + 1.5, "DC");
    engrave("in", JK[0] + JK_FLANGE / 2 + 3.4, JK[1] - 1.5, "12V");
    // 線の穴
    translate([IL - 1, WIRE[0], WIRE[1]]) rotate([0, 90, 0]) cylinder(d = WIRE_D, h = WALL + 2);
    // ボードのねじの下穴（床の下に POST_BOTTOM 残す）。口はねじを立てやすいように面取り
    for (h = MB_HOLES) translate([MB_X0 + h[0], MB_Y0 + h[1], 0]) {
      translate([0, 0, -FLOOR + POST_BOTTOM]) cylinder(d = POST_PILOT, h = ZB + FLOOR);
      translate([0, 0, ZB - 0.6]) cylinder(d1 = POST_PILOT, d2 = POST_PILOT + 1.2, h = 0.6 + E);
    }
    // ふたのねじの下穴
    for (b = BOSSES) translate([b[0], b[1], IH - 11]) cylinder(d = SCREW_PILOT, h = 11 + E);
    // ふたのツメが入るくぼみ
    translate([IL - 1, TAB_Y[0] - 0.5, TAB_Z - 0.3]) cube([1 + RC_DEPTH, TAB_Y[1] - TAB_Y[0] + 1, TAB_H + 1]);
  }
}

// ---- ふた ----
module lid() {
  difference() {
    union() {
      rbox(-WALL, -WALL, IL + WALL, IW + WALL, IH, IH + LID, RO);
      difference() {  // 返し（角の柱の所はよける）
        rbox(FIT, FIT, IL - FIT, IW - FIT, IH - LIP_H, IH + E, 1);
        rbox(FIT + LIP, FIT + LIP, IL - FIT - LIP, IW - FIT - LIP, IH - LIP_H - 1, IH + 1, 0.5);
        for (b = BOSSES) translate([b[0], b[1], IH - LIP_H - 1]) cylinder(d = BOSS_D + 2 * FIT, h = LIP_H + 1);
      }
      // 線の側のツメ
      translate([IL - FIT - LIP, TAB_Y[0], IH - TONGUE]) cube([LIP, TAB_Y[1] - TAB_Y[0], TONGUE + E]);
      translate([IL - FIT - E, TAB_Y[0], TAB_Z]) cube([TAB_OUT + E, TAB_Y[1] - TAB_Y[0], TAB_H]);
    }
    for (b = BOSSES) translate([b[0], b[1], IH - 1]) cylinder(d = SCREW_HOLE, h = LID + 2);
    for (b = BOSSES) translate([b[0], b[1], IH + LID - CB_DEPTH]) cylinder(d = CB_D, h = CB_DEPTH + 1);  // ねじ頭のザグリ
  }
}

// ---- 図を描くためのボードとジャック（形はおおよそ） ----
module P(c, a = 1) color(c, a) children();

module board_mock() {
  translate([MB_X0, MB_Y0, 0]) {
    P("#1f5fa8") translate([0, 0, ZB]) difference() {
      cube([MB_L, MB_W, MB_T]);
      for (h = MB_HOLES) translate([h[0], h[1], -1]) cylinder(d = 3, h = MB_T + 2);
    }
    P("#d9b44a") for (p = [[1.6, 1.6], [1.6, MB_W - 1.6], [MB_L - 1.6, 1.6], [MB_L - 1.6, MB_W - 1.6]])
      translate([p[0] - 1.2, p[1] - 1.2, ZT]) cube([2.4, 2.4, 0.3]);                     // IN−・IN+・OUT−・OUT+ の端子
    P("#333333") translate([4.3, 10.7, ZT]) cylinder(d = 8, h = TOP - ZT);                  // 入力のコンデンサ 100µF
    P("#333333") translate([38.8, 10.4, ZT]) cylinder(d = 8, h = TOP - ZT);                  // 出力のコンデンサ 220µF
    P("#111111") translate([9.6, 11.8, ZT]) cube([10.4, 8.9, 4.5]);                      // LM2596（TO-263）
    P("#2b2b2b") translate([21, 0.8, ZT]) cube([12.3, 12.3, 7]);                         // コイル 470
    P("#2a6fd6") translate([23.4, 14.2, ZT]) cube([9.6, 6.6, 10]);                       // 半固定抵抗（電圧を合わせるねじ）
    P("#d4af37") translate([25.1, 18.1, ZT + 10]) cylinder(d = 2.2, h = 0.8);
    P("#9a9a9a") for (h = MB_HOLES) translate([h[0], h[1], ZT]) cylinder(d = 5.5, h = 2);  // ねじの頭
  }
}

module jack_mock() {
  translate([0, JK[0], JK[1]]) rotate([0, 90, 0]) {
    P("#202020") translate([0, 0, -WALL - 4]) cylinder(d = JK_FLANGE, h = 4);              // つば（外）
    P("#b0b0b0") cylinder(d = 7.9, h = 8 - WALL);                                          // ねじ
    P("#c8c8c8") cylinder(d = 11.5, h = 2, $fn = 6);                                       // ナット
    P("#c8c8c8") translate([-0.15, -2.25, 8 - WALL]) cube([0.3, 4.5, JK_IN - 8 + WALL]);   // 端子
  }
}

module assembly(lift = 0) {
  P("#d9d3c7") base();
  board_mock();
  jack_mock();
  translate([0, 0, lift]) P("#b9b2a4", lift > 0 ? 1 : 0.5) lid();
}

if (part == "base") base();
else if (part == "lid") translate([0, 0, IH + LID]) rotate([180, 0, 0]) lid();
else if (part == "exploded") assembly(22);
else if (part == "closed") { P("#d9d3c7") base(); jack_mock(); P("#b9b2a4") lid(); }
else if (part == "view_open") { P("#d9d3c7") base(); board_mock(); jack_mock(); }
else assembly();
