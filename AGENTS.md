# AGENTS.md

給在這個 repo 工作的 AI 代理（Antigravity、Claude、Codex 等）與新協作者。動手前請讀完；這裡的規則優先於你的預設習慣。

**工具與步驟在 [devkit/](devkit/README.md)**：`devkit/setup.sh` 裝好與 CI 相同的工具，`devkit/check.sh` 在本機跑 CI 會跑的檢查，`devkit/playbooks/` 是常見工作的步驟。

## 專案是什麼

**Ebb & Flow（島流）**：用官方開放資料呈現台灣人口流動的互動地圖。網站：https://galen-chu.github.io/EbbFlowTide/

- 三個模式：國內遷徙（2018 年起，縣市＋鄉鎮）、移民居留（縣市總數＋全國身分別／國籍）、日夜潮汐（電信信令，縣市＋鄉鎮）。
- 國內遷徙另可切換「自然增加」著色，並顯示人口增減組成（自然增加＋社會增加）。
- 純靜態網站，沒有後端、沒有登入、不收集使用者資料。
- 長期方向是「人、地、城」三層的台灣整體空間地理模型，見 [docs/geo-roadmap.md](docs/geo-roadmap.md)。

## 文件

| 文件 | 何時讀 |
| --- | --- |
| [docs/system-analysis.md](docs/system-analysis.md) | 架構、管線模組、隱私與威脅模型、前端狀態、CI |
| [docs/data-notes.md](docs/data-notes.md) | 改管線或排查資料問題前：各資料集介接細節、驗證結果、已知異常 |
| [docs/geo-roadmap.md](docs/geo-roadmap.md) | 做地形、地層下陷、海岸線、建物高度前：資料限制與陷阱 |
| [docs/history-indigenous.md](docs/history-indigenous.md) | 碰歷史篇之前**必讀**：共同創作原則、路線格式、授權 |

早期的系統分析文件（Claude 文件）只是設計歷程紀錄，其中 Vite、Cloudflare 等規劃未採用；現行規格以 `docs/` 與本檔為準。

## 目錄

| 路徑 | 內容 |
| --- | --- |
| `site/` | 網站。`index.html`（版面、CSS、CSP）＋ `app.js`（全部前端程式，D3 7.9.0、topojson 3.0.2 由 cdnjs 載入）。**沒有建置步驟**。 |
| `site/data/` | 網站讀的資料：`flows.json`（首次載入）、`towns-data.json`（下鑽時才載入）、`counties.json`、`towns.json`（mapshaper 簡化後的邊界）。由 `pipeline/build.py` 產生。 |
| `pipeline/` | Python 3.12 資料管線，只用標準函式庫。`config.py` 集中隱私規則、資料說明與勘誤；`privacy.py` 執行抑制；`build.py` 組出網站資料。 |
| `data/` | 每期整理後的期別檔（`YYYY-MM.json`），由排程工作流程抓取後以 PR 加入。 |
| `tests/` | pytest 單元測試；`tests/e2e/` 為 Playwright 端對端、axe 可及性與 Lighthouse 門檻。 |
| `tools/` | `check_sri.py`（比對 CDN 檔案的 SRI）、`simplify_boundaries.sh`（重新產生邊界）、`build_hillshade.py`（重新產生山影底圖）、`build_currents.py`（重新產生海流底圖資料）。 |
| `docs/` | 系統分析、資料接入紀錄、長期方向、歷史篇規範（見下方〈文件〉）。 |
| `devkit/` | 開發工具包：安裝、本機檢查、截圖、檔案大小預算、playbooks。 |
| `.github/workflows/` | `test.yml`（CI）、`pages.yml`（部署）、`fetch-*.yml`（定期抓資料並開 PR：遷徙、人口、居留每月 15 日，信令每季）、`probe-*.yml`（手動探測官方 API）、`notify-failure.yml`（排程失敗開 issue）。 |

## 常用指令

建議直接用 dev kit：`devkit/setup.sh && source .devkit/env.sh && devkit/check.sh`。個別指令如下：

```bash
# 單元測試（不需網路）
pytest -q --ignore=tests/e2e

# 產生網站資料（CI 與部署都用這個指令）
cd pipeline && python build.py --demo && cd ..

# 端對端與可及性測試（需要 playwright + chromium）
pip install pytest==8.3.4 playwright==1.49.1 && python -m playwright install chromium
AXE_PATH=/path/to/axe.min.js pytest -q tests/e2e
#   連不到 cdnjs 時，加 LOCAL_LIBS=<含 d3/、topojson/ 的 node_modules>，改由本機提供

# 本機預覽
python -m http.server -d site 8000   # 開 http://127.0.0.1:8000/
```

`build.py --demo` 的 `--demo` 只讓尚未接上真實資料的圖層用示意資料；三個圖層目前都是真實資料。

## 不可違反的規則

### 隱私與社群安全（寫在程式裡，不靠人工檢查）

- 任何格子小於 10 不公開（`SMALL_CELL_THRESHOLD`），前端顯示「<10」；任一縣市只藏一格時再多藏一格（次級抑制）。
- 公開粒度上限在 `config.MAX_GRANULARITY`：移民居留最細到縣市且只公開總數；依身分別、依國籍只給全國；逾期居留不上地圖。**不要為了新功能放寬這些規則**；需要更細的資料時，停下來在 PR 說明，由人決定。
- 加總後才公開。含個人或建案資訊的原始資料（例如使用執照的起造人、地址）只能在管線內加總，不能進 `site/` 或 `data/`。
- 歷史篇原住民族路線：沒有 `reviewed_by` 的路線不上線；不標傳統領域、聖地等未經族人同意的位置；部落要求下架時先下架再討論。完整規範見 `docs/history-indigenous.md`。

### 資料

- **不要手改 `data/` 期別檔**。新資料由 `fetch-*.yml` 抓取並開 PR；修正官方錯誤要加在 `config.RESIDENCY_ERRATA` 之類的勘誤表並附說明。
- 不提交原始 CSV 或 API 回應（`pipeline/raw/` 已在 `.gitignore`）。
- 官方 API 查無資料時，**不要估算補值**：記錄缺口，網站加註（例如 2022 年 3 月的出生、死亡）。
- 異常與推論寫在 `config.MIGRATION_NOTES`，推論要寫明是推論。
- 官方伺服器：沿用 `ris_api.py`、`moi_stat.py` 的間隔與有上限的退避重試；不要寫高頻爬蟲或平行大量請求。

### 前端

- 不引入框架、打包工具或新的 CDN 函式庫。必須新增時，要加 SRI（`integrity`），更新 CSP，並讓 `tools/check_sri.py` 通過。
- CSP 在 `index.html` 的 meta：**不能有 inline script**，所有程式放在 `app.js`；不要加 `'unsafe-eval'`，也不要放寬 `connect-src`。
- 效能：Lighthouse 三次中位數門檻為效能 85、可及性 95、最佳做法 90（最近一次效能約 98）。首次載入只讀 `flows.json`，大資料放到下鑽或開關打開時才載入；各檔案大小預算在 `devkit/budgets.json`，CI 強制，調高要在 PR 說明理由。
- 可及性：縣市與鄉鎮可用鍵盤操作（Tab 由北到南、Enter 選取、Esc 返回），按鈕有 `aria-pressed`，顏色不是唯一的資訊來源。
- 手機版（≤900px）版面要維持：控制項在上、地圖、詳細資料在下；改版面後在 390px 寬檢查。
- 網址 hash 記錄畫面狀態（`#mode=…&y=…&c=…&town=1&t=…&k=…&w=…&v=…&h=1&sea=1&sm=…&lang=en`），新增狀態時要能來回還原，舊網址仍可開啟。

### 用詞

- 介面與文件用**臺灣繁體中文**。
- 「中國大陸地區人民」（不是「大陸地區人民」）；「移工」、「新住民」；不用帶貶意的稱呼。
- 數字標明來源與期間；「戶籍遷徙不一定等於實際搬家」這類限制要寫出來。

## 開發流程

1. 從 `main` 開新分支，一個 PR 只做一件事。**不要直接推 `main`，不要 force-push**；要同步 `main` 時用 merge。
2. 改了管線就加或改 `tests/` 的單元測試；改了網站就加或改 `tests/e2e/test_site.py`。修 bug 時先寫一個會失敗的測試。
3. 改了管線或資料結構後，重跑 `build.py --demo`，並把 `site/data/` 的變更一起提交。
4. 更新 `CHANGELOG.md` 的 `[Unreleased]`；完成 README〈待辦〉的項目時打勾。
5. PR 說明寫：做了什麼、怎麼驗證（數字與官方哪份資料比對）、檔案大小變化、已知限制。
6. 開 PR 前 `devkit/check.sh` 全部 PASS；PR 依範本填寫。CI（pytest＋資料防線、e2e、SRI、Lighthouse）全綠才合併。
7. 開工前用 issue 範本「代理工作認領」登記；審查別人的 PR 照 `devkit/playbooks/review-pr.md`。

## 管線慣例

- 官方期別是民國年月（`11510` = 2025-10），檔名用西元 `YYYY-MM`；換算在 `codes.py`。
- 縣市用一個字母代碼（`A` 臺北市…），鄉鎮用 8 碼 TOWNCODE。2020 年 3 月前高雄的拆分代碼由 `codes.TOWN_MERGE` 併回。
- 戶政司 API（`ris_api.py`）在 113 年 8 月那期改用中文欄名，對照在 `ris_fields.py`；新資料集要先用 `probe-ris.yml` 實測欄位。
- 出生、死亡：2020 年 8 月前 ODRP010，之後 ODRP060，寫入同一份 `data/vital/`。
- 內政部統計查詢網（`moi_stat.py`）偶爾維護、回 HTML，程式會重試並回報頁面文字。

## 目前可接手的工作

以 README〈待辦〉為準。適合獨立進行、彼此不衝突的例子：

- 長期方向 B 期：縣市每年新完工建物的層數組成（先確認使用執照統計的查詢參數，見 `docs/geo-roadmap.md`）
- 長期方向 C 期：地層下陷逐年資料整理（水利署）
- 網站加上 `/.well-known/security.txt` 與資料問題回報方式

接手前請在 PR 或 issue 標明你在做哪一項，避免和其他代理改到同一個檔案（`site/app.js`、`site/index.html` 最容易衝突）。
