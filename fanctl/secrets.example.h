// secrets.h のひな形。
// このファイルを同じフォルダに secrets.h という名前でコピーし、中身を書き換える。
// secrets.h は .gitignore に入っているので、Git には上がらない。
#pragma once

const char *WIFI_SSID      = "YOUR_SSID";
const char *WIFI_PASS      = "YOUR_PASSWORD";
const char *PRINTER_IP     = "192.168.1.50";     // A1 の IPアドレス（ルーターで固定しておく）
const char *PRINTER_SERIAL = "YOUR_A1_SERIAL";   // A1 のシリアル番号（大文字）
const char *ACCESS_CODE    = "12345678";         // A1 のアクセスコード（8桁）
const char *OTA_PASSWORD   = "CHANGE_ME";        // Wi-Fi で書き換えるときのパスワード（8 文字以上。tools/ota.sh が使う。ひな形のままだと書き換えはできない）
