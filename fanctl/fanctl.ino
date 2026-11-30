/*
  fanctl : 4ピンPWMファン コントローラー（XIAO ESP32C3）
  ------------------------------------------------------------
  ・25kHz PWM でファン速度を制御（2SC2120Y で反転 → ソフト側で反転して出力）
  ・タコ信号から回転数を計測（2パルス/回転）
  ・1.3" ST7789 LCD に回転数・PWM・A1の状態を表示
  ・Bambu Lab A1 のノズルとベッドの温度をローカルMQTTで読み、プラスチックを溶かしている間は強く、冷めるまで弱く回す
  ・スマホのブラウザから設定（http://fanctl.local/）
  ・LED 付きボタン：押すたびに 弱→中→強→止める、長押しで AUTO に戻す。回している間は LED が光る
  ・実機テスト用のシリアルコマンドあり（115200bps、"h" で一覧）
  ・Wi-Fi でファームを書き換えられる（http://fanctl.local/update。sh tools/ota.sh で書き込む）

  ボード : Arduino-ESP32 core 3.x / "XIAO_ESP32C3"
           USB CDC On Boot: Enabled / Partition Scheme: Minimal SPIFFS (1.9MB APP with OTA)
  ライブラリ（ライブラリマネージャで導入）:
    - PubSubClient (Nick O'Leary)
    - ArduinoJson 7.x (Benoit Blanchon)
    - Adafruit ST7735 and ST7789 Library / Adafruit GFX Library
  バージョンは sketch.yaml に固定してある（arduino-cli compile fanctl でそのまま使われる）

  Wi-Fi と A1 の接続情報、Wi-Fi で書き換えるときのパスワードは secrets.h に書く（secrets.example.h をコピーして作る）

  ピン（XIAO表記 → GPIO）。基板（AE-D）で線が交わらない並びにしてある（docs/perfboard.md）
    D1  GPIO3  : LCD DC   （RES・BLK は 3V3 直結）
    D2  GPIO4  : LCD SDA
    D3  GPIO5  : LCD SCL
    D4  GPIO6  : ボタン（もう片方は GND。内部プルアップ、押すと LOW）
    D6  GPIO21 : ボタンの LED（330Ω → LED → GND。HIGH で点灯。UART0 TX なので起動時に一瞬光ることがある）
    D7  GPIO20 : FAN_TACH（R2 4.7k で 3V3 へプルアップ）
    D10 GPIO10 : FAN_PWM（R1 4.7k → Q1 ベース）
    D0・D5・D8・D9 : 未使用（D0・D8・D9 は起動に関わるストラップピン）
*/

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <HTTPUpdateServer.h>
#include <Preferences.h>
#include <SPI.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <Fonts/FreeSansBold24pt7b.h>
#include <Fonts/FreeSansBold12pt7b.h>
#include <Fonts/FreeSans9pt7b.h>

// ============================================================
// 設定（ここだけ書き換える）
// ============================================================
// WIFI_SSID / WIFI_PASS / PRINTER_IP / PRINTER_SERIAL / ACCESS_CODE / OTA_PASSWORD
#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "secrets.h がありません。secrets.example.h を secrets.h にコピーして書き換えてください"
#endif

const char *HOSTNAME       = "fanctl";           // → http://fanctl.local/

const uint8_t  BTN_LEVELS[] = {30, 60, 100};    // ボタンの 弱・中・強 (%)
const uint32_t BTN_LONG_MS  = 1000;             // これより長く押すと AUTO に戻す

// AUTO で回す温度（℃。A1 から届くノズルとベッドの温度で決める）
const float    HOT_NOZZLE_C  = 170;   // ノズルがこれ以上：溶かしている（パージ・印刷・フィラメントの入れ替え）→ 強（pd）
const float    WARM_NOZZLE_C = 60;    // ノズルかベッドがこれ以上：まだ温かくて臭う → 弱（cd）
const float    WARM_BED_C    = 40;
const float    TEMP_HYST_C   = 2;     // 下がって段を落とすときは境目よりこれだけ下で（境目でばたつかないように）
const uint32_t TEMP_STALE_MS = 15UL * 60 * 1000;  // A1 とつながらないままこれだけたったら、最後の温度を忘れて止める

const uint32_t LCD_SPI_HZ  = 32000000;           // 表示が崩れるなら 20000000 などに下げる
// ============================================================

// ---- ピン ----
const int PIN_PWM    = 10;  // D10
const int PIN_TACH   = 20;  // D7
const int PIN_BTN_LED = 21; // D6
const int PIN_LCD_SCL = 5;  // D3
const int PIN_LCD_SDA = 4;  // D2
const int PIN_BTN    = 6;   // D4
const int PIN_LCD_DC = 3;   // D1

// ---- PWM ----
const uint32_t PWM_FREQ = 25000;  // Intel 4-wire 仕様
const uint8_t  PWM_BITS = 10;
const uint32_t PWM_MAX  = (1u << PWM_BITS) - 1;
const int      DUTY_MIN = 10;     // P12 Pro は回っていれば 7% まで回り続けるが、止まった状態からは 12% で回り始める（2026-11-13 実測）

// ---- キック始動 ----
// 止まった状態から KICK_DUTY 未満で回すと回り始めないことがあるので、最初の KICK_MS だけ KICK_DUTY を出す。
// 回しているのに rpm=0 が STALL_MS 続いたら止まったとみなしてキックし直す（回るのを確かめられるまで KICK_TRIES 回まで）
const int      KICK_DUTY  = 30;
const uint32_t KICK_MS    = 2000;
const uint32_t STALL_MS   = 3000;
const uint8_t  KICK_TRIES = 3;

// ---- 動作モード ----
enum Mode : uint8_t { MODE_AUTO = 0, MODE_ON = 1, MODE_OFF = 2 };
const char *MODE_NAME[] = {"AUTO", "ON", "OFF"};

struct Settings {
  uint8_t mode        = MODE_AUTO;
  uint8_t printDuty   = 70;  // AUTO: 溶かしている間（ノズルが HOT_NOZZLE_C 以上）の速度 (%)
  uint8_t coolDuty    = 40;  // AUTO: 冷めるまで（ノズルが WARM_NOZZLE_C 以上かベッドが WARM_BED_C 以上）の速度 (%)
  uint8_t manualDuty  = 50;  // ON: 常時ONの速度 (%)
} cfg;

Preferences prefs;
WebServer server(80);
HTTPUpdateServer updater;
WiFiClientSecure tls;
PubSubClient mqtt(tls);
Adafruit_ST7789 tft(&SPI, -1, PIN_LCD_DC, -1);  // CS なし / RES は 3V3 直結

// ---- 状態 ----
volatile uint32_t tachPulses = 0;
volatile uint32_t tachLastUs = 0;
uint32_t rpm = 0;
uint8_t  outDuty = 0;
bool     kicking = false;        // キック始動で KICK_DUTY を出している間
uint32_t kickStartMs = 0;
uint32_t lastSpinMs = 0;         // 最後に回っているのを確かめた時刻（止める指示とキックの終わりも数える）
uint8_t  kickTries = 0;          // 回るのを確かめられないまま続けたキックの回数

String   prState = "----";   // gcode_state
int      prPercent = -1;
int      prRemainMin = -1;
bool     prPrinting = false;
float    prNozzle = -1;      // nozzle_temper（℃。-1 はまだ届いていないか、忘れた）
float    prBed = -1;         // bed_temper
uint32_t lastA1Ms = 0;       // 最後に A1 とつながっていた時刻
enum Level : uint8_t { LV_COOL = 0, LV_WARM = 1, LV_HOT = 2 };
const char *LEVEL_NAME[] = {"cool", "warm", "hot"};
uint8_t  autoLv = LV_COOL;   // AUTO の段（温度で決める）

String topicReport, topicRequest;
uint32_t lastMqttTry = 0, lastWifiTry = 0;
uint8_t  mqttFails = 0;          // MQTT 接続の連続失敗回数
unsigned int mqttMaxLen = 0;     // 受信した最大メッセージ長（バッファの見直し用）

int      testDuty = -1;          // シリアルの "p" コマンドで直接指定中のデューティ（-1 は通常制御）
bool     statusLog = false;      // シリアルの "m" コマンドで 1秒ごとに状態を出す

// ============================================================
// タコ計測
// ============================================================
void IRAM_ATTR onTach() {
  uint32_t now = micros();
  if (now - tachLastUs > 3000) {   // 3ms 未満の連続エッジはノイズとして無視（3000rpm でも周期10ms）
    tachPulses = tachPulses + 1;   // volatile への ++ は C++20 で非推奨
    tachLastUs = now;
  }
}

void updateRpm() {
  static uint32_t lastMs = 0;
  uint32_t now = millis();
  if (now - lastMs < 1000) return;
  noInterrupts();
  uint32_t p = tachPulses;
  tachPulses = 0;
  interrupts();
  rpm = p * 60000UL / (now - lastMs) / 2;  // 2パルス/回転
  lastMs = now;
}

// ============================================================
// PWM 出力（Q1 で反転するので出力も反転）
// ============================================================
uint8_t clampDuty(int d) {
  if (d <= 0) return 0;
  if (d < DUTY_MIN) return DUTY_MIN;
  if (d > 100) return 100;
  return (uint8_t)d;
}

void applyDuty(uint8_t duty) {
  outDuty = duty;
  uint32_t raw = (uint32_t)duty * PWM_MAX / 100;
  ledcWrite(PIN_PWM, PWM_MAX - raw);
}

bool isPrintingState(const String &s) {
  return s == "PREPARE" || s == "RUNNING" || s == "PAUSE";
}

// AUTO の段を温度で決める：ノズルが熱い間は HOT、ノズルかベッドがまだ温かい間は WARM、冷めたら COOL
void updateAutoLevel() {
  // A1 とつながらないまま長くたったら（A1 の電源を切ったときなど）、最後の温度を忘れて止める
  if (mqtt.connected()) lastA1Ms = millis();
  else if (prNozzle >= 0 && millis() - lastA1Ms > TEMP_STALE_MS) {
    prNozzle = prBed = -1;
    Serial.println("[A1] no report for a long time, forget temperatures");
  }
  float hHot = autoLv == LV_HOT ? TEMP_HYST_C : 0;
  float hWarm = autoLv >= LV_WARM ? TEMP_HYST_C : 0;
  uint8_t lv = LV_COOL;
  if (prNozzle >= HOT_NOZZLE_C - hHot) lv = LV_HOT;
  else if (prNozzle >= WARM_NOZZLE_C - hWarm || prBed >= WARM_BED_C - hWarm) lv = LV_WARM;
  if (lv != autoLv) Serial.printf("[AUTO] %s (nozzle %.0fC bed %.0fC)\n", LEVEL_NAME[lv], prNozzle, prBed);
  autoLv = lv;
}

void updateFan() {
  updateAutoLevel();
  if (testDuty >= 0) { kicking = false; return; }   // テスト用に直接指定中は触らない
  uint8_t d = 0;
  if (cfg.mode == MODE_ON) {
    d = cfg.manualDuty;
  } else if (cfg.mode == MODE_AUTO) {
    d = autoLv == LV_HOT ? cfg.printDuty : autoLv == LV_WARM ? cfg.coolDuty : 0;
  }
  d = clampDuty(d);

  // キック始動
  uint32_t now = millis();
  bool low = d > 0 && d < KICK_DUTY;
  if (kicking) {
    if (low && now - kickStartMs < KICK_MS) return;
    kicking = false;
    lastSpinMs = now;   // キックのあとから rpm=0 の時間を数え直す
  }
  if (d == 0 || rpm > 0) { lastSpinMs = now; kickTries = 0; }
  bool stalled = now - lastSpinMs >= STALL_MS;
  if (low && (outDuty == 0 || stalled) && kickTries < KICK_TRIES) {
    kicking = true;
    kickStartMs = now;
    kickTries++;
    Serial.printf("[FAN] kick %d%% %lums -> %u%% (%s, try %u/%u)\n", KICK_DUTY,
                  (unsigned long)KICK_MS, d, outDuty == 0 ? "start" : "stalled", kickTries, KICK_TRIES);
    applyDuty(KICK_DUTY);
    return;
  }
  if (d != outDuty) applyDuty(d);
}

// ============================================================
// 設定の保存
// ============================================================
void loadSettings() {
  prefs.begin("fanctl", true);
  cfg.mode        = prefs.getUChar("mode", cfg.mode);
  cfg.printDuty   = prefs.getUChar("pd",   cfg.printDuty);
  cfg.coolDuty    = prefs.getUChar("cd",   cfg.coolDuty);
  cfg.manualDuty  = prefs.getUChar("md",   cfg.manualDuty);
  prefs.end();
  if (cfg.mode > MODE_OFF) cfg.mode = MODE_AUTO;
}

void saveSettings() {
  prefs.begin("fanctl", false);
  prefs.putUChar("mode", cfg.mode);
  prefs.putUChar("pd",   cfg.printDuty);
  prefs.putUChar("cd",   cfg.coolDuty);
  prefs.putUChar("md",   cfg.manualDuty);
  prefs.remove("ar");   // 前の版の「印刷後に回す時間」。温度で決めるようにしたので使わない
  prefs.end();
}

// ボタン操作時はまとめて保存（フラッシュの書き込み回数を抑える）
bool     cfgDirty = false;
uint32_t cfgDirtyMs = 0;
void markDirty() { cfgDirty = true; cfgDirtyMs = millis(); }
void saveIfDirty() {
  if (cfgDirty && millis() - cfgDirtyMs > 3000) { saveSettings(); cfgDirty = false; }
}

// ============================================================
// Bambu A1（ローカルMQTT / 読み取りのみ）
// ============================================================
void onMqtt(char *topic, byte *payload, unsigned int len) {
  if (len > mqttMaxLen) {
    mqttMaxLen = len;
    Serial.printf("[MQTT] largest report so far: %u bytes (buffer %u)\n", len, mqtt.getBufferSize());
  }

  JsonDocument filter;
  filter["print"]["gcode_state"] = true;
  filter["print"]["mc_percent"] = true;
  filter["print"]["mc_remaining_time"] = true;
  filter["print"]["nozzle_temper"] = true;
  filter["print"]["bed_temper"] = true;

  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload, len, DeserializationOption::Filter(filter));
  if (err) { Serial.printf("[MQTT] JSON error: %s\n", err.c_str()); return; }

  JsonObject pr = doc["print"];
  if (pr.isNull()) return;

  if (pr["gcode_state"].is<const char *>()) {
    String s = pr["gcode_state"].as<const char *>();
    prPrinting = isPrintingState(s);
    if (s != prState) Serial.printf("[A1] state: %s\n", s.c_str());
    prState = s;
  }
  if (pr["mc_percent"].is<int>())        prPercent   = pr["mc_percent"].as<int>();
  if (pr["mc_remaining_time"].is<int>()) prRemainMin = pr["mc_remaining_time"].as<int>();
  // 温度は pushall のときと、変わったときだけ届く（届かない間は前の値のまま）
  if (pr["nozzle_temper"].is<float>())   prNozzle    = pr["nozzle_temper"].as<float>();
  if (pr["bed_temper"].is<float>())      prBed       = pr["bed_temper"].as<float>();
}

void mqttMaintain() {
  if (WiFi.status() != WL_CONNECTED) return;
  if (mqtt.connected()) { mqtt.loop(); return; }
  // 接続を試す間は loop が止まる（A1 の電源が切れていると最大で接続タイムアウトの 2秒）。
  // 3回続けて失敗したら、間隔を 30秒に延ばして Web と LCD を止めないようにする
  uint32_t interval = mqttFails < 3 ? 10000 : 30000;
  if (millis() - lastMqttTry < interval) return;

  Serial.println("[MQTT] connecting...");
  uint32_t t0 = millis();
  String cid = String("fanctl-") + String((uint32_t)ESP.getEfuseMac(), HEX);
  if (mqtt.connect(cid.c_str(), "bblp", ACCESS_CODE)) {
    Serial.printf("[MQTT] connected (%lu ms)\n", (unsigned long)(millis() - t0));
    mqttFails = 0;
    bool sub = mqtt.subscribe(topicReport.c_str());
    // 現在の状態をまとめて送ってもらう
    bool pub = mqtt.publish(topicRequest.c_str(), "{\"pushing\":{\"sequence_id\":\"0\",\"command\":\"pushall\"}}");
    Serial.printf("[MQTT] subscribe %s / pushall %s\n", sub ? "OK" : "NG", pub ? "OK" : "NG");
  } else {
    if (mqttFails < 255) mqttFails++;
    Serial.printf("[MQTT] failed rc=%d (%lu ms, %u in a row)\n", mqtt.state(),
                  (unsigned long)(millis() - t0), mqttFails);
  }
  lastMqttTry = millis();
}

// つながらないときの原因をシリアルに出す（同じ理由が続くときは 10秒に1回）
void onWifiDisconnected(WiFiEvent_t, WiFiEventInfo_t info) {
  static uint8_t lastReason = 0;
  static uint32_t lastMs = 0;
  uint8_t r = info.wifi_sta_disconnected.reason;
  if (r == lastReason && millis() - lastMs < 10000) return;
  lastReason = r;
  lastMs = millis();
  Serial.printf("[WiFi] disconnected: %u %s\n", r, WiFi.disconnectReasonName((wifi_err_reason_t)r));
}

// 見える Wi-Fi を一覧にする（シリアルの "w"）
void printWifiScan() {
  if (WiFi.status() != WL_CONNECTED) WiFi.disconnect();   // 接続を試している最中はスキャンが失敗する
  int n = WiFi.scanNetworks();
  if (n < 0) { Serial.printf("[WiFi] scan failed (%d)\n", n); return; }
  Serial.printf("[WiFi] scan: %d networks\n", n);
  for (int i = 0; i < n; i++) {
    Serial.printf("[WiFi]   %4ddBm ch%-2ld %s%s\n", (int)WiFi.RSSI(i), (long)WiFi.channel(i),
                  WiFi.SSID(i).c_str(), WiFi.SSID(i) == WIFI_SSID ? "  <- secrets.h" : "");
  }
  WiFi.scanDelete();
}

void wifiMaintain() {
  if (WiFi.status() == WL_CONNECTED) return;
  if (millis() - lastWifiTry < 15000) return;
  lastWifiTry = millis();
  Serial.println("[WiFi] reconnect");
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASS);
}

// ============================================================
// Web 設定ページ
// ============================================================
const char INDEX_HTML[] PROGMEM = R"HTML(<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ファンコントローラー</title>
<style>
:root{--bg:#f4f4f2;--card:#fff;--ink:#1d1d1f;--sub:#6e6e73;--acc:#0a7cff;--line:#e3e3e0}
@media (prefers-color-scheme:dark){:root{--bg:#111;--card:#1c1c1e;--ink:#f2f2f2;--sub:#9a9aa0;--line:#2c2c2e}}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,system-ui,sans-serif;background:var(--bg);color:var(--ink)}
main{max-width:480px;margin:0 auto;padding:16px}
h1{font-size:18px;margin:4px 0 14px}
.card{background:var(--card);border-radius:14px;padding:16px;margin-bottom:12px;border:1px solid var(--line)}
.big{font-size:52px;font-weight:700;line-height:1;font-variant-numeric:tabular-nums}
.unit{font-size:16px;color:var(--sub);margin-left:6px}
.row{display:flex;justify-content:space-between;margin-top:10px;font-size:15px}
.row span:first-child{color:var(--sub)}
.seg{display:flex;gap:6px}
.seg button{flex:1;padding:12px 0;border-radius:10px;border:1px solid var(--line);background:transparent;color:var(--ink);font-size:15px}
.seg button.on{background:var(--acc);border-color:var(--acc);color:#fff;font-weight:600}
label{display:block;font-size:14px;color:var(--sub);margin:16px 0 6px}
label b{color:var(--ink);float:right;font-variant-numeric:tabular-nums}
input[type=range]{width:100%}
.ok{color:#2e9d4a}.ng{color:#d93025}
small{color:var(--sub)}
</style></head><body><main>
<h1>ファンコントローラー</h1>
<div class="card">
  <div><span class="big" id="rpm">-</span><span class="unit">rpm</span></div>
  <div class="row"><span>PWM出力</span><span id="duty">-</span></div>
  <div class="row"><span>A1の状態</span><span id="st">-</span></div>
  <div class="row"><span>温度</span><span id="temp">-</span></div>
  <div class="row"><span>接続</span><span id="conn">-</span></div>
</div>
<div class="card">
  <div class="seg" id="mode">
    <button data-m="auto">自動（A1連動）</button><button data-m="on">常時ON</button><button data-m="off">OFF</button>
  </div>
  <label>溶かしている間の速度（強） <b id="pdv"></b></label>
  <input type="range" id="pd" min="0" max="100" step="5">
  <label>冷めるまでの速度（弱） <b id="cdv"></b></label>
  <input type="range" id="cd" min="0" max="100" step="5">
  <label>常時ONの速度 <b id="mdv"></b></label>
  <input type="range" id="md" min="0" max="100" step="5">
  <p><small>自動：ノズルが170℃以上で「強」、ノズル60℃以上かベッド40℃以上で「弱」、冷めたら止めます。10%未満は10%として動かします（0%は停止）。設定は本体に保存されます。</small></p>
</div>
</main>
<script>
const $=id=>document.getElementById(id);
const ST={IDLE:'待機',PREPARE:'準備中',RUNNING:'印刷中',PAUSE:'一時停止',FINISH:'完了',FAILED:'失敗',SLICING:'スライス中'};
const LV={hot:'強（溶かしている）',warm:'弱（冷めるまで）',cool:'止める（冷めた）'};
let busy=0;
function show(s){
  $('rpm').textContent=s.rpm;
  $('duty').textContent=s.duty+' %'+(s.mode=='auto'?'　'+LV[s.lv]:'');
  $('temp').textContent=s.nozzle<0?'-':'ノズル '+s.nozzle+'℃　ベッド '+s.bed+'℃';
  let t=(ST[s.state]||s.state);
  if(s.printing&&s.percent>=0)t+='　'+s.percent+'%（残り'+s.remain+'分）';
  $('st').textContent=t;
  $('conn').innerHTML='Wi-Fi <span class="'+(s.wifi?'ok':'ng')+'">●</span>　A1 <span class="'+(s.mqtt?'ok':'ng')+'">●</span>';
  document.querySelectorAll('#mode button').forEach(b=>b.classList.toggle('on',b.dataset.m==s.mode));
  if(!busy){$('pd').value=s.pd;$('cd').value=s.cd;$('md').value=s.md;}
  lab();
}
function lab(){['pd','cd','md'].forEach(id=>$(id+'v').textContent=$(id).value+' %');}
async function poll(){try{show(await (await fetch('/api/status')).json())}catch(e){}}
async function set(q){busy=1;try{show(await (await fetch('/api/set?'+q)).json())}catch(e){}busy=0;}
document.querySelectorAll('#mode button').forEach(b=>b.onclick=()=>set('mode='+b.dataset.m));
['pd','cd','md'].forEach(id=>{$(id).oninput=()=>{busy=1;lab()};$(id).onchange=()=>set(id+'='+$(id).value)});
poll();setInterval(poll,1500);
</script></body></html>)HTML";

void sendStatus() {
  char buf[400];
  String st = prState;
  st.replace("\"", "");
  snprintf(buf, sizeof(buf),
           "{\"rpm\":%lu,\"duty\":%u,\"mode\":\"%s\",\"lv\":\"%s\",\"pd\":%u,\"cd\":%u,\"md\":%u,"
           "\"state\":\"%s\",\"printing\":%s,\"percent\":%d,\"remain\":%d,\"nozzle\":%d,\"bed\":%d,"
           "\"wifi\":%s,\"mqtt\":%s}",
           (unsigned long)rpm, outDuty,
           cfg.mode == MODE_AUTO ? "auto" : cfg.mode == MODE_ON ? "on" : "off", LEVEL_NAME[autoLv],
           cfg.printDuty, cfg.coolDuty, cfg.manualDuty,
           st.c_str(), prPrinting ? "true" : "false", prPercent, prRemainMin,
           prNozzle < 0 ? -1 : (int)lroundf(prNozzle), prBed < 0 ? -1 : (int)lroundf(prBed),
           WiFi.status() == WL_CONNECTED ? "true" : "false",
           mqtt.connected() ? "true" : "false");
  server.send(200, "application/json", buf);
}

void handleSet() {
  if (server.hasArg("mode")) {
    String m = server.arg("mode");
    if (m == "auto") cfg.mode = MODE_AUTO;
    else if (m == "on") cfg.mode = MODE_ON;
    else if (m == "off") cfg.mode = MODE_OFF;
  }
  if (server.hasArg("pd")) cfg.printDuty  = clampDuty(server.arg("pd").toInt());
  if (server.hasArg("cd")) cfg.coolDuty   = clampDuty(server.arg("cd").toInt());
  if (server.hasArg("md")) cfg.manualDuty = clampDuty(server.arg("md").toInt());
  Serial.printf("[WEB] set mode=%s pd=%u cd=%u md=%u\n", MODE_NAME[cfg.mode],
                cfg.printDuty, cfg.coolDuty, cfg.manualDuty);
  saveSettings();
  updateFan();
  sendStatus();
}

void setupWeb() {
  server.on("/", HTTP_GET, [] { server.send_P(200, "text/html; charset=utf-8", INDEX_HTML); });
  server.on("/api/status", HTTP_GET, sendStatus);
  server.on("/api/set", HTTP_GET, handleSet);
  server.onNotFound([] { server.send(404, "text/plain", "not found"); });

  // Wi-Fi でのファームの書き換え（ユーザー名 fanctl ＋ OTA_PASSWORD）。パスワードがひな形のままなら付けない
  if (strlen(OTA_PASSWORD) >= 8 && strcmp(OTA_PASSWORD, "CHANGE_ME") != 0) {
    updater.setup(&server, "/update", HOSTNAME, OTA_PASSWORD);
    Serial.printf("[OTA] http://%s.local/update\n", HOSTNAME);
  } else {
    Serial.println("[OTA] off (OTA_PASSWORD in secrets.h is still the template)");
  }
  server.begin();
}

// ============================================================
// LCD 表示（240×240）
// ============================================================
const uint16_t C_BG   = ST77XX_BLACK;
const uint16_t C_TXT  = ST77XX_WHITE;
const uint16_t C_SUB  = 0x8410;   // gray
const uint16_t C_ACC  = 0x04FF;   // blue
const uint16_t C_OK   = 0x2E89;   // green
const uint16_t C_NG   = 0xD8A4;   // red
const uint16_t C_BAR  = 0x2124;   // dark gray

void drawCentered(const String &s, int16_t cx, int16_t baseline, const GFXfont *f, uint16_t color) {
  int16_t x1, y1; uint16_t w, h;
  tft.setFont(f);
  tft.getTextBounds(s, 0, baseline, &x1, &y1, &w, &h);
  tft.setTextColor(color);
  tft.setCursor(cx - (int16_t)w / 2 - x1, baseline);
  tft.print(s);
}

void drawStatic() {
  tft.fillScreen(C_BG);
  drawCentered("rpm", 120, 118, &FreeSans9pt7b, C_SUB);
  tft.drawRoundRect(14, 142, 212, 16, 4, C_SUB);
}

void drawDynamic(bool force) {
  static uint32_t lRpm = UINT32_MAX;
  static int lDuty = -1, lMode = -1, lPct = -2, lRem = -2;
  static String lState;
  static int lWifi = -1, lMqtt = -1;
  static String lIp;

  int wifi = WiFi.status() == WL_CONNECTED, mq = mqtt.connected();

  // ヘッダー：モード＋接続
  if (force || lMode != cfg.mode || lWifi != wifi || lMqtt != mq) {
    tft.fillRect(0, 0, 240, 30, C_BG);
    uint16_t mc = cfg.mode == MODE_AUTO ? C_ACC : cfg.mode == MODE_ON ? C_OK : C_SUB;
    tft.fillRoundRect(8, 5, 70, 22, 6, mc);
    drawCentered(MODE_NAME[cfg.mode], 43, 21, &FreeSans9pt7b, C_TXT);
    tft.setFont(nullptr); tft.setTextSize(1);
    tft.setTextColor(C_SUB); tft.setCursor(150, 12); tft.print("WiFi");
    tft.fillCircle(186, 15, 5, wifi ? C_OK : C_NG);
    tft.setCursor(198, 12); tft.print("A1");
    tft.fillCircle(222, 15, 5, mq ? C_OK : C_NG);
    lMode = cfg.mode; lWifi = wifi; lMqtt = mq;
  }
  // 回転数
  if (force || rpm != lRpm) {
    tft.fillRect(0, 36, 240, 60, C_BG);
    drawCentered(String(rpm), 120, 90, &FreeSansBold24pt7b, C_TXT);
    lRpm = rpm;
  }
  // PWM バー
  if (force || outDuty != lDuty) {
    tft.fillRect(0, 124, 240, 16, C_BG);
    tft.setFont(nullptr); tft.setTextSize(1); tft.setTextColor(C_SUB);
    tft.setCursor(14, 128); tft.print("PWM");
    tft.setTextColor(C_TXT); tft.setCursor(196, 128);
    tft.printf("%3u%%", outDuty);
    tft.fillRect(16, 144, 208, 12, C_BAR);
    tft.fillRect(16, 144, 208 * outDuty / 100, 12, C_ACC);
    lDuty = outDuty;
  }
  // プリンタ状態
  if (force || prState != lState || prPercent != lPct || prRemainMin != lRem) {
    tft.fillRect(0, 168, 240, 52, C_BG);
    uint16_t sc = prPrinting ? C_OK : C_SUB;
    drawCentered(prState, 120, 192, &FreeSansBold12pt7b, sc);
    if (prPrinting && prPercent >= 0) {
      String s = String(prPercent) + "%  /  " + String(prRemainMin) + " min left";
      drawCentered(s, 120, 214, &FreeSans9pt7b, C_TXT);
    }
    lState = prState; lPct = prPercent; lRem = prRemainMin;
  }
  // IP
  String ip = wifi ? WiFi.localIP().toString() : String("no wifi");
  if (force || ip != lIp) {
    tft.fillRect(0, 226, 240, 14, C_BG);
    tft.setFont(nullptr); tft.setTextSize(1); tft.setTextColor(C_SUB);
    tft.setCursor(8, 229); tft.print(String(HOSTNAME) + ".local  " + ip);
    lIp = ip;
  }
}

// LCD を指定の速度で初期化し直す（シリアルの "l <MHz>"。表示が消えたときの切り分け用）
// tft.init() は初期化コマンドをライブラリ既定の速度で送るので、同じ手順をここで指定の速度で送る
void lcdReinit(uint32_t hz) {
  tft.setSPISpeed(hz);
  uint8_t colmod = 0x55;   // 16bit カラー
  tft.sendCommand(ST77XX_SWRESET);            delay(150);
  tft.sendCommand(ST77XX_SLPOUT);             delay(120);
  tft.sendCommand(ST77XX_COLMOD, &colmod, 1); delay(10);
  tft.sendCommand(ST77XX_INVON);              delay(10);
  tft.sendCommand(ST77XX_NORON);              delay(10);
  tft.sendCommand(ST77XX_DISPON);             delay(10);
  tft.setRotation(0);
  drawStatic();
  drawDynamic(true);
  Serial.printf("[LCD] reinit at %lu Hz\n", (unsigned long)hz);
}

// ============================================================
// LED 付きボタン
// ============================================================
const uint8_t BTN_N = sizeof(BTN_LEVELS) / sizeof(BTN_LEVELS[0]);

// 短く押した：AUTO・OFF → 弱、常時ON → 今より 1 段強く、強 → OFF
void buttonShort() {
  uint8_t next = 0;   // 0 は OFF
  if (cfg.mode != MODE_ON) next = BTN_LEVELS[0];
  else for (uint8_t i = 0; i < BTN_N; i++) if (BTN_LEVELS[i] > cfg.manualDuty) { next = BTN_LEVELS[i]; break; }
  if (next) { cfg.mode = MODE_ON; cfg.manualDuty = next; }
  else cfg.mode = MODE_OFF;
  markDirty();
  Serial.printf("[BTN] short -> mode=%s md=%u\n", MODE_NAME[cfg.mode], cfg.manualDuty);
}

// 長押し：AUTO に戻す
void buttonLong() {
  cfg.mode = MODE_AUTO;
  markDirty();
  Serial.println("[BTN] long -> mode=AUTO");
}

void setupButton() {
  pinMode(PIN_BTN, INPUT_PULLUP);
  pinMode(PIN_BTN_LED, OUTPUT);
  digitalWrite(PIN_BTN_LED, LOW);
}

void handleButton() {
  static bool last = HIGH, longDone = false;
  static uint32_t tChg = 0, tDown = 0;
  uint32_t now = millis();
  bool s = digitalRead(PIN_BTN);
  if (s != last && now - tChg > 30) {   // 30ms 以内のばたつきは無視
    tChg = now;
    last = s;
    if (s == LOW) { tDown = now; longDone = false; }
    else if (!longDone) buttonShort();   // 離したときに短押しとして数える
  }
  if (last == LOW && !longDone && now - tDown >= BTN_LONG_MS) { longDone = true; buttonLong(); }

  // ファンを回している間は光らせる
  digitalWrite(PIN_BTN_LED, outDuty > 0 ? HIGH : LOW);
}

// ============================================================
// シリアルコマンド（実機テスト用。115200bps、改行で送る）
//   p <0-100>  PWM デューティを直接指定（10%未満への切り上げもキック始動もしない）
//   p          直接指定をやめて通常制御に戻す
//   on <0-100> 常時ON にして速度を指定（Web の md と同じ。保存される）
//   auto / off モードを切り替える（保存される）
//   b / bl     ボタンを短く押した／長押ししたのと同じ（保存される）
//   l <MHz>    LCD を指定の速度（1〜40MHz、省略時 1MHz）で初期化し直す
//   w          見える Wi-Fi を一覧にする
//   s          状態を1行表示
//   m          1秒ごとの状態表示を ON/OFF
// ============================================================
void printStatus() {
  Serial.printf("[STAT] mode=%s lv=%s duty=%u%%%s rpm=%lu a1=%s printing=%d nozzle=%.0f bed=%.0f wifi=%d mqtt=%d heap=%lu\n",
                MODE_NAME[cfg.mode], LEVEL_NAME[autoLv], outDuty,
                testDuty >= 0 ? "(test)" : kicking ? "(kick)" : "", (unsigned long)rpm,
                prState.c_str(), prPrinting ? 1 : 0, prNozzle, prBed, WiFi.status() == WL_CONNECTED ? 1 : 0,
                mqtt.connected() ? 1 : 0, (unsigned long)ESP.getFreeHeap());
}

void handleSerial() {
  static String line;
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c != '\n') { if (line.length() < 32) line += c; continue; }

    line.trim();
    if (line.startsWith("p")) {
      String arg = line.substring(1);
      arg.trim();
      if (arg.length() == 0) {
        testDuty = -1;
        Serial.println("[TEST] PWM back to normal control");
      } else {
        testDuty = constrain((int)arg.toInt(), 0, 100);
        applyDuty((uint8_t)testDuty);
        Serial.printf("[TEST] PWM %d%%\n", testDuty);
      }
    } else if (line.startsWith("on ") || line == "auto" || line == "off") {
      if (line == "auto") cfg.mode = MODE_AUTO;
      else if (line == "off") cfg.mode = MODE_OFF;
      else { cfg.mode = MODE_ON; cfg.manualDuty = clampDuty(line.substring(3).toInt()); }
      Serial.printf("[TEST] set mode=%s md=%u\n", MODE_NAME[cfg.mode], cfg.manualDuty);
      saveSettings();
    } else if (line == "b") {
      buttonShort();
    } else if (line == "bl") {
      buttonLong();
    } else if (line == "l" || line.startsWith("l ")) {
      int mhz = line.length() > 1 ? line.substring(2).toInt() : 1;
      lcdReinit((uint32_t)constrain(mhz, 1, 40) * 1000000UL);
    } else if (line == "w") {
      printWifiScan();
    } else if (line == "s") {
      printStatus();
    } else if (line == "m") {
      statusLog = !statusLog;
      Serial.printf("[TEST] status log %s\n", statusLog ? "ON" : "OFF");
    } else if (line.length()) {
      Serial.println("commands: p <0-100> | p | on <0-100> | auto | off | b | bl | l <MHz> | w | s | m");
    }
    line = "";
  }

  static uint32_t lastLog = 0;
  if (statusLog && millis() - lastLog >= 1000) { lastLog = millis(); printStatus(); }
}

// ============================================================
void setup() {
  Serial.begin(115200);

  // PWM（最初は停止）
  bool pwmOk = ledcAttach(PIN_PWM, PWM_FREQ, PWM_BITS);
  applyDuty(0);

  // USB でつないでいるときだけ、起動ログが取れるようにモニタの接続を少し待つ
  while (!Serial && millis() < 1500) delay(10);
  Serial.println("\n[BOOT] fanctl");
  Serial.printf("[PWM] %s %luHz %ubit\n", pwmOk ? "OK" : "NG (ledcAttach failed)",
                (unsigned long)PWM_FREQ, PWM_BITS);

  // タコ
  pinMode(PIN_TACH, INPUT);  // 外付け 4.7k で 3V3 へプルアップ済み
  attachInterrupt(digitalPinToInterrupt(PIN_TACH), onTach, FALLING);

  loadSettings();
  Serial.printf("[CFG] mode=%s pd=%u cd=%u md=%u\n", MODE_NAME[cfg.mode],
                cfg.printDuty, cfg.coolDuty, cfg.manualDuty);

  // LCD
  SPI.begin(PIN_LCD_SCL, -1, PIN_LCD_SDA, -1);
  tft.init(240, 240, SPI_MODE3);
  tft.setSPISpeed(LCD_SPI_HZ);
  tft.setRotation(0);   // 向きが違えば 1〜3 に
  drawStatic();
  drawCentered("Wi-Fi...", 120, 192, &FreeSansBold12pt7b, C_SUB);
  Serial.println("[LCD] init done");

  setupButton();

  // Wi-Fi（ホスト名は WiFi.mode() の中で設定されるので、その前に指定する）
  if (strcmp(WIFI_SSID, "YOUR_SSID") == 0) Serial.println("[WiFi] secrets.h is still the template");
  WiFi.setHostname(HOSTNAME);
  WiFi.onEvent(onWifiDisconnected, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 20000) delay(200);
  lastWifiTry = millis();
  Serial.printf("[WiFi] %s %s\n", WiFi.status() == WL_CONNECTED ? "OK" : "NG",
                WiFi.localIP().toString().c_str());

  MDNS.begin(HOSTNAME);
  MDNS.addService("http", "tcp", 80);
  setupWeb();
  Serial.printf("[WEB] http://%s.local/\n", HOSTNAME);

  // MQTT（A1 は自己署名証明書なので検証しない。LAN内のみで使う前提）
  topicReport  = String("device/") + PRINTER_SERIAL + "/report";
  topicRequest = String("device/") + PRINTER_SERIAL + "/request";
  tls.setInsecure();
  tls.setConnectionTimeout(2000);  // 既定は 30秒。A1 の電源が切れているとその間 loop が止まる
  tls.setHandshakeTimeout(10);     // 秒。既定は 120秒
  mqtt.setServer(PRINTER_IP, 8883);
  mqtt.setCallback(onMqtt);
  if (!mqtt.setBufferSize(40 * 1024)) Serial.println("[MQTT] setBufferSize failed");  // A1 の全量レポートが入る大きさ
  mqtt.setKeepAlive(30);
  mqtt.setSocketTimeout(5);        // CONNACK などを待つ秒数。既定は 15秒

  drawDynamic(true);
}

void loop() {
  wifiMaintain();
  mqttMaintain();
  server.handleClient();
  handleSerial();
  updateRpm();
  updateFan();
  handleButton();
  saveIfDirty();

  static uint32_t lastDraw = 0;
  if (millis() - lastDraw > 250) { drawDynamic(false); lastDraw = millis(); }
}
