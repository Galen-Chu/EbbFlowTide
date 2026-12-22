#!/usr/bin/env bash
# 一次裝好開發與驗收需要的工具，版本與 CI（.github/workflows/test.yml）相同。可重複執行。
#
#   devkit/setup.sh                 # 建 .venv、裝 Python 套件與 Chromium、下載 d3／topojson／axe-core
#   devkit/setup.sh --system        # 不建 .venv，裝進目前的 Python（已在虛擬環境或容器裡時用）
#   devkit/setup.sh --lighthouse    # 另外安裝 Lighthouse 12.3.0（devkit/check.sh --lighthouse 會用到）
#
# 完成後：source .devkit/env.sh
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd)

PYTEST=8.3.4 PLAYWRIGHT=1.49.1 AXE=4.14.1 LIGHTHOUSE=12.3.0 D3=7.9.0 TOPOJSON=3.0.2
SYSTEM=0 WITH_LH=0
for a in "$@"; do
  case "$a" in
    --system) SYSTEM=1 ;;
    --lighthouse) WITH_LH=1 ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "不認得的參數：$a" >&2; exit 2 ;;
  esac
done

say() { printf '\n\033[1m== %s\033[0m\n' "$*"; }
mkdir -p .devkit

say "Python（CI 用 3.12；管線只用標準函式庫）"
if [ "$SYSTEM" = 1 ] || [ -n "${VIRTUAL_ENV:-}" ]; then
  PY=$(command -v python3 || command -v python)
else
  [ -x .venv/bin/python ] || python3 -m venv .venv
  PY="$ROOT/.venv/bin/python"
fi
"$PY" -c 'import sys; v=sys.version_info; print(f"Python {v.major}.{v.minor}.{v.micro}"); sys.exit(v < (3, 10))' \
  || { echo "需要 Python 3.10 以上（CI 用 3.12）" >&2; exit 1; }
pipi() { "$PY" -m pip install -q "$@" 2>/dev/null || "$PY" -m pip install -q --break-system-packages "$@"; }
"$PY" -c 'import pytest' 2>/dev/null || pipi "pytest==$PYTEST"

say "Playwright 與 Chromium"
if "$PY" devkit/probe_browser.py; then
  echo "已經可以用，保留不動（CI 用 Playwright $PLAYWRIGHT；測試不依賴特定版本）"
else
  rc=$?
  if [ $rc = 2 ]; then pipi "playwright==$PLAYWRIGHT"   # 還沒裝 Playwright 才裝；已裝的不換，免得對不上已安裝的瀏覽器
  else echo "已安裝的 Playwright 啟動不了 Chromium，嘗試下載對應的瀏覽器" >&2; fi
  "$PY" -m playwright install chromium >/dev/null 2>&1 || true
  "$PY" devkit/probe_browser.py || {
    echo "Chromium 無法啟動。Linux 可能缺系統套件：$PY -m playwright install --with-deps chromium；" >&2
    echo "或網路擋住 playwright.azureedge.net，請在可連線的環境安裝。" >&2; exit 1; }
fi

say "前端函式庫與 axe-core（離線跑 e2e 用；與 cdnjs 檔案逐位元組相同）"
LIBS="$ROOT/.devkit/libs"
if command -v npm >/dev/null; then
  pkgs=("d3@$D3" "topojson@$TOPOJSON" "axe-core@$AXE")
  [ "$WITH_LH" = 1 ] && pkgs+=("lighthouse@$LIGHTHOUSE")
  npm install --silent --no-save --no-audit --no-fund --prefix .devkit "${pkgs[@]}" >/dev/null
  rm -rf "$LIBS" && ln -s "$ROOT/.devkit/node_modules" "$LIBS"
  "$PY" tools/check_sri.py --local "$LIBS" >/dev/null && echo "OK（SRI 與 npm 副本一致）"
else
  echo "找不到 npm：略過。e2e 需要能連到 cdnjs，可及性測試會跳過。" >&2
fi

cat > .devkit/env.sh <<EOF
# 由 devkit/setup.sh 產生；source .devkit/env.sh
export EBB_PY="$PY"
if [ -d "$ROOT/.venv" ] && [ "$SYSTEM" = 0 ]; then export PATH="$ROOT/.venv/bin:\$PATH"; fi
if [ -f "$LIBS/d3/dist/d3.min.js" ]; then export LOCAL_LIBS="$LIBS"; fi
if [ -f "$LIBS/axe-core/axe.min.js" ]; then export AXE_PATH="$LIBS/axe-core/axe.min.js"; fi
if [ -x "$LIBS/.bin/lighthouse" ]; then export LIGHTHOUSE_BIN="$LIBS/.bin/lighthouse"; fi
EOF

say "完成"
echo "下一步：source .devkit/env.sh && devkit/check.sh"
