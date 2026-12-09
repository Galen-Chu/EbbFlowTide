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
  demo.py      示意資料產生器（重力模型，非官方統計）
  build.py     套用規則 → site/data/flows.json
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

1. `python fetch.py inout 11409` 抓戶政司村里遷入遷出（民國年月）。
2. 到 data.gov.tw 資料集 168209 下載縣市間遷徙 CSV，`python fetch.py od <檔案>`。
3. 在 `build.py` 的 `load_real()` 寫欄位對照，輸出與 `demo.make()` 相同的結構。
4. `python build.py`，前端不用改。

## 部署

`main` 分支有更新時，`.github/workflows/pages.yml` 會重建資料並部署 `site/` 到 GitHub Pages。
第一次使用前，請到 repo 的 **Settings → Pages**，把 Source 設為 **GitHub Actions**。

注意：`load_real()` 目前是空的。真實 CSV 的欄位名稱每一期不一樣，要拿到檔案後才能對照。
