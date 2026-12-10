#!/bin/bash
# 快速检查和风天气接口是否通
KEY=$(grep '^QWEATHER_KEY=' .env | cut -d= -f2)
HOST=$(grep '^QWEATHER_HOST=' .env | cut -d= -f2)
echo "Host: $HOST"
echo "Key : ${KEY:0:8}...${KEY: -4}"
echo
for loc in "85.78,43.45" "85.99,43.32"; do
  printf "  %-14s " "$loc"
  code=$(curl -s -o /tmp/qw.json -w "%{http_code}" -m 15 \
    "https://$HOST/v7/weather/now?location=$loc&key=$KEY&lang=zh")
  echo -n "HTTP $code  "
  head -c 120 /tmp/qw.json 2>/dev/null
  echo
done
