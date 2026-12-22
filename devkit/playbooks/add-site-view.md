# 網站新增一種檢視、切換或狀態

範例：國內遷徙的「淨遷徙／自然增加」切換（PR #55）、山影（#59）、海流（#63）。全部程式在 `site/app.js`，沒有建置步驟。

## 清單

| 項目 | 在哪裡 | 注意 |
| --- | --- | --- |
| 狀態 | `S={…}` | 預設值要等於「沒有這個功能時」的畫面 |
| 按鈕 | `index.html` | `<button class="btn" aria-pressed="false">`；可見文字要包含在無障礙名稱裡（不要讓 `aria-label` 和畫面文字不同，axe 4.14 會擋） |
| 事件 | `app.js` 底部 `$('id').onclick=…` | 改狀態後呼叫 `draw()`；同步 `aria-pressed` |
| 網址 | `stateHash()`、`applyState()` | 只在非預設值時寫進 hash；舊網址（沒有這個參數）必須照常開啟 |
| 繪圖 | `draw()`（縣市）、`townSpec()`（鄉鎮下鑽） | 顏色不是唯一的資訊：提示框與側欄要有數字 |
| 圖例與說明 | `legend`、`$('selNote')`、`$('yrNote')` | 寫明資料定義與限制 |
| 英文 | 動態文字用 `isEn()?'English':'中文'`；靜態 HTML 放 `STATIC_HTML.en`、屬性放 `STATIC_ATTRS.en` | 縣市、鄉鎮英文名用 `COUNTYENG`／`TOWNENG`，不要自己翻 |
| CSV | `buildCsv()` | 新檢視的數字也要能下載，且只輸出已抑制的值（`<10`） |
| 延遲載入 | 參考 `ensureHill()`／`ensureSea()` | 大檔案按下開關才 `fetch`；失敗時關掉開關並顯示訊息（參考 `seaFail`） |
| 手機 | `@media (max-width:900px)` | 控制項在地圖上方、詳細資料在下方 |

## 不要做

- 不加 inline script、`onclick="…"` 屬性或 `eval`（CSP 會擋）。
- 不加新的 CDN 函式庫；真的需要時要加 SRI、更新 CSP，並讓 `tools/check_sri.py` 通過。
- 不在首次載入時多讀大檔：`flows.json` 有預算（`devkit/budgets.json`）。

## 測試（`tests/e2e/test_site.py`）

至少一個 e2e 測試：
1. 點開關後畫面與 `aria-pressed` 改變；
2. 數字與 `site/data` 一致（從 `flows()`／`towns_data()` 讀，不要寫死）；
3. hash 可以重現同一個畫面；
4. 沒有主控台錯誤（`page.errors == []`）。

資料可能不完整的年份（例如 `changeGaps`）也要測：開關隱藏或加註。

## 驗收

```bash
devkit/check.sh
python devkit/shot.py "#mode=migration&y=2025&v=nat" "#mode=migration&y=2025&v=nat&c=J&town=1"
```

打開 `.devkit/shots/` 的截圖，中英 × 1280／390 都要看：文字有沒有溢出、標籤有沒有重疊、排名標題和數字正負號是否一致（例如全部為負時不要寫「增加率最高」）。改了版面或載入方式再跑 `devkit/check.sh --lighthouse`。
