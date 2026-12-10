#!/bin/bash
# 并行分片下载 Copernicus DEM 瓦片（curl 长连接，避免反复 TLS 握手）
set -u
BASE="https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com"
DIR="$(cd "$(dirname "$0")/.." && pwd)/data/dem"
PARTS=10
mkdir -p "$DIR"; cd "$DIR"

tile_size() {
  curl -s -D - -o /dev/null --max-time 30 -r 0-0 "$1" \
    | tr -d '\r' | awk '/^[Cc]ontent-[Rr]ange/{split($3,a,"/"); print a[2]}'
}

get_tile() {
  local tile="$1"
  local name="Copernicus_DSM_COG_10_${tile}_DEM"
  local url="$BASE/$name/$name.tif"
  local out="${tile}.tif"
  if [ -f "$out" ]; then echo "[skip] $tile"; return; fi
  local size; size=$(tile_size "$url")
  if [ -z "$size" ]; then echo "[FAIL] $tile 无法获取大小"; return; fi
  local step=$(( (size + PARTS - 1) / PARTS ))
  echo "[get ] $tile size=$((size/1024/1024))MB parts=$PARTS"
  local i
  for i in $(seq 0 $((PARTS-1))); do
    local s=$((i*step)); local e=$((s+step-1)); [ $e -ge $size ] && e=$((size-1))
    if [ -f "${out}.p$i" ] && [ $(stat -f%z "${out}.p$i") -eq $((e-s+1)) ]; then continue; fi
    ( curl -s --retry 8 --retry-delay 2 --connect-timeout 20 --max-time 900 \
        -r "$s-$e" -o "${out}.p$i" "$url" ) &
  done
  wait
  : > "$out"
  for i in $(seq 0 $((PARTS-1))); do cat "${out}.p$i" >> "$out"; done
  rm -f "${out}".p*
  if [ $(stat -f%z "$out") -eq "$size" ]; then
    echo "[done] $tile $((size/1024/1024))MB"
  else
    echo "[BAD ] $tile 大小不符"; rm -f "$out"
  fi
}

for t in "$@"; do get_tile "$t" & done
wait
echo "ALL TILES FINISHED"
ls -lh "$DIR"/*.tif
