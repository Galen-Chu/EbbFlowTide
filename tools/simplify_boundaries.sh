#!/usr/bin/env bash
# 從 taiwan-atlas 重新產生網站用的簡化邊界（mapshaper）。
#   縣市：counties-10t 簡化到 25%（全台尺度看不出差別）
#   鄉鎮：towns-10t 只留 towns 物件，簡化到 40%（放大到單一縣市時仍平順）
# 用法：bash tools/simplify_boundaries.sh   （需要 Node.js）
set -euo pipefail
tmp=$(mktemp -d)
npm install --no-save --prefix "$tmp" taiwan-atlas mapshaper@0.6 >/dev/null
atlas="$tmp/node_modules/taiwan-atlas"
ms="$tmp/node_modules/.bin/mapshaper"
"$ms" -i "$atlas/counties-10t.json" -simplify 25% keep-shapes planar \
  -o site/data/counties.json format=topojson quantization=1e5
"$ms" -i "$atlas/towns-10t.json" -drop target=counties,nation -simplify 40% keep-shapes planar \
  -o site/data/towns.json format=topojson quantization=1e5
rm -rf "$tmp"
