# bambu-a1-exhaustfan（fanctl）

Bambu Lab A1 mini の排気ファンを、プリンターの温度に合わせて自動で回す装置。
XIAO ESP32C3 が Wi-Fi でプリンター（LAN の MQTT）からノズルとベッドの温度を読み、120mm の 4 ピン PWM ファンの速さを決める。プラスチックを溶かしている間は強く、印刷が終わっても冷めるまでは弱く回す。

プリンターの温度や状態を読むだけで、プリンターを操作することはない。動作を確かめたのは A1 mini（A1 も同じ MQTT のはずだが、確かめていない）。

![メイン基板のケース](case/fanctl_overview.png)

## できること

| 機能 | 中身 |
|---|---|
| 自動（AUTO） | ノズル 170℃ 以上 → **強**（初期値 70%）。ノズル 60℃ 以上かベッド 40℃ 以上 → **弱**（初期値 40%）。それより下 → 止める。段を下げるときは境目より 2℃ 下で。プリンターとつながらないまま 15 分たったら止める |
| ボタン | 短く押すたびに 弱 30% → 中 60% → 強 100% → 止める。1 秒長押しで自動に戻る。ファンが回っている間はボタンの LED が光る |
| Web | スマホやパソコンのブラウザで `http://fanctl.local/`。回転数・温度・印刷の進み具合を見て、モードと強・弱の速さを変えられる |
| Wi-Fi で書き換え | 一度 USB で書き込んだあとは、ケースに入れたまま Wi-Fi でファームを書き換えられる |
| LCD（なくてもよい） | 1.3 インチ LCD に回転数・モード・印刷の進み具合を出す |

設定（モード・強・弱の速さ）は XIAO の中に保存され、電源を切っても残る。

## 全体の構成

```
12V AC アダプタ
  │
  ▼
┌ 電源の箱 ───────────────────┐
│ DC ジャック → 降圧ボード LM2596（5.0V） │
└─────────────┬───────────────┘
              │ J1 のケーブル（+5V・GND・+12V）
              ▼
┌ メイン基板の箱 ─────────────────────────┐
│ XIAO ESP32C3、トランジスタ・抵抗、LED 付きボタン │
└──────┬───────────────┬──────────┘
       │ J2            │ J3a・J3b（なくてもよい）
       ▼               ▼
  120mm ファン         LCD

XIAO ⇄ Wi-Fi ⇄ Bambu Lab A1 mini（LAN の MQTT。温度と状態を読むだけ）
XIAO ⇄ Wi-Fi ⇄ スマホ（http://fanctl.local/）
```

## 部品

| 部品 | 型番など | 数 |
|---|---|---|
| マイコン | Seeed Studio XIAO ESP32C3 | 1 |
| ファン | ARCTIC P12 Pro PST（120mm・4 ピン PWM・12V 0.33A） | 1 |
| 基板 | 秋月 AE-D ユニバーサル基板（36×47mm） | 1 |
| Q1 | NPN トランジスタ 2SC2120Y | 1 |
| R1・R2 | 4.7kΩ | 2 |
| R3 | 330Ω | 1 |
| C1 | 100µF 16V 電解コンデンサ | 1 |
| SW1 | LED 付きタクトスイッチ 赤 LS601-CR/withCAP（秋月 113870） | 1 |
| J1・J3a・J3b | JST XH のポストとハウジング 3P・5P・2P | 各 1 |
| J2 | ピンヘッダ 1×4 | 1 |
| – | ピンソケット 1×7（XIAO を挿す） | 2 |
| 降圧ボード | LM2596 の可変モジュール（OUT を 5.0V に合わせる） | 1 |
| DC ジャック | マルシン MJ-14/15（パネル取付） | 1 |
| 電源 | 12V AC アダプタ（スイッチング式。1A あれば十分） | 1 |
| LCD（なくてもよい） | 1.3 インチ IPS 240×240 ST7789（7 ピン SPI、CS なし） | 1 |
| ねじ | M3×12（メイン基板の箱 2・電源の箱 2）、M3×6（電源の箱 2） | 6 |
| – | 被覆線（J1 のケーブルは AWG22 くらい）、両面テープ（箱を置く所に） | 少し |

## 回路図

![回路図](docs/schematic.png)

| XIAO | GPIO | つなぐ所 |
|---|---|---|
| D1 | 3 | LCD の DC |
| D2 | 4 | LCD の SDA |
| D3 | 5 | LCD の SCL |
| D4 | 6 | ボタン（押すと GND） |
| D6 | 21 | R3 330Ω → ボタンの LED |
| D7 | 20 | ファンの TACH（R2 4.7kΩ で 3V3 へ引き上げ） |
| D10 | 10 | R1 4.7kΩ → Q1 のベース。Q1 のコレクタがファンの PWM |
| 5V | – | J1 の +5V（降圧ボードから） |
| D0・D5・D8・D9 | – | つながない |

- ファンの PWM はファンの中で引き上げられている。Q1 がオンで LOW になる（信号が反対になる）ので、ファームで反対にして出している
- 回路の細かいことは [SPEC.md](SPEC.md) の §3・§4

## 基板

秋月 AE-D に、線が交わらないように並べた。部品の場所、はんだ面の線、ボタンの付け方、導通チェック、電源を入れて調べる順番は [docs/perfboard.md](docs/perfboard.md)。

| 部品面（上から） | はんだ面（裏返した図。左右が反対） |
|---|---|
| ![部品面](docs/perfboard_parts.png) | ![はんだ面](docs/perfboard_wiring.png) |

降圧ボードは、基板につなぐ前に OUT を 5.0V に合わせる（[docs/power_lm2596.png](docs/power_lm2596.png)）。買ったときの電圧は決まっていない。

## ケース

OpenSCAD で設計し、A1 mini と PETG で刷った。どちらもサポートなしで刷れる向きの STL を入れてある（メイン基板の箱のふただけ、低い所の板の下にサポートが要る）。

| 箱 | 中身 | ファイル |
|---|---|---|
| メイン基板の箱 | 基板だけを入れる。XIAO の所は高く、ボタンと LCD のコネクタの所は低い（ボタンは指で直に押す）。J1・J2 はふたの穴から上へ出るので、ふたを開けずに抜き挿しできる。USB-C は左の壁から挿せる | [fanctl_case.scad](case/fanctl_case.scad)・[fanctl_base.stl](case/fanctl_base.stl)・[fanctl_lid.stl](case/fanctl_lid.stl)・[fanctl_a1mini.gcode.3mf](case/fanctl_a1mini.gcode.3mf)・[全体図](case/fanctl_overview.png) |
| 電源の箱 | 降圧ボード（LM2596）と DC ジャック。J1 へ行く 3 本は 1 つの穴からまとめて出す。ふたのねじの頭はザグリに沈む | [dcdc_case.scad](case/dcdc_case.scad)・[dcdc_base.stl](case/dcdc_base.stl)・[dcdc_lid.stl](case/dcdc_lid.stl)・[dcdc_a1mini.gcode.3mf](case/dcdc_a1mini.gcode.3mf)・[全体図](case/dcdc_overview.png) |

- 3MF は Bambu Studio で切った G-code 入り（箱とふたを 1 枚に並べてある）：A1 mini・0.4mm ノズル・0.20mm Standard・Generic PETG・High Temp Plate（ノズル 255℃・ベッド 70℃）。メイン基板の箱は約 1 時間 3 分・約 20g、電源の箱は約 51 分・約 17g。ほかのプリンターやフィラメントなら STL から切り直す
- ねじは PETG に直にねじ込む（下穴 Φ2.7・柱 Φ7）
  - メイン基板の箱：M3×12 を 2 本、箱の底から基板の取付穴を通してふたの柱へ。基板とふたが一度に留まる
  - 電源の箱：降圧ボードを M3×6 で 2 本、ふたはジャックの側を M3×12 で 2 本（頭は Φ6.5・深さ 3mm のザグリに沈む）、線の側はツメで留める
- STL の作り直し：`OpenSCAD -D 'part="base"' -o case/fanctl_base.stl case/fanctl_case.scad`（`lid` も同じ）。寸法の数字は scad の頭にまとめてある

![電源の箱](case/dcdc_overview.png)

## ファームウェア

### 準備（初回だけ）

1. 接続情報を書く

   ```bash
   cp fanctl/secrets.example.h fanctl/secrets.h
   ```

   `fanctl/secrets.h` を開いて、次を書き換える（このファイルは `.gitignore` 済みで、Git には入らない）。
   - Wi-Fi の SSID・パスワード（**2.4GHz** のもの。ESP32-C3 は 5GHz に対応していない）
   - プリンターの IP アドレス・シリアル番号・アクセスコード（A1 mini の画面の 設定 → 3 ページ目「LAN Only Mode」の中に出る。LAN Only Mode を入れる必要はない）
   - Wi-Fi で書き換えるときのパスワード `OTA_PASSWORD`（8 文字以上の好きな文字）

2. arduino-cli と ESP32 コアを入れる（Homebrew の場合）

   ```bash
   brew install arduino-cli
   ```

   ```bash
   arduino-cli config add board_manager.additional_urls https://espressif.github.io/arduino-esp32/package_esp32_index.json
   ```

   コア（esp32:esp32 3.3.12）とライブラリは、`sketch.yaml` のプロファイルに書いてあるので、初回ビルドのときに自動で入る。

### ビルド・書き込み・シリアルモニタ

リポジトリのルートで実行する。

```bash
arduino-cli compile --warnings all fanctl
```

XIAO を USB でつなぎ、ポート名（`/dev/cu.usbmodem…`）を調べる。

```bash
arduino-cli board list
```

```bash
arduino-cli upload -p /dev/cu.usbmodem101 fanctl
```

```bash
arduino-cli monitor -p /dev/cu.usbmodem101 -c baudrate=115200
```

- ポート名は `board list` で出たものに置き換える
- 書き込みに失敗するときは、XIAO の **BOOT ボタンを押しながら USB を挿し直して**から、もう一度 `upload` する
- **USB で書き込むときは J1（降圧ボードからの 5V）を抜く**（XIAO の 5V 端子と USB を同時につながない）
- 基板を作ったあとの最初の確認は、試験用のファーム `boardtest`（同じ手順で `boardtest` を compile・upload）。シリアルで `t` を送ると、XIAO の 11 本のピンの GND・3V3 へのショート、ピンどうしのショート、R1・R2 のつながりを調べる。手順は `docs/perfboard.md` の「つないで調べる」。終わったら fanctl を書き戻す

### Wi-Fi で書き換える（USB なし）

一度 USB で書き込んだあとは、Wi-Fi で書き換えられる（ケースに入れたままでよい）。パスワードは `fanctl/secrets.h` の `OTA_PASSWORD`（8 文字以上。ひな形の `CHANGE_ME` のままだと書き換えの入口は開かない）。

```bash
sh tools/ota.sh
```

- ビルドしてから `http://fanctl.local/update` へ送る。20 秒くらいで終わり、fanctl は再起動する（設定は残る）
- `fanctl.local` が見つからないときは IP を付ける：`sh tools/ota.sh 192.168.1.127`
- ブラウザで `http://fanctl.local/update` を開いて（ユーザー名 `fanctl`）、`build/fanctl/fanctl.ino.bin` を選んでもよい
- 書き換えに失敗しても、前のファームのまま動く。困ったら USB で書き込む

### Arduino IDE でビルドする場合

`sketch.yaml` のプロファイルは arduino-cli 専用。IDE では次のとおり選ぶ。

| 項目 | 値 |
|---|---|
| ボード | XIAO_ESP32C3（esp32 by Espressif Systems 3.3.12） |
| USB CDC On Boot | Enabled |
| Partition Scheme | Minimal SPIFFS (1.9MB APP with OTA) |
| ライブラリ | PubSubClient 2.8 / ArduinoJson 7.4.3 / Adafruit ST7735 and ST7789 Library 1.12.0 / Adafruit GFX Library 1.13.0 |

既定の Partition Scheme（1.25MB）でもビルドは通るが、使用率が 92% になり余裕がない。

### Web の API

| URL | 中身 |
|---|---|
| `GET /` | 設定ページ（スマホ向け） |
| `GET /api/status` | `{rpm,duty,mode,lv,pd,cd,md,state,printing,percent,remain,nozzle,bed,wifi,mqtt}`。`lv` は自動の段（`hot`＝強、`warm`＝弱、`cool`＝止める） |
| `GET /api/set?mode=auto\|on\|off&pd=&cd=&md=` | 設定を変えて保存し、status を返す。`pd`＝強の速さ、`cd`＝弱の速さ、`md`＝常時 ON の速さ（%） |

### シリアルコマンド（実機テスト用）

シリアルモニタ（115200bps）で入力して Enter。

| コマンド | 動作 |
|---|---|
| `p 50` | PWM を 50% に直接指定（0〜100。10%未満への切り上げもキック始動もしない） |
| `p` | 直接指定をやめて通常制御に戻す |
| `on 10` | 常時ON にして速度を指定（Web の md と同じ。設定を保存する） |
| `auto` / `off` | モードを切り替える（設定を保存する） |
| `b` / `bl` | ボタンを短く押した／長押ししたのと同じ（設定を保存する） |
| `l 1` | LCD を 1MHz で初期化し直す（1〜40。数字を省くと 1MHz）。表示が消えたときの切り分け用 |
| `w` | 見える Wi-Fi を電波の強さ・チャンネルつきで一覧にする（secrets.h の SSID に印がつく） |
| `s` | 状態を1行表示 |
| `m` | 1秒ごとの状態表示を ON/OFF |

`p` で直接指定している間は、Web やボタンでモードを変えてもファンの速度は変わらない。

## 作る順番

1. 基板をはんだ付けして、電源を入れる前に導通チェック（[docs/perfboard.md](docs/perfboard.md)）
2. 降圧ボードの OUT を 5.0V に合わせ、J1 のケーブルを作る（[docs/power_lm2596.png](docs/power_lm2596.png)）
3. `secrets.h` を書いて、USB で fanctl を書き込む（J1 は抜いておく）。心配なら先に `boardtest` で調べる
4. ケースを刷って組む
5. USB を抜き、ファンを J2 に（**ファンの 1 番 GND を左に**）挿してから J1、最後に 12V アダプタ
6. `http://fanctl.local/` を開いて、回転数と温度が出るのを見る

## フォルダ構成

| パス | 内容 |
|---|---|
| `fanctl/` | ファーム本体（`fanctl.ino`）、接続情報のひな形（`secrets.example.h`）、arduino-cli のビルド設定（`sketch.yaml`） |
| `boardtest/` | 基板を作ったあとに調べるための試験用ファーム |
| `case/` | ケースの設計（OpenSCAD）・STL・A1 mini 用の 3MF・全体図 |
| `docs/` | 回路図、基板の図と手順（`perfboard.md`）、テスターを当てる所の図、試作のブレッドボードの図（`breadboard*`・`steps/`。ピンの割り当ては古い） |
| `tools/` | 図を作るスクリプト（`schematic.py`・`perfboard_diagram.py` など）、基板の配置の確かめ（`perfboard_check.py`）、Wi-Fi での書き換え（`ota.sh`） |
| [SPEC.md](SPEC.md) | 仕様と決めたことの記録 |
| [TESTING.md](TESTING.md) | 実機テストの手順と結果 |

図は `python3 tools/schematic.py` のように、スクリプトを走らせると作り直せる（SVG を Google Chrome のヘッドレスで PNG にする）。

## ライセンス

[MIT](LICENSE)
