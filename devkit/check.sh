#!/usr/bin/env bash
# 在本機跑 CI 會跑的檢查，最後印出摘要。開 PR 前執行；全部 PASS 才開。
#
#   devkit/check.sh                # 單元測試＋資料防線（含「site/data 與重新建置一致」）、SRI、e2e＋可及性、提交衛生
#   devkit/check.sh --quick        # 只跑單元測試（含資料防線）與提交衛生，約 10 秒
#   devkit/check.sh --lighthouse   # 另外跑 Lighthouse 三次取中位數（需 setup.sh --lighthouse）
#
# 先執行過 devkit/setup.sh；本腳本會自動 source .devkit/env.sh。
set -uo pipefail
cd "$(dirname "$0")/.."
[ -f .devkit/env.sh ] && source .devkit/env.sh
PY=${EBB_PY:-$(command -v python3)}
QUICK=0 LH=0
for a in "$@"; do
  case "$a" in
    --quick) QUICK=1 ;;
    --lighthouse) LH=1 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "不認得的參數：$a" >&2; exit 2 ;;
  esac
done

declare -a NAMES RESULTS
LOG=.devkit/check.log; mkdir -p .devkit; : > "$LOG"
step() {  # step "名稱" 指令...
  local name=$1; shift
  [ -t 1 ] && printf '[ .... ] %s\r' "$name"
  echo "=== $name" >>"$LOG"
  if "$@" >>"$LOG" 2>&1; then printf '[ PASS ] %s\n' "$name"; RESULTS+=(PASS); else printf '[ FAIL ] %s\n' "$name"; RESULTS+=(FAIL); fi
  NAMES+=("$name")
}
warn() { printf '[ WARN ] %s：%s\n' "$1" "$2"; NAMES+=("$1"); RESULTS+=(WARN); }

hygiene() {
  local base; base=$(git merge-base HEAD origin/main 2>/dev/null || git merge-base HEAD main 2>/dev/null || echo HEAD)
  local changed; changed=$( (git diff --name-only "$base"; git diff --name-only --cached; git ls-files --others --exclude-standard) | sort -u)
  local bad=0
  if grep -E '(^pipeline/raw/|\.csv$|\.zip$|\.tif$)' <<<"$changed"; then echo "不要提交原始檔（CSV、ZIP、GeoTIFF、pipeline/raw/）"; bad=1; fi
  if grep -q '^data/' <<<"$changed" && [[ "$(git rev-parse --abbrev-ref HEAD)" != data/* ]]; then
    echo "data/ 期別檔只能由 fetch-*.yml 的資料 PR 修改：$(echo "$changed" | grep '^data/' | head -3 | tr '\n' ' ')"; bad=1; fi
  if grep -qE '^(site|pipeline|tools)/' <<<"$changed" && ! grep -qx 'CHANGELOG.md' <<<"$changed"; then
    echo "改了 site/、pipeline/ 或 tools/，但沒有更新 CHANGELOG.md 的 [Unreleased]"; bad=1; fi
  if grep -nE '<script>|<script [^>]*>[^<]' site/index.html | grep -v 'src='; then echo "index.html 出現 inline script（CSP 不允許）"; bad=1; fi
  return $bad
}

echo "Ebb & Flow 本機檢查（詳細紀錄：$LOG）"
echo
step "單元測試＋資料防線（pytest）" "$PY" -m pytest -q --ignore=tests/e2e
step "提交衛生" hygiene

if [ "$QUICK" = 0 ]; then
  if [ -n "${LOCAL_LIBS:-}" ]; then step "SRI（CDN，不通時比對 npm 副本）" "$PY" tools/check_sri.py --local "$LOCAL_LIBS"
  else step "SRI（需要連到 cdnjs）" "$PY" tools/check_sri.py; fi
  if [ -z "${AXE_PATH:-}" ]; then warn "可及性（axe）" "未設定 AXE_PATH，e2e 會略過可及性；請執行 devkit/setup.sh"; fi
  step "端對端＋可及性（Playwright）" "$PY" -m pytest -q tests/e2e
  if [ "$LH" = 1 ]; then
    lighthouse_run() {
      [ -n "${LIGHTHOUSE_BIN:-}" ] || { echo "請先執行 devkit/setup.sh --lighthouse"; return 1; }
      local port=8765; (cd site && exec "$PY" -m http.server $port >/dev/null 2>&1) & local pid=$!; sleep 2
      export CHROME_PATH=$("$PY" -c "from playwright.sync_api import sync_playwright as s; p=s().start(); print(p.chromium.executable_path); p.stop()")
      local ok=0
      for i in 1 2 3; do
        "$LIGHTHOUSE_BIN" "http://127.0.0.1:$port/index.html" --quiet --chrome-flags="--headless=new --no-sandbox" \
          --only-categories=performance,accessibility,best-practices --output=json --output-path=".devkit/lighthouse-$i.json" || ok=1
      done
      kill $pid 2>/dev/null
      [ $ok = 0 ] && "$PY" tests/e2e/lighthouse_check.py .devkit/lighthouse-{1,2,3}.json
    }
    step "Lighthouse（三次中位數）" lighthouse_run
  fi
fi

echo
fails=0; for r in "${RESULTS[@]}"; do [ "$r" = FAIL ] && fails=$((fails+1)); done
if [ $fails = 0 ]; then echo "全部通過。可以開 PR（說明裡附上驗證方式與檔案大小變化）。"
else echo "$fails 項失敗。看 $LOG 的最後幾行，或單獨重跑該項；不要改測試或放寬預算來讓它通過。"; tail -25 "$LOG"; fi
exit $fails
