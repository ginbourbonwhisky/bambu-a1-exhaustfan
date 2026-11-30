/*
  boardtest : 基板（AE-D）の試験用ファーム。fanctl を入れる前に、はんだのショートと部品のつながりを XIAO 自身で調べる
  ------------------------------------------------------------
  ・XIAO をソケットに挿し、USB だけでつなぐ（J1 とファンは挿さない）
  ・起動すると LCD に色の帯を出す（上から赤・緑・青、真ん中に白い四角と TEST）。LCD を挿していなければ何も起きない
  ・"t" で XIAO の 11 本のピンを調べる：GND・3V3 へのショート、ピンどうしのショート、R1・R2 がつながっているか
      ピンは弱い力（CAP_0）で一瞬だけ出す。GND・3V3 に直結しているピンは出さない
      LCD のピンも動かすので、LCD の絵はこわれる（"l" で描き直す。直らなければ USB を挿し直す）
  ・ボタンを押している間だけ LED が光る。押す・離すをシリアルに出す
  ・シリアル 115200bps。"h" で一覧
  ビルドと書き込み：arduino-cli compile boardtest / arduino-cli upload -p <ポート> boardtest
  終わったら fanctl を書き戻す
*/

#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <Fonts/FreeSansBold24pt7b.h>
#include "driver/gpio.h"

// fanctl と同じピン
const int PIN_PWM     = 10;  // D10
const int PIN_TACH    = 20;  // D7
const int PIN_BTN_LED = 21;  // D6
const int PIN_LCD_SCL = 5;   // D3
const int PIN_LCD_SDA = 4;   // D2
const int PIN_BTN     = 6;   // D4
const int PIN_LCD_DC  = 3;   // D1

const uint32_t LCD_SPI_HZ = 32000000;  // fanctl と同じ

Adafruit_ST7789 tft(&SPI, -1, PIN_LCD_DC, -1);  // CS なし / RES は 3V3 直結
bool lcdOn = false;

// ============================================================
// ピンを調べる
// ============================================================
// 基板の上で、何も挿していないときに期待する状態
enum Kind { FREE, STRAP, LCDPIN, BTN, LED, TACH_R, PWM_R };
struct Pin { const char *name; uint8_t gpio; Kind kind; const char *what; };
const Pin PINS[] = {
  {"D0", 2, STRAP, "空き（起動用）"},
  {"D1", 3, LCDPIN, "LCD の DC"},
  {"D2", 4, LCDPIN, "LCD の SDA"},
  {"D3", 5, LCDPIN, "LCD の SCL"},
  {"D4", 6, BTN, "ボタン"},
  {"D5", 7, FREE, "空き"},
  {"D6", 21, LED, "R3 → ボタンの LED"},
  {"D7", 20, TACH_R, "TACH（R2 で 3V3 へ）"},
  {"D8", 8, STRAP, "空き（起動用）"},
  {"D9", 9, STRAP, "空き（起動用・XIAO の BOOT ボタン）"},
  {"D10", 10, PWM_R, "R1 → Q1 の B"},
};
const int N = sizeof(PINS) / sizeof(PINS[0]);

// プルアップ・プルダウンで読んだ結果と、逆に出して読み返した結果から分ける
enum Rail { R_FREE, R_GND_R, R_GND, R_3V3_R, R_3V3, R_MID };
const char *RAIL_NAME[] = {"どこにも引かれていない", "GND へ抵抗ごし", "GND に直結", "3V3 へ抵抗ごし", "3V3 に直結", "中くらいの電圧"};

gpio_num_t gp(int i) { return (gpio_num_t)PINS[i].gpio; }

void setIn(int i, gpio_pull_mode_t pull) {
  gpio_set_direction(gp(i), GPIO_MODE_INPUT);
  gpio_set_pull_mode(gp(i), pull);
}

void allIn(gpio_pull_mode_t pull) {
  for (int i = 0; i < N; i++) setIn(i, pull);
  delay(2);
}

// i を弱い力で level にして読み返す。抵抗ごしなら出した値になり、直結なら負けて逆になる
int driveRead(int i, int level) {
  gpio_set_drive_capability(gp(i), GPIO_DRIVE_CAP_0);
  gpio_set_level(gp(i), level);
  gpio_set_direction(gp(i), GPIO_MODE_INPUT_OUTPUT);
  delayMicroseconds(200);
  return gpio_get_level(gp(i));
}

// 0 OK・1 注意・2 NG
int judge(int i, Rail r, const char **msg) {
  *msg = "";
  switch (PINS[i].kind) {
    case FREE:
      return r == R_FREE ? 0 : 2;
    case STRAP:
      if (r == R_3V3_R) *msg = "XIAO 本体のプルアップ";
      return r == R_FREE || r == R_3V3_R ? 0 : 2;
    case LCDPIN:
      if (r == R_FREE) return 0;
      if (r == R_3V3_R) { *msg = "LCD を挿しているなら LCD の中のプルアップかも"; return 1; }
      return 2;
    case BTN:
      if (r == R_FREE) return 0;
      if (r == R_GND) { *msg = "ボタンを押している？ 押していないならショート"; return 1; }
      return 2;
    case LED:
      if (r == R_GND_R) *msg = "R3 と LED ごし";
      if (r == R_GND) *msg = "D6 の線か R3 の左の足が GND に触れている";
      return r == R_FREE || r == R_GND_R ? 0 : 2;
    case TACH_R:
      if (r == R_FREE) *msg = "R2 がつながっていない（D7 → R2 の左の足、R2 の右の足 → 3V3）";
      return r == R_3V3_R ? 0 : 2;
    case PWM_R:
      if (r == R_FREE) *msg = "R1 か Q1 の B・E がつながっていない";
      if (r == R_3V3_R) *msg = "Q1 の B か R1 が 3V3 に触れている？";
      return r == R_GND_R ? 0 : 2;
  }
  return 2;
}

void setupIo();

void scan() {
  bool hadLcd = lcdOn;
  if (lcdOn) { SPI.end(); lcdOn = false; }
  for (int i = 0; i < N; i++) gpio_reset_pin(gp(i));

  int pu[N], pd[N];
  Rail rail[N];
  allIn(GPIO_PULLUP_ONLY);
  for (int i = 0; i < N; i++) pu[i] = gpio_get_level(gp(i));
  allIn(GPIO_PULLDOWN_ONLY);
  for (int i = 0; i < N; i++) pd[i] = gpio_get_level(gp(i));

  // GND・3V3 へ引かれているピンは、逆に出してみて抵抗ごしか直結かを分ける
  allIn(GPIO_FLOATING);
  for (int i = 0; i < N; i++) {
    if (pu[i] && !pd[i]) rail[i] = R_FREE;
    else if (!pu[i] && !pd[i]) rail[i] = driveRead(i, 1) ? R_GND_R : R_GND;
    else if (pu[i] && pd[i]) rail[i] = driveRead(i, 0) ? R_3V3 : R_3V3_R;
    else rail[i] = R_MID;
    setIn(i, GPIO_FLOATING);
  }

  // ピンどうし：1 本ずつ LOW にして（ほかはプルアップ）、HIGH にして（ほかはプルダウン）、ついてくるピンを探す
  bool link[N][N] = {};
  for (int i = 0; i < N; i++) {
    if (rail[i] == R_GND || rail[i] == R_3V3) continue;  // 直結のピンは出さない
    for (int j = 0; j < N; j++) if (j != i) setIn(j, GPIO_PULLUP_ONLY);
    delay(1);
    driveRead(i, 0);
    for (int j = 0; j < N; j++) if (j != i && pu[j] && !gpio_get_level(gp(j))) link[i][j] = link[j][i] = true;
    for (int j = 0; j < N; j++) if (j != i) setIn(j, GPIO_PULLDOWN_ONLY);
    delay(1);
    driveRead(i, 1);
    for (int j = 0; j < N; j++) if (j != i && !pd[j] && gpio_get_level(gp(j))) link[i][j] = link[j][i] = true;
    setIn(i, GPIO_FLOATING);
  }
  allIn(GPIO_FLOATING);
  for (int i = 0; i < N; i++) gpio_set_drive_capability(gp(i), GPIO_DRIVE_CAP_DEFAULT);  // LCD の SPI や LED が弱いままにならないように
  setupIo();

  int ng = 0, warn = 0;
  Serial.println("[SCAN] ---- ピンを調べた（PU = プルアップで読んだ値、PD = プルダウンで読んだ値）----");
  for (int i = 0; i < N; i++) {
    const char *msg;
    int j = judge(i, rail[i], &msg);
    if (j == 2) ng++;
    if (j == 1) warn++;
    Serial.printf("[SCAN] %-3s PU=%d PD=%d  %-4s %s  ／%s%s%s\n", PINS[i].name, pu[i], pd[i],
                  j == 0 ? "OK" : j == 1 ? "注意" : "NG", RAIL_NAME[rail[i]], PINS[i].what,
                  *msg ? "  → " : "", msg);
  }
  for (int i = 0; i < N; i++)
    for (int j = i + 1; j < N; j++)
      if (link[i][j]) { ng++; Serial.printf("[LINK] NG  %s と %s がつながっている\n", PINS[i].name, PINS[j].name); }
  Serial.printf("[RESULT] NG %d  注意 %d\n", ng, warn);
  if (hadLcd) Serial.println("[SCAN] LCD の絵はこわれたかもしれない（l で描き直す）");
}

// ============================================================
// LCD
// ============================================================
// LCD の 3 本が GND に引かれていないか、プルアップだけで見る（こわれた LCD に出力をぶつけない）
bool lcdPinsFree() {
  const int pins[] = {PIN_LCD_DC, PIN_LCD_SDA, PIN_LCD_SCL};
  const char *names[] = {"D1（DC）", "D2（SDA）", "D3（SCL）"};
  for (int p : pins) pinMode(p, INPUT_PULLUP);
  delay(2);
  bool ok = true;
  for (int k = 0; k < 3; k++) {
    if (digitalRead(pins[k]) == LOW) {
      Serial.printf("[LCD] やめた：%s が GND に引かれている\n", names[k]);
      ok = false;
    }
  }
  return ok;
}

void drawPattern() {
  tft.fillRect(0, 0, 240, 80, ST77XX_RED);
  tft.fillRect(0, 80, 240, 80, ST77XX_GREEN);
  tft.fillRect(0, 160, 240, 80, ST77XX_BLUE);
  tft.fillRoundRect(40, 90, 160, 60, 8, ST77XX_WHITE);
  int16_t x1, y1;
  uint16_t w, h;
  tft.setFont(&FreeSansBold24pt7b);
  tft.getTextBounds("TEST", 0, 137, &x1, &y1, &w, &h);
  tft.setTextColor(ST77XX_BLACK);
  tft.setCursor(120 - (int16_t)w / 2 - x1, 137);
  tft.print("TEST");
}

void lcdStart(uint32_t hz) {
  if (lcdOn) { SPI.end(); lcdOn = false; }
  if (!lcdPinsFree()) return;
  SPI.begin(PIN_LCD_SCL, -1, PIN_LCD_SDA, -1);
  tft.init(240, 240, SPI_MODE3);
  tft.setSPISpeed(hz);
  tft.setRotation(0);
  drawPattern();
  lcdOn = true;
  Serial.printf("[LCD] 描いた %luMHz（見えるのは LCD を挿しているときだけ）\n", (unsigned long)(hz / 1000000));
}

// ============================================================
// ボタンと LED
// ============================================================
uint32_t presses = 0;
bool btnDown = false;
uint32_t blinkUntil = 0;

void setupIo() {
  pinMode(PIN_BTN, INPUT_PULLUP);
  pinMode(PIN_BTN_LED, OUTPUT);
  digitalWrite(PIN_BTN_LED, LOW);
  pinMode(PIN_PWM, OUTPUT);   // Q1 を OFF のままにする
  digitalWrite(PIN_PWM, LOW);
  pinMode(PIN_TACH, INPUT);
}

void handleButton() {
  static bool last = false;
  static uint32_t tChange = 0;
  bool raw = digitalRead(PIN_BTN) == LOW;
  if (raw != last) { last = raw; tChange = millis(); }
  if (raw != btnDown && millis() - tChange > 30) {
    btnDown = raw;
    if (btnDown) presses++;
    Serial.printf("[BTN] %s（押したのは %lu 回目）\n", btnDown ? "押した" : "離した", (unsigned long)presses);
  }
  bool blink = (int32_t)(blinkUntil - millis()) > 0 && (millis() / 500) % 2 == 0;
  digitalWrite(PIN_BTN_LED, btnDown || blink);
}

// ============================================================
// シリアル
// ============================================================
void help() {
  Serial.println("commands: t（ピンを調べる）| l [MHz]（LCD を描き直す。省略時 32）| k（LED を 3 回光らせる）| s（状態）| h");
}

void handleSerial() {
  static String line;
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c != '\n') { if (line.length() < 32) line += c; continue; }
    line.trim();
    if (line == "t") {
      scan();
    } else if (line == "l" || line.startsWith("l ")) {
      int mhz = line.length() > 1 ? line.substring(2).toInt() : 32;
      lcdStart((uint32_t)constrain(mhz, 1, 40) * 1000000UL);
    } else if (line == "k") {
      blinkUntil = millis() + 3000;
      Serial.println("[LED] 3 回光らせる");
    } else if (line == "s") {
      Serial.printf("[STAT] LCD=%s ボタン=%s 押した回数=%lu\n", lcdOn ? "描いた" : "なし",
                    btnDown ? "押している" : "離している", (unsigned long)presses);
    } else if (line.length()) {
      help();
    }
    line = "";
  }
}

// ============================================================
void setup() {
  Serial.begin(115200);
  setupIo();
  while (!Serial && millis() < 1500) delay(10);
  Serial.println("\n[BOOT] boardtest");
  lcdStart(LCD_SPI_HZ);
  help();
}

void loop() {
  handleSerial();
  handleButton();
  delay(2);
}
