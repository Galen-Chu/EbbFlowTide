# EbbFlowTide

**Ebb & Flow — A Tidal Island Atlas（島流）**

台灣人口流動互動網站的試作版：Python 資料管線＋純靜態前端。

> **目前網站上的數字是示意資料**（重力模型產生，非官方統計），只用來驗證介面與管線。
> 頁面已設定 `noindex`，接上真實資料前請勿當作統計引用。

```
pipeline/
  config.py    隱私規則與資料來源（改規則只改這裡）
  privacy.py   小格抑制、粒度上限、防相減推回
  fetch.py     真實資料擷取（戶政司 ODRP011 API、縣市間遷徙 CSV）
  codes.py     縣市代碼對照（戶政 11 碼區域別代碼前 5 碼＝地圖 COUNTYCODE）
  od_loader.py 縣市間遷徙 OD 載入與驗證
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

## 部署

`main` 分支有更新時，`.github/workflows/pages.yml` 會重建資料並部署 `site/` 到 GitHub Pages。
第一次使用前，請到 repo 的 **Settings → Pages**，把 Source 設為 **GitHub Actions**。
