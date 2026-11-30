// fanctl のケース（メイン基板 AE-D だけを入れる。LCD と降圧ボードは外）
//
// 部品は 2 つ：base（下の箱）、lid（ふた）
// 書き出し（例）：OpenSCAD -D 'part="base"' -o fanctl_base.stl fanctl_case.scad
//   part は assembly / exploded / closed / base / lid / sec_*（説明図用の断面）
//   base・lid は刷る向きで出る（ふたは上の面が下）
//
// 左（XIAO・J1・J2・C1・Q1）は XIAO に合わせて高く、右（ボタンと LCD のコネクタ J3a・J3b）は低くする。
// 右の低い所は、右の側と上が開いた溝（手前にボタン、奥に J3a・J3b）。ボタンは指で直接押す（押し棒は使わない）。
// 溝の底の板（低い所の板）の四角い穴から、ボタンは BTN_OUT 出る。J3a・J3b は板の穴から頭が出るので、上からプラグを挿せる
// 前・奥の細い壁は高いまま残す。ふたは上の面を下にして刷り、低い所の板の下にはサポートを付ける（まん中の仕切りはなくした）
// J1・J2 は高い所の穴から上へ出して、ケーブルはまっすぐ上へ。プラグは穴を通るので、ふたを開けずに抜き差しできる
// M3×12 を 2 本、箱の底から入れて基板の取付穴を通し、ふたの柱にねじ込む（基板とふたを一度に留める）
// （降圧ボードのケースの試し刷りで、M3 を PETG に直にねじ込むには 下穴 Φ2.7・効く深さ 5mm 以上・柱 Φ7 が要ると分かった）
//
// 座標：基板の左手前の角が原点。x は右、y は奥（基板の図の「上の端」が奥）、z は床の上の面が 0
// 部品の位置は tools/perfboard_diagram.py と同じ。ボタンの高さ 8mm とキャップの 8mm 角は実物で測った（2026-11-27・29）。
// （データシート LS601-CR は体 6mm 角・軸 4.5mm 角・軸の上まで 7.2mm だけで、キャップの寸法は載っていない）
// XIAO の高さはまだ目安（実物で測ったら XIAO_TOP を直す）

part = "assembly";

$fn = 48;
E = 0.01;

// ---- 基板 AE-D（36×47mm、穴 14 列×17 行、2.54mm） ----
BW = 36; BD = 47; BT = 1.6;
function hx(c) = (c - 1) * 2.54 + 1.49;           // 列 → x（半端な列も使う）
function hy(r) = BD - ((r - 1) * 2.54 + 3.18);    // 行（上の端から数える）→ y
STAND = 3.6;                // 床から基板の裏まで（はんだ面の足と線。取付穴のまわりは基板の裏から 2mm 空ける）
ZB = STAND;                 // 基板の裏
ZT = STAND + BT;            // 基板の表
HOLES = [[18, hy(1)], [18, hy(17)]];  // 取付穴 Φ3.2（奥・手前）。実物も 2 つ

// ---- 部品（高さは基板の表から） ----
XIAO_TOP = 15.2;            // XIAO のいちばん上（USB の口の上）。ソケット 8.5＋ピンの台 2.5＋XIAO の基板 1.0＋口 3.2（目安）
XIAO = [hx(4) - 10.5, hx(4) + 10.5, hy(15) - 1.28, hy(9) + 1.28];  // XIAO の本体（x0, x1, y0, y1）。21×17.8mm、左の端から 1.4mm 出る
USB = [hy(12), ZT + XIAO_TOP - 1.6];  // USB の口の中心（y, z）
BTN = [hx(12), hy(15)];     // ボタンの中心
BTN_TOP = 8;                // ボタンのいちばん上（実物で測った）
BTN_BODY = 6;               // ボタンの体（6mm 角）
BTN_CAP = 8;                // ボタンのキャップ（8mm 角。実物で測った）
R3_H = 3;                   // 寝かせた R3 の高さ（低い所の板の下に入る部品で、ボタンと J3 の次に高い）
J3_H = 7;                   // J3a・J3b（XH のヘッダ）の高さ。低い所の板の穴から頭が出る
Q1_X1 = hx(8) + 2.5;        // Q1（TO-92、平らな面が左）の丸い背中の右の端（足の列から 2.5mm と見る）

// ふたの穴をあけるコネクタ（x0, x1, y0, y1）。XH は基板の図と同じ外形
J1_BOX = [hx(2 - 0.96), hx(4 + 0.96), hy(2 + 0.93), hy(2 - 1.34)];  // J1（XH 3P。背中が手前）
FAN_PLUG = [10.6, 6.8];                                              // J2 に挿すファンのプラグ（横・奥行き。向きの出っぱりがどちらでも通る）
J2_BOX = [hx(4.5) - FAN_PLUG[0] / 2, hx(4.5) + FAN_PLUG[0] / 2, hy(4) - FAN_PLUG[1] / 2, hy(4) + FAN_PLUG[1] / 2];
J3_BOX = [hx(11 - 0.93), hx(11 + 1.34), hy(8 + 0.96), hy(1 - 0.96)];  // J3a（XH 5P）と J3b（XH 2P）。0.2mm しか離れていないので 1 つの穴（低い所の板）
PLUG_CLR = 0.7;             // 穴のまわりのすき間（刷ると穴は細めに出る）

// ---- ケース ----
WALL = 2; FLOOR = 1.6; LID = 1.6;
IX0 = -3.5; IX1 = BW + 0.6;     // 内側の左・右（左は XIAO の本体 1.4mm・USB の口 2.7mm が基板から出る分）
IY0 = -0.6; IY1 = BD + 0.6;     // 内側の手前・奥
TOP_CLR = 1.0;                  // XIAO の上からふたの裏まで（XIAO の高さが目安なので 1mm）
ZL = ZT + XIAO_TOP + TOP_CLR;   // ふたの裏（高い所）＝ 壁の上
RO = 3;                         // 外の角の丸み
FIT = 0.25;                     // はめ合いのすき間
LIP = 1.2; LIP_H = 2;           // ふたの返し（壁の内側に入る）の厚さと高さ
USB_W = 13.5; USB_B = USB[1] - 4;  // 左の壁の USB の切り欠き（幅と下の端）。上はふたまで抜ける

// ---- 右の低い所（右の側と上が開いた溝。手前にボタン、奥に J3a・J3b） ----
BTN_OUT = 1.5;              // 低い所の板の上に、ボタンが出る長さ
BTN_HOLE = 9;               // 板の四角い穴（キャップ 8mm 角のまわりに 0.5mm ずつ）
STEP_T = 1.6;               // 段の壁の厚さ
ZLOW = ZT + BTN_TOP - BTN_OUT - LID;  // 低い所の板の裏 ＝ その所の壁の上
NXA = XIAO[1] + 0.5;        // 溝の左の壁の外の面・手前（XIAO の本体の右の端から 0.5mm）
NXB = Q1_X1 + 0.5;          // 溝の左の壁の外の面・奥（Q1 の背中から 0.5mm）
NYD = J3_BOX[2] - PLUG_CLR; // 左の壁の段の奥の面（ここより奥は NXB。J3b の穴の手前の縁）

// ---- ねじ：M3×12 を 2 本。箱の底から入れて基板を通し、ふたの柱にねじ込む ----
SCREW_L = 12;
SCREW_HOLE = 3.6;           // 箱の通し穴（刷ると細めに出るので太め）
HEAD_D = 6.4; HEAD_DEPTH = 2.6;  // ねじ頭（なべ Φ5.5・高さ 2.4 まで）を底に沈める穴
ROOT_D = 8.4;               // 台の根元（ねじ頭の穴のまわり）。上の端は基板の裏から 2mm 下（はんだ面の足と線をよける）
BOSS_D = 5.5;               // 基板の裏に当たる台（取付穴のまわりの空き Φ5.5 に収める）
COL_D = 7; PILOT = 2.7;     // ふたの柱と下穴（PETG に直にねじ込む）
COL_LOW_D = 6; COL_LOW_H = 3.2;  // 手前の柱の根元は細く（すぐ右の R3 の足をよける）
XIAO_CLR = 0.6;             // 手前の柱と XIAO のすき間（柱の XIAO の側は平らに削る）
Z_SEAT = -FLOOR + HEAD_DEPTH;    // ねじ頭の座
ROOT_TOP = ZB - 2;
BITE = Z_SEAT + SCREW_L - ZT;    // ふたの柱に効く深さ

assert(BITE >= 5, "ねじがふたの柱に 5mm 効かない");
assert(ROOT_TOP - Z_SEAT >= 0.6, "ねじ頭の穴の上が薄い");
assert(ZLOW >= ZT + R3_H + 0.5, "低い所の板が R3 に当たる");
assert(ZLOW + LID <= ZT + J3_H, "J3 の頭が低い所の板から出ない");
assert(BTN_HOLE >= BTN_CAP + 0.6, "板の穴がボタンのキャップに当たる");
assert(BTN[0] - BTN_HOLE / 2 >= NXA + STEP_T + 1, "板の穴が左の壁にかかる");
assert(BTN[1] - BTN_HOLE / 2 >= IY0 + FIT + LIP + 1, "板の穴が手前の返しにかかる");
assert(J3_BOX[0] - (NXB + STEP_T) >= 0.5, "J3 が奥の溝の左の壁に当たる");
assert(HOLES[1][1] + COL_LOW_D / 2 <= XIAO[2] - XIAO_CLR, "手前の柱が XIAO に当たる");

// ---- 形の道具 ----
module rbox(x0, y0, x1, y1, z0, z1, r) {
  translate([0, 0, z0]) linear_extrude(z1 - z0)
    offset(r = r) offset(delta = -r) translate([x0, y0]) square([x1 - x0, y1 - y0]);
}
// 低い所の範囲（平面で、手前は x ≥ NXA、奥は x ≥ NXB）を z0〜z1 で
module low_xy(z0, z1) translate([0, 0, z0]) linear_extrude(z1 - z0) {
  translate([NXA, IY0 - WALL - 1]) square([IX1 + WALL + 1 - NXA, NYD - (IY0 - WALL - 1)]);
  translate([NXB, NYD - 1]) square([IX1 + WALL + 1 - NXB, IY1 + WALL + 1 - (NYD - 1)]);
}
module usb_cut(z1) {  // USB の切り欠き（下の角は丸く、上は z1 まで）。ふたの返しも切る
  translate([IX0 - WALL - E, USB[0] - USB_W / 2, USB_B]) rotate([90, 0, 90]) linear_extrude(WALL + FIT + LIP + 2 * E)
    offset(r = 1.5) offset(delta = -1.5) square([USB_W, z1 - USB_B + 3]);
}

// 箱とふたを合わせた殻。中の空きは、高い所は ZL まで、低い所は ZLOW まで
module shell() {
  difference() {
    rbox(IX0 - WALL, IY0 - WALL, IX1 + WALL, IY1 + WALL, -FLOOR, ZL + LID, RO);
    difference() {
      rbox(IX0, IY0, IX1, IY1, 0, ZL, RO - WALL);
      low_xy(ZLOW, ZL + 1);
    }
    // 低い所の上の溝（右へ抜ける）。左は段の付いた壁、前・奥は細い壁が残る
    translate([NXA + STEP_T, IY0, ZLOW + LID]) cube([IX1 + WALL + 1 - NXA - STEP_T, NYD - STEP_T - IY0, ZL]);
    translate([NXB + STEP_T, NYD - STEP_T, ZLOW + LID]) cube([IX1 + WALL + 1 - NXB - STEP_T, IY1 - NYD + STEP_T, ZL]);
    translate([BTN[0] - BTN_HOLE / 2, BTN[1] - BTN_HOLE / 2, ZLOW - 1]) cube([BTN_HOLE, BTN_HOLE, LID + 2]);
  }
}
// 箱とふたの分かれ目より下（高い所は ZL、低い所は ZLOW）
module below() difference() {
  translate([-50, -50, -50]) cube([150, 150, 50 + ZL]);
  low_xy(ZLOW, ZL + 1);
}

// ---- 下の箱 ----
module base() {
  difference() {
    union() {
      intersection() { shell(); below(); }
      for (h = HOLES) translate([h[0], h[1], 0]) {
        translate([0, 0, -E]) cylinder(d = ROOT_D, h = ROOT_TOP + E);
        cylinder(d = BOSS_D, h = ZB);
      }
    }
    for (h = HOLES) translate([h[0], h[1], -FLOOR - E]) {
      cylinder(d = SCREW_HOLE, h = FLOOR + ZB + 2 * E);
      cylinder(d = HEAD_D, h = HEAD_DEPTH + E);
    }
    usb_cut(ZL);
  }
}

// ---- ふた ----
module lip() {  // 返し：高い所は ZL の下、低い所は ZLOW の下に、壁の内側に沿って
  module ring(z0) translate([0, 0, z0]) linear_extrude(LIP_H) difference() {
    offset(r = 1) offset(delta = -1) translate([IX0 + FIT, IY0 + FIT]) square([IX1 - IX0 - 2 * FIT, IY1 - IY0 - 2 * FIT]);
    offset(r = 0.5) offset(delta = -0.5) translate([IX0 + FIT + LIP, IY0 + FIT + LIP]) square([IX1 - IX0 - 2 * (FIT + LIP), IY1 - IY0 - 2 * (FIT + LIP)]);
  }
  difference() { ring(ZL - LIP_H); low_xy(-10, 100); }
  intersection() { ring(ZLOW - LIP_H); low_xy(-10, 100); }
}
module columns() {  // ねじを受ける柱（下の端で基板を押さえる）
  intersection() {
    union() {
      translate([HOLES[0][0], HOLES[0][1], ZT]) cylinder(d = COL_D, h = ZL - ZT + E);
      translate([HOLES[1][0], HOLES[1][1], ZT]) {
        cylinder(d = COL_LOW_D, h = COL_LOW_H + E);
        intersection() {
          translate([0, 0, COL_LOW_H]) cylinder(d = COL_D, h = ZL - ZT - COL_LOW_H + E);
          translate([-COL_D, -COL_D, 0]) cube([2 * COL_D, COL_D + XIAO[2] - XIAO_CLR - HOLES[1][1], ZL]);
        }
      }
    }
    rbox(IX0 + 0.3, IY0 + 0.3, IX1 - 0.3, IY1 - 0.3, 0, ZL + 1, 0.5);
  }
}
module lid() {
  difference() {
    union() {
      difference() { shell(); below(); }
      lip();
      columns();
    }
    for (p = [J1_BOX, J2_BOX]) rbox(p[0] - PLUG_CLR, p[2] - PLUG_CLR, p[1] + PLUG_CLR, p[3] + PLUG_CLR, ZL - LIP_H - 1, ZL + LID + 1, 1);
    rbox(NXB + STEP_T, NYD, J3_BOX[1] + PLUG_CLR, IY1 - FIT, ZLOW - LIP_H - 1, ZLOW + LID + 1, 1);  // J3（低い所の板）。奥は返しごと切る
    usb_cut(ZL + LID + 1);
    for (h = HOLES) translate([h[0], h[1], ZT - E]) {
      cylinder(d = PILOT, h = ZL - 1 - ZT);
      cylinder(d1 = PILOT + 1.2, d2 = PILOT, h = 0.6 + E);  // 口の面取り（ねじを立てやすく）
    }
  }
}

// ---- 図を描くための基板と部品（形はおおよそ） ----
module P(c, a = 1) color(c, a) children();

module board_mock() {
  P("#2f7d3a") translate([0, 0, ZB]) difference() {
    cube([BW, BD, BT]);
    for (h = HOLES) translate([h[0], h[1], -1]) cylinder(d = 3.2, h = BT + 2);
  }
  P("#303030") for (r = [9, 15]) translate([hx(4) - 8.89, hy(r) - 1.27, ZT]) cube([17.78, 2.54, 8.5]);    // ソケット
  P("#1e5aa8") translate([XIAO[0], XIAO[2], ZT + 11]) cube([XIAO[1] - XIAO[0], XIAO[3] - XIAO[2], 1]);  // XIAO
  P("#b8b8b8") translate([hx(4) - 0.5, USB[0] - 6, ZT + 12]) cube([10, 12, 2.5]);                         // シールド
  P("#d0d0d0") translate([-2.7, USB[0] - 4.47, USB[1] - 1.6]) cube([7.3, 8.94, 3.2]);                     // USB の口
  for (p = [J1_BOX, J3_BOX]) P("#f4f1ea") translate([p[0], p[2], ZT]) cube([p[1] - p[0], p[3] - p[2], 7]);  // XH
  P("#202020") translate([J2_BOX[0], J2_BOX[2], ZT + 2.5]) cube([J2_BOX[1] - J2_BOX[0], J2_BOX[3] - J2_BOX[2], 12.5]);  // ファンのプラグ
  P("#202020") translate([hx(8) - 1.2, hy(5) - 2.3, ZT + 3]) cube([3.6, 4.6, 5]);                         // Q1
  P("#283593") translate([(hx(2) + hx(3)) / 2, hy(7), ZT]) cylinder(d = 6.3, h = 12);                     // C1
  for (r = [[4, 8, 8], [5, 9, 7], [9, 13, 17]])                                                            // R1・R2・R3
    P("#d9b48f") translate([(hx(r[0]) + hx(r[1])) / 2 - 3.15, hy(r[2]), ZT + 1.15]) rotate([0, 90, 0]) cylinder(d = 2.3, h = 6.3);
  P("#f0f0f0") translate([BTN[0] - BTN_BODY / 2, BTN[1] - BTN_BODY / 2, ZT + 1]) cube([BTN_BODY, BTN_BODY, 3.5]);  // ボタン（1mm 浮く）
  P("#e53935") translate([BTN[0] - BTN_CAP / 2, BTN[1] - BTN_CAP / 2, ZT + 5]) cube([BTN_CAP, BTN_CAP, BTN_TOP - 5]);  // キャップ（下の端は目安）
}

// ねじ（図だけ）
module screws() P("#8a8a8a") for (h = HOLES) translate([h[0], h[1], Z_SEAT]) {
  translate([0, 0, -2.4]) cylinder(d = 5.5, h = 2.4);
  cylinder(d = 3, h = SCREW_L);
}

module assembly(lift = 0) {
  P("#d9d3c7") base();
  board_mock();
  translate([0, 0, lift]) P("#9fb8c4", lift > 0 ? 1 : 0.55) lid();
}

// 断面（説明図用。2D で書き出す）：sec_btn_* はボタンの中心を通る左右の面を前から、sec_screw_* はねじを通る前後の面を右から
module sec_btn() projection(cut = true) rotate([-90, 0, 0]) translate([0, -BTN[1], 0]) children();
module sec_screw() projection(cut = true) rotate([0, 90, 0]) translate([-HOLES[0][0], 0, 0]) children();

if (part == "base") base();
else if (part == "lid") translate([0, 0, ZL + LID]) rotate([180, 0, 0]) lid();
else if (part == "sec_btn_base") sec_btn() base();
else if (part == "sec_btn_lid") sec_btn() lid();
else if (part == "sec_btn_board") sec_btn() board_mock();
else if (part == "sec_screw_base") sec_screw() base();
else if (part == "sec_screw_lid") sec_screw() lid();
else if (part == "sec_screw_board") sec_screw() board_mock();
else if (part == "sec_screw_screws") sec_screw() screws();
else if (part == "exploded") assembly(24);
else if (part == "closed") { P("#d9d3c7") base(); board_mock(); P("#9fb8c4") lid(); }
else assembly();
