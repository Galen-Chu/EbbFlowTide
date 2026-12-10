# EbbFlowTide

**Ebb & Flow — A Tidal Island Atlas（島流）**

[![Tests](https://github.com/Galen-Chu/EbbFlowTide/actions/workflows/test.yml/badge.svg)](https://github.com/Galen-Chu/EbbFlowTide/actions/workflows/test.yml)
[![Deploy](https://github.com/Galen-Chu/EbbFlowTide/actions/workflows/pages.yml/badge.svg)](https://github.com/Galen-Chu/EbbFlowTide/actions/workflows/pages.yml)

台灣人口流動的互動地圖：人往哪裡遷、移民落腳在哪裡、城市每天如何漲潮退潮。
Python 資料管線每月從政府開放資料更新，網站是純靜態頁面，沒有後端、沒有登入、不收集使用者位置。

**網站**：<https://galen-chu.github.io/EbbFlowTide/>
**版本**：v0.2.0 公開測試版（Beta），版本紀錄見 [CHANGELOG.md](CHANGELOG.md)

## 目前狀態

| 圖層 | 資料 | 期間 | 更新 |
| --- | --- | --- | --- |
| 國內遷徙 | **真實**：內政部戶政司「各直轄市、縣(市)間遷徙人口數按性別分」 | 2023-08 至 2026-11，按年加總 | 每月 15 日自動抓取，經 PR 審核 |
| 移民居留 | 示意（重力模型產生，非官方統計） | — | 尚未接上 |
| 日夜潮汐 | 示意（重力模型產生，非官方統計） | — | 尚未接上 |
| 歷史篇：原住民族的遷徙 | 規劃中 | — | — |

網頁上每個模式頂端都會標明資料來源，同一個畫面不混用真實與示意數字。
三個圖層都接上真實資料、已知異常查明之前，頁面維持 `noindex`，不讓搜尋引擎收錄。

**已知待查**：2025 年 2、3、5 月的跨縣市遷徙量遠高於其他月份（3 月 81,742 人次）；
2026 年 10、11 月則是各期最低。兩者都是官方原始數字本身的內容，原因尚未查明，網站已在對應年份加註。

## 專案結構

```
pipeline/
  config.py          隱私規則、資料來源、異常註記（改規則只改這裡，需經 review）
  privacy.py         小格抑制、次級抑制、粒度上限
  codes.py           縣市代碼對照（戶政 11 碼區域別代碼前 5 碼＝地圖 COUNTYCODE）
  od_loader.py       縣市間遷徙 CSV 載入與驗證
  fetch_od.py        每月擷取與補撈（GitHub Actions 呼叫）
  migration_real.py  data/od → 網站遷徙層（按年加總、次級抑制、異常註記）
  demo.py            示意資料產生器（尚未接上真實資料的圖層使用）
  build.py           組合各圖層 → site/data/flows.json
  fetch.py           其他戶政資料擷取（ODRP011 等，尚未接上）
data/od/             各期縣市 OD（YYYY-MM.json，含下載網址與 SHA-256）
tests/               pytest
site/
  index.html         前端（D3 + TopoJSON）
  data/              flows.json、counties.json（taiwan-atlas 縣市界）
.github/workflows/
  test.yml           每個 PR 跑 pytest
  fetch-od.yml       每月擷取與手動補撈
  pages.yml          main 更新時重建資料並部署 GitHub Pages
```

## 本機開發

```bash
pip install pytest
python -m pytest -q                  # 跑全部測試

cd pipeline
python build.py --demo               # 建置 flows.json（遷徙用 data/od 真實資料，其餘圖層用示意資料）
cd ../site && python -m http.server  # 開 http://localhost:8000
```

`--demo` 目前必填，代表「尚未接上真實資料的圖層使用示意資料」。

## 資料與隱私

**國內遷徙**：每月 CSV 的每一列是「村里 × 性別 × 遷入縣市」，村里為**遷出地**，同縣市內遷徙不在此資料。
任何欄位、期別、代碼不符都會直接報錯，不會產出部分結果。已處理的官方格式差異：

- 112 年 8 月：金門、連江代碼少了開頭的 0
- 115 年 11 月起：欄位改為英文名稱，且英文欄位名下一行再接中文欄位名

**寫在程式裡的隱私規則**（`pipeline/config.py`、`pipeline/privacy.py`）：

- 按年加總後，小於 10 的格子一律不公開
- 任一縣市的列或欄只藏了一格時再多藏一格，防止用遷入遷出總數相減推回
- 移民居留最細到縣市；依國籍只給全國總量；逾期居留不上地圖
- 地圖一次最多畫 40 條流線

原始 CSV 不進版控；`data/od/` 存的是縣市加總，比官方公開的村里資料更粗。

## 每月更新與補撈

`.github/workflows/fetch-od.yml` 每月 15 日自動抓最近 3 個月中缺少的期別，驗證後開 PR。
也可以在 **Actions → Fetch county migration OD → Run workflow** 手動執行：

| 欄位 | 用途 |
| --- | --- |
| mode | `discover` 只列出找到的下載網址；`fetch` 下載並開 PR |
| start / end | 補撈範圍，民國年月，例如 `11208` 到 `11510` |
| overwrite | 官方修正舊資料時，重抓已存在的期別 |
| max_periods | 單次最多處理幾期（預設 12） |

- 找不到網址的期別視為尚未發布；任何一期驗證失敗，整批都不寫入。
- 一次只排一批：GitHub 對同一組工作只保留最新一個排隊中的執行，連續排多批時較早排隊的會被取消。
- 若自動找網址失敗，可在 `pipeline/sources/od_urls.json` 手動填 `{"11505": "下載網址"}`。
- 排程開的 PR 由 `GITHUB_TOKEN` 建立，不會觸發 Tests；資料在抓取時已驗證，合併前請看 PR 內的各期摘要。

需要的 repo 設定：**Settings → Actions → General → Workflow permissions** 勾選
「Allow GitHub Actions to create and approve pull requests」；**Settings → General** 開啟
「Automatically delete head branches」。

## 部署

`main` 有更新時，`.github/workflows/pages.yml` 會重建資料並部署 `site/` 到 GitHub Pages
（**Settings → Pages → Source** 需設為 **GitHub Actions**）。

## 待辦

**第一階段：國內遷徙**

- [x] 縣市間遷徙 OD 擷取、驗證、每月排程與補撈（40 期）
- [x] 網站遷徙層改用真實資料，依圖層標示來源
- [ ] 2023 年以前的淨遷徙（遷入遷出統計表 ODRP011），完成兩段式時間軸
- [ ] 人口基準（ODRP014），縣市著色改回每千人比率
- [ ] 查明 2025 年初高峰與 2026 年底低谷，與遷入遷出表交叉比對
- [ ] 前端端對端測試（Playwright）、可及性檢查（axe-core）、效能檢查（Lighthouse）

**第二階段：移民居留**

- [ ] 外來人口居留接上真實資料（縣市層級）
- [ ] 敘事文字請移民或新住民團體審閱

**第三階段：日夜潮汐**

- [ ] 電信信令人口接上真實資料
- [ ] 英文版

**第四階段：此刻**

- [ ] TDX 準即時交通圖層（金鑰經代理服務，不放前端）

**歷史篇：原住民族的遷徙**

- [ ] 噶瑪蘭族南遷路線資料，每段附出處與確定程度
- [ ] 邀請族人與研究者共同審閱；未審閱的路線不上線

**正式版（v1.0）條件**：三個圖層都使用真實資料、已知異常查明並加註、移除 `noindex`。

**其他**

- [ ] 決定程式碼授權（系統分析文件建議 MIT）
- [ ] 把系統分析文件匯出到 `docs/`，讓協作者不必另外取得

## 授權

資料依「政府資料開放授權條款第 1 版」使用，來源為內政部戶政司。
地圖邊界來自 [taiwan-atlas](https://github.com/dkaoster/taiwan-atlas)（內政部縣市界）。
程式碼授權尚未決定。
