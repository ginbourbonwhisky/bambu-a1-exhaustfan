# fanctl 仕様書

120mm 4ピンPWMファンを XIAO ESP32C3 で制御する。Bambu Lab A1 mini のノズルとベッドの温度に合わせて回し（排気用）、回転数をLCDに表示する。設定はスマホのブラウザとボタンで行う。

- 現状（2026-11-30）：**完成**。メイン基板（秋月 AE-D）とケース 2 つ（メイン基板・降圧ボード）に入れ、12V アダプタで動かしている。A1 mini の印刷に合わせて弱（40%）・強（70%）で回ることを確かめた
- LCD は今つないでいない（試作中に 1 台壊れ、交換待ち）。LCD がなくても動き、状態は Web で見られる
- この文書は作りながら書いた記録も兼ねる。最初の仕様は「A1 の印刷中だけ回す」だったが、2026-11-23 に「温度で決める」に変えた（§6.4）

---

## 1. 決定事項

| 項目 | 決定内容 |
|---|---|
| マイコン | Seeed Studio XIAO ESP32C3（手持ち） |
| 表示 | 1.3" IPS LCD 240×240、ST7789、7ピンSPI（GND/VCC/SCL/SDA/RES/DC/BLK、CSなし）、3.3V動作（手持ち） |
| ファン | ARCTIC P12 Pro PST（手持ち） |
| PWM駆動 | NPNトランジスタ 2SC2120Y によるオープンコレクタ（手持ち） |
| 抵抗 | 4.7kΩ ×2（R1：ベース抵抗、R2：タコのプルアップ）、330Ω ×1（R3：ボタンの LED）（手持ち） |
| 電源 | 12V ACアダプタ → 降圧DCDCで5V → XIAOの5V端子。**DCDCのみ要購入**（LXDC55〔5V固定〕または LM2596〔可変〕。**LM2596 は基板につなぐ前に OUT を 5.0V に合わせる**＝`docs/power_lm2596.png`） |
| A1連動 | A1 mini（機種コード N1）で確かめた。ローカルMQTTでノズル・ベッドの温度と `gcode_state` を読むだけ（プリンタは操作しない）。溶かしている間は強く、冷めるまで弱く回す |
| 操作 | Web設定ページ（`http://fanctl.local/`）と、LED 付きボタン（秋月 113870 LS601-CR 赤・キートップ付き、手持ち）。ボタンは基板に直接載せる。ロータリーエンコーダは使わない（2026-11-15 決定） |
| 不採用 | 1602 LCD（5V系でレベル変換が要るため）、OLED、ESP32-C6一体型ボード（手持ちで足りるため） |

## 2. ファンの仕様（P12 Pro）

| 項目 | 値 | 出典 |
|---|---|---|
| 回転数 | 600〜3000rpm、PWM 5%未満で0rpm | P12 Pro データシート（PST版の数値は未確認） |
| 電流 | 0.33A @12V | 同上 |
| ピン配置 | 1:GND / 2:+12V / 3:TACH / 4:PWM | 同上 |
| タコ | オープンコレクタ、2パルス/回転 | 一般的な仕様（Noctua等）。P12 Proでの確認は未実施 |
| 再始動 | 止まった状態からは 12% で回り始める。回っていれば 7% まで回り続ける | 2026-11-13 実測（§7-8）→ 下限は 10% のまま、回し始めはキック始動で補う（§6.2） |

## 3. ピン割り当て（XIAO ESP32C3）

| XIAO | GPIO | 用途 | 備考 |
|---|---|---|---|
| D1 | 3 | LCD DC | |
| D2 | 4 | LCD SDA | SPI MOSI |
| D3 | 5 | LCD SCL | SPI SCK |
| D4 | 6 | BTN | ボタンのもう片方は GND。内部プルアップ、押すと LOW |
| D6 | 21 | BTN_LED | R3 330Ω → ボタンの LED → GND。HIGH で点灯。UART0 TX と共用なので、起動ログで一瞬光ることがある（実害なし） |
| D7 | 20 | FAN_TACH | R2 4.7kΩ で **3V3** へプルアップ。UART0 RX と共用 |
| D10 | 10 | FAN_PWM | R1 4.7kΩ → Q1 ベース |
| D0・D5・D8・D9 | – | – | 未使用 |
| 5V | – | 電源入力 | 本番はDCDC出力。試作はUSB給電 |
| 3V3 | – | 3.3V出力 | LCD VCC / RES / BLK、R2 |

- 2026-11-16 に基板（AE-D）の配置に合わせて割り当てを変えた。XIAO のピンの並び（D1→D2→D3→D4→D6 と D7・D10）を、行き先（右上の LCD、右下のボタン、左上のファン）の並びにそろえると、基板の線が交わらない。SPI・PWM・割り込みはどの GPIO でも使える（GPIO マトリクス）
- それまでの割り当て（ブレッドボードの §5 と `docs/steps/` の図はこちら）：D1=FAN_PWM、D2=FAN_TACH、D3=BTN_LED、D4=LCD SCL、D5=LCD SDA、D6=LCD DC、D7=BTN
- D0（GPIO2）・D8（GPIO8）・D9（GPIO9）は起動時の動作に関わるストラップピンなので使わない
- LCDの RES と BLK は3V3に直結する（リセットはソフトで行い、バックライトは常時点灯）
- ボタン LS601-CR（仕様書 2/11 ページ）：足は 6 本。①と②、③と④が中でつながり、その間がスイッチ。スイッチは**対角の 2 本**を使う（どちらの組がつながっていても必ずスイッチの両側になる）。LED は ⑤ が +、⑥ が −。仕様書に LED の電圧・電流の記載はない → 赤 LED 約 2V とみて 330Ω で約 4mA

## 4. 回路

```
12V+ ─┬─ ファン pin2
      ├─ C1 100µF 16V ─ GND
      └─ DCDC IN → OUT 5.0V → XIAO 5V
GND ── ファン pin1 / DCDC GND / XIAO GND / LCD GND / Q1 E（すべて共通）

XIAO D10 ─ R1 4.7k ─ Q1(B)   Q1(C) ─ ファン pin4 (PWM)   Q1(E) ─ GND
3V3 ─ R2 4.7k ─┬─ ファン pin3 (TACH)
               └─ XIAO D7

XIAO D6 ─ R3 330Ω ─ ボタンの LED ⑤(+)   LED ⑥(−) ─ GND
XIAO D4 ─ ボタン（対角の 2 本）─ GND

XIAO D3 ─ LCD SCL   XIAO D2 ─ LCD SDA   XIAO D1 ─ LCD DC   3V3 ─ LCD VCC / RES / BLK
```

- ファンのPWM入力は、ファン内部で約5Vにプルアップされている。Q1がONでLOWになる → **信号が反転する**ので、ファーム側で反転して出力する
- タコのプルアップは必ず3V3にする（ESP32の入力は5V・12Vに耐えない）
- LM2596を使う場合は、XIAOにつなぐ前に出力を5.0Vに調整する（出荷時の電圧は不定）
- LXDC55は入力上限が14V。12Vアダプタはスイッチング式（安定化電源）を使う
- XIAOの5V端子とUSBの同時給電は避ける（USBで書き込むときはDCDCを外す）
- 回路図：`docs/schematic.png`（`python3 tools/schematic.py` で作り直せる）
- C1 は 16V の電解。12V のアダプタがスイッチング式なら十分（この機体のアダプタは 12.28V）。重いトランス式は無負荷で 15〜17V 出ることがあるので 25V に

## 5. ブレッドボード配置（試作）

> **この節と `docs/steps/`・`docs/breadboard*.png` の図は、古いピンの割り当て（§3 の「それまでの割り当て」）のまま。** 今のファームでブレッドボードを使うときは、XIAO 側の線の端だけを次のように差し替える（XIAO から遠い側はそのまま）。
>
> | 線 | 古い XIAO のピン | 今の XIAO のピン |
> |---|---|---|
> | R1（ファンの PWM） | D1 | D10 |
> | ファンの TACH | D2 | D7 |
> | LCD の SCL | D4 | D3 |
> | LCD の SDA | D5 | D2 |
> | LCD の DC | D6 | D1 |
> | ボタン | D7 | D4 |
> | ボタンの LED（330Ω） | D3 | D6 |
>
> D10 と D7 は XIAO の右の列にある。

縦置きで、XIAOのUSBを上向きに、中央の溝をまたいで行3〜9に挿す。XIAOのピン列の間隔は15.24mm（6穴分）なので、**左ピンは d 列、右ピンは h 列**に入る（Seeed公式フットプリント XIAO-ESP32-C3-DIP で確認）。**両側のレールはどちらも +3V3 / GND**（赤線＝3V3、青線＝GND）。12Vはレールに入れず、23行（ファンの+12V）にだけ直接入れる。

| 手順 | 接続 | 穴 |
|---|---|---|
| ① | レール同士 | 下の端で、左右の3V3同士・GND同士をつなぐ（2本） |
| ② | XIAO | 左ピン d3〜d9（D0〜D6）、右ピン h3〜h9（5V・GND・3V3・D10・D9・D8・D7） |
| ② | XIAO GND / 3V3 | j4 → 右GNDレール ／ j5 → 右3V3レール |
| ③ | LCD（オス–メスジャンパ） | SCL → a7、SDA → a8、DC → a9、GND → GNDレール、VCC・RES・BLK → 3V3レール |
| ④ | D1 → R1 | c4 → c12、R1：d12〜d16 |
| ④ | Q1 | e16=B、e17=C、e18=E（平らな面を右＝中央の溝側へ。**E・C・Bの並びは要確認**） |
| ④ | Q1 C / E | c17 → c21（ファンPWMの行）／ a18 → 左GNDレール |
| ⑤ | ファン4ピン（オスヘッダ） | e21=PWM、e22=TACH、e23=+12V、e24=GND（ファンは1番GNDが下の向き） |
| ⑤ | TACH → D2 | b5 → b22 |
| ⑤ | R2・ファンGND | R2：a22〜左3V3レール ／ a24 → 左GNDレール |
| ⑥ | 12Vアダプタ（最後に挿す） | ＋ → a23 ／ − → 左GNDレール |
| ⑦ | ボタン（試すときだけ） | XIAO の D3 → 330Ω → ボタンの LED の +、LED の − → GNDレール ／ XIAO の D7 → ボタン（対角の足）→ GNDレール。ボタンは空いている所に挿す |

- ファンのコネクタはハウジングが隣の d 列をふさぐので、21〜24行の配線は a〜c 列に挿す
- 縦方向の長い線は列ごとに分けてある（b列＝TACH、c列＝D1とQ1のC）。交差しない
- R2 は TACH の線上ならどこに付けても同じ。ファン側（22行）に置いた
- 参照図：`docs/breadboard.png`（全体図と配線表）、`docs/steps/step1〜7.png`（手順ごとの図）、`docs/breadboard_steps.png`（手順の一覧）。図は `python3 tools/breadboard_diagram.py` で作り直せる
- 手順⑦の図（`docs/steps/step7.png`）はエンコーダのまま。2026-11-15 にボタンへ替えたが、図は描き直していない
- ユニバーサル基板（秋月 AE-D）に移すときは `docs/perfboard.md`（部品面・はんだ面の図、部品表、組み立ての順番、電源を入れる前の導通チェック、つないで調べる手順）

## 6. ファームウェア仕様

### 6.1 開発環境
- Arduino-ESP32 core **3.x**（LEDCの新API `ledcAttach` / `ledcWrite(pin, …)` を使う）。ボードは `XIAO_ESP32C3`、USB CDC On Boot: Enabled
- ライブラリ：PubSubClient 2.8、ArduinoJson 7.x、Adafruit ST7735 and ST7789、Adafruit GFX

### 6.2 PWM出力
- 25kHz、10bit（`PWM_MAX = 1023`）
- 反転出力：`ledcWrite(PIN_PWM, PWM_MAX - duty*PWM_MAX/100)`
- デューティの扱い：0% は停止。1〜9% は10%に切り上げる（`clampDuty`）
- キック始動：止まった状態から 30% 未満で回すときは、最初の 2秒だけ 30% を出してから目標のデューティに下げる。回しているのに rpm=0 が 3秒続いたら止まったとみなしてキックし直す（回るのを確かめられるまで 3回まで。ファンが外れている・タコが読めないときに繰り返さないため）。シリアルの `p` で直接指定しているときはキックしない
- 起動直後は `ledcAttach` が実行されるまでファンが全開になる（4ピンファンの仕様。許容）

### 6.3 回転数
- TACH の FALLING エッジを割り込みで数える。間隔が3ms未満のエッジはノイズとして捨てる
- 1秒ごとに `rpm = pulses × 60000 / 経過ms / 2`

### 6.4 動作モード
| モード | ファン |
|---|---|
| AUTO | 温度で決める（2026-11-23 から。前は `gcode_state` が印刷中の間と、終わってから `afterRunMin` 分）。ノズルが 170℃ 以上（溶かしている：パージ・印刷・フィラメントの入れ替え）は `printDuty`（強）。ノズルが 60℃ 以上かベッドが 40℃ 以上（まだ温かくて臭う：印刷後に冷めるまで・ベッドを温めている間）は `coolDuty`（弱）。それより下は0%。下がって段を落とすときは境目より 2℃ 下で（ばたつき防止）。A1 とつながらないまま 15 分たったら、最後の温度を忘れて0%（A1 の電源を切ったとき） |
| ON | 常に `manualDuty` |
| OFF | 0% |

設定値（NVS `Preferences`、名前空間 `fanctl`）：`mode`（初期値 AUTO）、`pd`（printDuty、初期値70）、`cd`（coolDuty、初期値40）、`md`（manualDuty、初期値50）。前の版の `ar`（afterRunMin）は保存のときに消す。温度の境目は `fanctl.ino` の定数（`HOT_NOZZLE_C`・`WARM_NOZZLE_C`・`WARM_BED_C`・`TEMP_HYST_C`・`TEMP_STALE_MS`）

### 6.5 A1連携（MQTT）
- 接続先 `mqtts://<PRINTER_IP>:8883`、ユーザー名 `bblp`、パスワードはアクセスコード
- A1は自己署名証明書なので検証しない（`setInsecure()`）。LAN内でのみ使う前提
- 購読：`device/<SERIAL>/report`
- 接続直後に `device/<SERIAL>/request` へ `{"pushing":{"sequence_id":"0","command":"pushall"}}` を送り、現在の状態をまとめて受け取る
- ArduinoJson のフィルタで `print.gcode_state` / `mc_percent` / `mc_remaining_time` / `nozzle_temper` / `bed_temper` だけを取り出す。届いた差分に含まれない値は前回の値を保持する（A1 は pushall のときだけ全部を送り、そのあとは変わった値だけを送る。待機中の全量は約 3KB、2026-11-23 実測）
- 受信バッファは40KB（`setBufferSize`）。全量レポートの実際のサイズは未確認
- 再接続：Wi-Fi は15秒間隔、MQTT は10秒間隔

### 6.6 Web
- mDNS `fanctl.local`、ポート80
- `GET /` … 設定ページ（日本語、スマホ向け、1.5秒ごとにポーリング）
- `GET /api/status` … `{rpm,duty,mode,lv,pd,cd,md,state,printing,percent,remain,nozzle,bed,wifi,mqtt}`（`lv` は AUTO の段 `hot`/`warm`/`cool`。`nozzle`・`bed` は℃の整数、まだ届いていなければ -1）
- `GET /api/set?mode=auto|on|off&pd=&cd=&md=` … 設定を更新・保存し、status を返す

### 6.7 LCD（240×240）
- 上から：モード表示（AUTO/ON/OFF）とWi-Fi・A1の接続ランプ ／ 回転数（大きく） ／ PWMバーと% ／ A1の状態・進捗・残り時間 ／ ホスト名とIPアドレス
- ちらつかないよう、値が変わった部分だけを250ms周期で描き直す
- `tft.init(240,240,SPI_MODE3)`、CSなしのハードウェアSPI（`SPI.begin(5,-1,4,-1)`）

### 6.8 ボタン（D4）と LED（D6）
- 短く押す（離したときに数える）：AUTO・OFF → 弱、ON → 今より 1 段強い値、強 → OFF。段は `BTN_LEVELS`（初期値 30・60・100%）。Web で 45% にしてあれば次は 60%
- 長押し（`BTN_LONG_MS` = 1秒）：AUTO に戻す。押している間に切り替わり、離しても短押しには数えない
- 30ms 以内のばたつきは無視する
- LED：出力しているデューティが 0% より大きい間は点灯（キック始動中や `p` の直接指定も含む）
- 設定の保存は、操作が3秒止まってからまとめて行う
- シリアルの `b` / `bl` で同じ操作ができる

## 7. 未確認事項・リスク

| # | 内容 | 確認方法 |
|---|---|---|
| 1 | ファームが実機向けにビルドできるか | **解消（2026-11-13）**：arduino-cli で警告 0 でビルドし、書き込めた |
| 2 | 2SC2120Y の足の並び（E・C・Bを想定） | **解消（2026-11-13）**：E・C・B で合っていた（デューティで回転数が変わる） |
| 3 | 現行ファームのA1で、Developer Modeなしに report を購読できるか（作例では可とされる） | **解消（2026-11-13）**：A1 mini で、LAN Only Mode・Developer Mode を切ったまま購読できた（アクセスコードは LAN Only Mode の画面に出る） |
| 4 | Developer Modeなしで pushall を送れるか | **解消（2026-11-13）**：送れた。接続直後に全項目（state・進捗・残り時間）が届いた |
| 5 | 全量レポートが40KBのバッファに収まるか | **解消（2026-11-14）**：A1 mini で待機中 2769 バイト、約2時間の印刷中も最大 2818 バイト。40KB で十分収まる |
| 6 | PWMのノイズがタコに乗って回転数が狂わないか | **解消（2026-11-13）**：100% で 3000〜3030rpm、50% で 1440rpm。ばらつきは 1パルス分（30rpm）だけで、ノイズの影響なし |
| 7 | LCDの向きと表示位置のずれ | **解消（2026-11-13）**：`setRotation(0)` のまま、ずれなく表示された |
| 8 | P12 Pro PST の最低回転数と再始動デューティ | **測定済み（2026-11-13）**：回っていれば 10% で 450rpm、7% で停止。止まった状態からは 10% で回らず 12% で回り始める → 下限 `DUTY_MIN = 10` のまま、キック始動（§6.2）を入れた。止まった状態から 10% を指定して 30%×2秒 → 10% で 450rpm に落ち着くことを確認 |
| 9 | ボタンと LED が実物で動くか（LED の明るさ、足の向き、押した回数どおりに切り替わるか） | **解消（2026-11-23）**：基板の上で押した回数を数え、押している間 LED が光った（LED の足のはんだを直したあと）。LED は長い足が + |

## 8. 最初に頼んだこと（どれも済み）

1. **ビルドを通す**：PlatformIO（`board = seeed_xiao_esp32c3`、framework arduino、core 3.x系）か arduino-cli で、エラーと警告をなくす
2. **秘密情報を分ける**：SSID・パスワード・アクセスコード・シリアル番号を `secrets.h` に移し、`.gitignore` に入れる。代わりにひな形の `secrets.example.h` を置く
3. **実機テスト手順を作る**：①LCD表示 → ②PWM（0/10/50/100%）と回転数 → ③Web → ④A1連動、の順。各段階のシリアルログで何を確認するかも書く
4. 実機テストの結果を見て、§7の項目を解消する
5. （任意）OTA更新を追加する。ケースに入れた後の書き換えのため → **済み（2026-11-23）**：コアの HTTPUpdateServer で `http://fanctl.local/update`（ユーザー名 fanctl ＋ `secrets.h` の `OTA_PASSWORD`。ひな形のままなら付けない）。書き込みは `sh tools/ota.sh`（約 20 秒。再起動しても設定は残る）

## 9. 付属ファイル

フォルダ全体の説明は [README.md](README.md)。

- `fanctl/fanctl.ino` … ファーム
- `docs/schematic.png` … 回路図（`tools/schematic.py` で生成）
- `case/` … ケース（OpenSCAD・STL・A1 mini 用の 3MF）
- `docs/breadboard.png` / `docs/steps/` … ブレッドボード配線図（全体図・手順ごと。`tools/breadboard_diagram.py` で生成）
- `docs/perfboard.md` / `docs/perfboard_parts.png` / `docs/perfboard_wiring.png` … AE-D 基板の配置図・配線図（`tools/perfboard_diagram.py` で生成、`tools/perfboard_check.py` で確認）
