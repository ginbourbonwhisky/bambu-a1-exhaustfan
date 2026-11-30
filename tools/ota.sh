#!/bin/sh
# fanctl を Wi-Fi で書き換える（USB なし）。fanctl/secrets.h の OTA_PASSWORD を使う
#
#     sh tools/ota.sh                  fanctl.local へ
#     sh tools/ota.sh 192.168.1.127    IP を指定（fanctl.local が見つからないとき）
#
# ビルドしてから http://<host>/update へ送る。書き換えが終わると fanctl は再起動する（設定は消えない）
set -eu
cd "$(dirname "$0")/.."

host="${1:-fanctl.local}"
pass=$(sed -n 's/^const char \*OTA_PASSWORD *= *"\(.*\)";.*/\1/p' fanctl/secrets.h)
if [ -z "$pass" ] || [ "$pass" = "CHANGE_ME" ]; then
  echo "fanctl/secrets.h の OTA_PASSWORD が空か、ひな形のままです" >&2
  exit 1
fi

arduino-cli compile --warnings all --output-dir build/fanctl fanctl

echo "書き込み中（http://$host/update）…"
# パスワードはコマンドラインに出さない（ps で見えないよう、curl の設定として標準入力から渡す）
# Origin は fanctl 側の CSRF の確かめに要る（Host と同じにする）
resp=$(printf 'user = "fanctl:%s"\n' "$pass" |
  curl -4 -sS -f -K - -H "Origin: http://$host" -F "firmware=@build/fanctl/fanctl.ino.bin" "http://$host/update")
case "$resp" in
  *Success*) echo "書き換えました。fanctl が再起動します" ;;
  *) echo "書き換えられませんでした：$resp" >&2; exit 1 ;;
esac
