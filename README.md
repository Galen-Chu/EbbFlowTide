# EbbFlowTide

**Ebb & Flow — A Tidal Island Atlas（島流）**

台灣人口流動互動網站的試作版：Python 資料管線＋純靜態前端。

> **資料來源依圖層而定**：國內遷徙使用內政部戶政司真實統計（2023 年 8 月起，按年加總並套用隱私規則）；
> 移民居留、日夜潮汐仍是示意資料（重力模型產生，非官方統計）。網頁上每個模式都會標明來源，
> 所有圖層接上真實資料前，頁面維持 `noindex`。

```
pipeline/
  config.py    隱私規則與資料來源（改規則只改這裡）
  privacy.py   小格抑制、粒度上限、防相減推回
  fetch.py     真實資料擷取（戶政司 ODRP011 API、縣市間遷徙 CSV）
  codes.py     縣市代碼對照（戶政 11 碼區域別代碼前 5 碼＝地圖 COUNTYCODE）
  od_loader.py 縣市間遷徙 OD 載入與驗證
  fetch_od.py  每月擷取與補撈（GitHub Actions 呼叫）
  migration_real.py  data/od → 網站遷徙層（按年加總、次級抑制、異常註記）
data/od/       各期縣市 OD（YYYY-MM.json，含下載網址與 SHA-256）
  demo.py      示意資料產生器（重力模型，非官方統計）
  build.py     套用規則 → site/data/flows.json
tests/         pytest（python -m pytest）
site/
  index.html   前端（D3 + TopoJSON，無後端）
  data/        flows.json、counties.json（taiwan-atlas 縣市界）
```

## 執行

```bash
cd pipeline
python build.py --demo                 # 用示意資料建置
cd ../site && python -m http.server    # 開 http://localhost:8000
```

## 換成真實資料

**國內遷徙 OD（已可用）**：到 data.gov.tw 資料集 168209 下載各月 CSV，放到 `pipeline/raw/od/`，然後：

```bash
cd pipeline
python od_loader.py raw/od/*.csv     # 印出各月跨縣市遷徙總數與各縣市淨遷徙
```

資料方向：每列的村里是**遷出地**，「遷入地」欄是**遷入縣市**；同縣市內遷徙不在此資料。
任何欄位、期別、代碼不符都會直接報錯，不會產出部分結果。

**其餘資料層（未完成）**：遷入遷出總量（2023 年以前）、人口基準、外來人口居留、信令人口。
全部接上前，網站維持示意資料，不混用。`raw/` 不進版控。

## 每月更新與補撈

`.github/workflows/fetch-od.yml` 每月 15 日自動抓最近 3 個月中缺少的期別，驗證後開 PR。
也可以在 **Actions → Fetch county migration OD → Run workflow** 手動執行：

| 欄位 | 用途 |
| --- | --- |
| mode | `discover` 只列出找到的下載網址（第一次先跑這個）；`fetch` 下載並開 PR |
| start / end | 補撈範圍，民國年月，例如 `11208` 到 `11510` |
| overwrite | 官方修正舊資料時，重抓已存在的期別 |
| max_periods | 單次最多處理幾期（預設 12） |

找不到網址的期別視為尚未發布；任何一期驗證失敗，整批都不寫入。
一次只排一批：GitHub 對同一組工作只保留最新一個排隊中的執行，連續排多批時較早排隊的會被取消。
若自動找網址失敗，可在 `pipeline/sources/od_urls.json` 手動填 `{"11505": "下載網址"}`。

第一次使用前，請到 **Settings → Actions → General → Workflow permissions** 勾選
「Allow GitHub Actions to create and approve pull requests」，排程才能自動開 PR。

## 部署

`main` 分支有更新時，`.github/workflows/pages.yml` 會重建資料並部署 `site/` 到 GitHub Pages。
第一次使用前，請到 repo 的 **Settings → Pages**，把 Source 設為 **GitHub Actions**。
