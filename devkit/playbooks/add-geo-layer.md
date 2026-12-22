# 新增地理圖層（地形、海流、地層下陷、海岸線、建物高度）

範例：山影（`tools/build_hillshade.py`，PR #59）、海流（`tools/build_currents.py`，PR #63）。
動手前讀 [docs/geo-roadmap.md](../../docs/geo-roadmap.md) 該層的「判斷」與「已知陷阱」。

## 1. 先確認三件事（寫在 PR 說明）

| 問題 | 為什麼 |
| --- | --- |
| **授權**：資料集頁面寫的授權條款（截圖或引用原文） | 政府資料開放授權條款可用；CC BY-NC-SA 的衍生資料要另放資料夾並附授權檔 |
| **能不能年年比**：每期定義、製作方式是否一致 | 不一致就只能當靜態底圖。例：DTM 各版本不能相減；海岸線「重新數化」不是真實變化 |
| **隱私**：有沒有個人或個別建案資訊 | 有（如使照的起造人、地址）就只能在工具裡加總，原始資料不能進 repo |

## 2. 離線工具 `tools/build_<layer>.py`

- 只用 Python 標準函式庫（參考 `build_currents.py` 自己讀 GeoTIFF）；需要第三方套件時先在 issue 討論。
- 下載的原始檔放暫存資料夾，**不提交**；輸出到 `site/data/<layer>.json`（或小圖檔）。
- 輸出裡記錄：`source`（名稱、機關、網址、授權，中英文）、原始檔 `sha256`、`built`。
- 對官方伺服器有禮貌：請求間隔、重試上限、自訂 User-Agent。
- 單元測試 `tests/test_<layer>.py`：用小的假資料測解析、座標、單位與輸出結構。

## 3. 網站

照 [add-site-view.md](add-site-view.md)，另外：

- **預設關閉，按下開關才載入**（`ensureHill()` 模式），不影響首次載入與 Lighthouse。
- 投影：網站用 `d3.geoMercator`；圖檔是 Web Mercator（EPSG:3857）才能用四角線性對位，經緯度網格要逐點投影。
- `pointer-events:none`，不能擋住縣市點選（流線與泡泡曾因此擋住點選）。
- 動畫要尊重「減少動態效果」（參考 `seaReduced`）。
- 在 `devkit/budgets.json` 為新檔案加一列預算，寫明理由。

## 4. 文件

- `docs/geo-roadmap.md`：資料評估表與分期狀態。
- `AGENTS.md` 的 `tools/` 說明與 hash 參數。
- `CHANGELOG.md`。
