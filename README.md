# EbbFlowTide

**Ebb & Flow — A Tidal Island Atlas（島流）**

[![Tests](https://github.com/Galen-Chu/EbbFlowTide/actions/workflows/test.yml/badge.svg)](https://github.com/Galen-Chu/EbbFlowTide/actions/workflows/test.yml)
[![Deploy](https://github.com/Galen-Chu/EbbFlowTide/actions/workflows/pages.yml/badge.svg)](https://github.com/Galen-Chu/EbbFlowTide/actions/workflows/pages.yml)

台灣人口流動的互動地圖：人往哪裡遷、移民落腳在哪裡、城市每天如何漲潮退潮。
Python 資料管線每月從政府開放資料更新，網站是純靜態頁面，沒有後端、沒有登入、不收集使用者位置。

**網站**：<https://galen-chu.github.io/EbbFlowTide/>
**版本**：v1.0.0 正式版（2026-12-14），版本紀錄見 [CHANGELOG.md](CHANGELOG.md)
**授權**：程式碼 [MIT](LICENSE)；資料依政府資料開放授權條款第 1 版

## 目前狀態

| 圖層 | 資料 | 期間 | 更新 |
| --- | --- | --- | --- |
| 國內遷徙：各縣市遷入、遷出 | **真實**：內政部戶政司「現住人口遷入、遷出登記統計」（ODRP011） | 2018-01 至 2026-11，按年加總 | 每月 15 日自動抓取，經 PR 審核 |
| 國內遷徙：縣市間流向 | **真實**：內政部戶政司「各直轄市、縣(市)間遷徙人口數按性別分」 | 2023-08 至 2026-11；2024 年起為完整年度 | 每月 15 日自動抓取，經 PR 審核 |
| 人口基準 | **真實**：內政部戶政司「村里戶數、單一年齡人口」（ODRP014） | 2018-01 至 2026-11，取年平均 | 每月 15 日自動抓取，經 PR 審核 |
| 移民居留 | **真實**：內政部移民署「外來人口在臺居留人數─按區域別、性別分」（經內政部統計查詢網） | 2018 年起，每年取年底存量；當年度為最新月份 | 每月 15 日自動抓取，經 PR 審核 |
| 日夜潮汐 | **真實**：內政部統計處「全國各縣市電信信令人口統計資料」（夜間停留、日間活動、特定區域旅次） | 2020 年 11 月（開放資料目前只有這一期） | 每季檢查新期別，經 PR 審核 |
| 歷史篇：原住民族的遷徙 | 規劃中 | — | — |

網頁上每個模式頂端都會標明資料來源，同一個畫面不混用真實與示意數字。
三個圖層都已接上真實資料，網站開放搜尋引擎收錄（2026-12-10 起）；已知異常在對應年份加註。

**時間軸分兩段**：2018 到 2023 年，遷入遷出統計只拆到六都，流線只畫與六都相關的流向，網站會在這些年份加註；
2024 年起有完整的縣市間流向。縣市顏色用每千人淨遷徙，人口基準是當年各月人口的平均。

**資料交叉比對**（`pipeline/crosscheck.py`）：2023-08 起兩份統計逐月比對，跨縣市遷入總數差異最大 0.01%，
六都欄位與縣市間流向逐格差異最多 1 人。

**已知異常**：

- 2025 年 2、3、5 月跨縣市遷徙量遠高於其他月份（3 月 81,743 人次，約為平常兩倍），以臺北市遷往新北市、桃園市為主。
  兩份統計都有同樣的高峰，不是資料處理錯誤。推測與房屋稅差別稅率 2.0 有關：自住優惠稅率須在 3 月 24 日前設籍
  （後延至 6 月 2 日），臺北市民政局也以此解釋當年上半年的遷出增加。戶籍遷徙不一定等於實際搬家。
- 2026 年全年偏低（1–11 月跨縣市遷徙 32.7 萬人次，2025 年同期 44.3 萬），10、11 月是 2018 年以來最低。
  `pipeline/inout_components.py` 的分項比較顯示：跨縣市、縣市內跨鄉鎮、同鄉鎮住址變更都少了兩到三成，
  自國外遷入與初設戶籍則正常，所以不是資料處理或統計口徑的問題。2024 到 2026 三年平均的跨縣市遷徙
  （39.8 萬）與 2018 到 2023 年平均（39.9 萬）幾乎相同，推測部分戶籍遷移因房屋稅新制提前到
  2024 年底至 2025 年上半年；此外 2025 年建物買賣移轉棟數年減 25.5%、降到近 9 年低點，2026 年前 7 月再減 2%。
  兩者都是推論，官方尚未說明原因，網站在 2024、2025、2026 年加註。

## 專案結構

```
pipeline/
  config.py          隱私規則、資料來源、異常註記（改規則只改這裡，需經 review）
  privacy.py         小格抑制、次級抑制、粒度上限
  codes.py           縣市代碼對照（戶政 11 碼區域別代碼前 5 碼＝地圖 COUNTYCODE）
  od_loader.py       縣市間遷徙 CSV 載入與驗證
  fetch_od.py        每月擷取與補撈（GitHub Actions 呼叫）
  migration_real.py  data/inout、data/od、data/pop → 網站遷徙層（按年加總、次級抑制、異常註記）
  ris_api.py         戶政司開放資料 API（分頁、查無資料判斷）
  ris_fields.py      API 欄位中文名 → 英文名對照（部分期別回傳中文欄位名）
  fetch_ris.py       遷入遷出、人口統計擷取與縣市加總
  crosscheck.py      遷入遷出表與縣市間流向逐月比對
  moi_stat.py        內政部統計查詢網擷取與探查
  fetch_residency.py 外來人口居留擷取、改制前縣市對照與總數驗證
  fetch_nationality.py 外僑居留依國籍、職業（全國、年資料）擷取與驗證
  fetch_tide.py      電信信令人口擷取；以鄉鎮檔加總驗證所用的縣市檔版本
  tide_real.py       data/tide、data/pop → 網站日夜潮汐層
  residency_real.py  data/residency、data/pop、data/nationality → 網站移民居留層
  demo.py            示意資料產生器（尚未接上真實資料的圖層使用）
  build.py           組合各圖層 → site/data/flows.json
data/od/             各期縣市 OD（YYYY-MM.json，含下載網址與 SHA-256）
data/inout/          各期各縣市遷入遷出分項（ODRP011 縣市加總）
data/pop/            各期各縣市戶數與人口（ODRP014 縣市加總）
data/inout-towns/    各期各鄉鎮市區遷入、遷出總數（ODRP011）
data/pop-towns/      各期各鄉鎮市區人口數（ODRP014）
data/residency/      各期各縣市外來人口居留（月底存量，含身分別與未詳）
data/nationality/    各年全國外僑居留依國籍、職業（年底）
data/tide/           電信信令人口各期（縣市：YYYY-MM.json；鄉鎮：YYYY-MM-towns.json）
tests/               pytest
site/
  index.html         頁面與樣式
  app.js             前端程式（D3 + TopoJSON）
  data/counties.json 縣市邊界（taiwan-atlas counties-10t 簡化 25%）
  data/towns.json    鄉鎮市區邊界（taiwan-atlas towns-10t 簡化 40%，下鑽時才載入）
  data/towns-data.json 鄉鎮資料（建置產生，下鑽時才載入）
tools/simplify_boundaries.sh 重新產生簡化邊界（mapshaper）
tools/check_sri.py   比對 CDN 程式與頁面上的 integrity（CI 執行）
  data/              flows.json、counties.json（taiwan-atlas 縣市界）
.github/workflows/
  test.yml           每個 PR 跑 pytest
  fetch-od.yml       每月擷取與手動補撈
  pages.yml          main 更新時重建資料並部署 GitHub Pages
```

## 本機開發

```bash
devkit/setup.sh && source .devkit/env.sh   # 一次裝好與 CI 相同的工具
devkit/check.sh                            # 跑 CI 會跑的檢查（單元測試、資料防線、SRI、e2e、可及性）

cd pipeline && python build.py --demo      # 從 data/ 建置 site/data/
cd ../site && python -m http.server        # 開 http://localhost:8000
```

`--demo` 目前必填，代表「尚未接上真實資料的圖層使用示意資料」；三個圖層都已是真實資料。AI 代理與協作者請先讀 [AGENTS.md](AGENTS.md) 與 [devkit/](devkit/README.md)。

## 資料與隱私

**國內遷徙**：每月 CSV 的每一列是「村里 × 性別 × 遷入縣市」，村里為**遷出地**，同縣市內遷徙不在此資料。
任何欄位、期別、代碼不符都會直接報錯，不會產出部分結果。已處理的官方格式差異：

- 112 年 8 月：金門、連江代碼少了開頭的 0
- 115 年 11 月起：欄位改為英文名稱，且英文欄位名下一行再接中文欄位名

**寫在程式裡的隱私規則**（`pipeline/config.py`、`pipeline/privacy.py`）：

- 按年加總後，小於 10 的格子一律不公開
- 任一縣市的列或欄只藏了一格時再多藏一格，防止用遷入遷出總數相減推回
- 移民居留最細到縣市，縣市只公開總數；依國籍、依身分別都只給全國總量；逾期居留不上地圖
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

遷入遷出與人口統計由 `.github/workflows/fetch-ris.yml` 每月 15 日自動抓最近 3 個月中缺少的期別，兩個資料集依序執行、合開一個 PR。
手動補撈用 **Actions → Fetch in/out migration and population → Run workflow**：
選 `dataset`（`ODRP011` 或 `ODRP014`）、`start` / `end`（民國年月，資料自 `10701` 起）與 `max_periods`。
每期約 4 頁、7,800 個村里，補撈 107 期約需 40 分鐘；兩個資料集請分開、依序執行。

外來人口居留由 `.github/workflows/fetch-residency.yml` 每月 15 日抓最近 6 個月中缺少的期別（官方約落後 2 到 3 個月），
手動補撈用 **Actions → Fetch foreign residents → Run workflow**，資料自 `10101` 起，一次查詢一個民國年。
101 到 103 年「桃園縣(103年改制前)」與「桃園市」兩欄數字相同，程式以現行縣市欄為準，總數驗證會擋下重複計算。
官方數字本身有誤時（例如 2022 年 4 月花蓮縣少約 2,000 人，全國總計與縣市加總對不上），
在 `config.py` 的 `RESIDENCY_ERRATA` 登記：照官方原值寫入並附上 `issues`，經 review 才能加。

電信信令人口由 `.github/workflows/fetch-tide.yml` 每季檢查（1、4、7、10 月 20 日）。data.gov.tw 的縣市資料集各有兩個
109 年 11 月版本，數字不同、檔案順序也不一致；本站採用與內政部 110 年新聞稿一致的組合（臺北市平日日間 3,508,241、
夜間 2,789,958，差 718,283），所用檔案寫在 `fetch_tide.py` 的 `SOURCES`。每次抓取都把鄉鎮檔加總回縣市比對（容許 0.1%），
並要求全國平日夜間與日間總數相同，對不上就停止。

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
- [x] 2018 年起的遷入遷出（ODRP011），兩段式時間軸
- [x] 人口基準（ODRP014），縣市著色改為每千人比率
- [x] 與遷入遷出表交叉比對；2025 年高峰推測與房屋稅差別稅率 2.0 有關
- [ ] 查明 2026 年整體偏低的原因
- [x] 自然增加 vs 遷徙：村里出生、死亡（ODRP010／ODRP060，2018 年起），縣市與鄉鎮可切換「自然增加」著色並看人口增減組成；2022 年 3 月官方查無，該年不拆組成
- [x] 遷入遷出與人口統計每月排程（`fetch-ris.yml`，首次排程執行為 2026-12-15）
- [x] 前端端對端測試（Playwright）與可及性檢查（axe-core），CI 每個 PR 執行
- [x] 效能檢查（Lighthouse，門檻：效能 85、可及性 95、最佳做法 90，三次取中位數；報告存為 CI artifact）
- [x] 縣市可用鍵盤操作：Tab 由北到南移動，Enter 或空白鍵聚焦，Esc 取消
- [x] 網址記錄畫面狀態，可直接分享
- [x] 日夜潮汐平日／假日切換

**第二階段：移民居留**

- [x] 外來人口居留接上真實資料（縣市層級；2012 年起入庫，網站顯示 2018 年起），每月排程
- [x] 縣市只公開外來居留總數；身分別（外國人、中國大陸地區人民、香港澳門居民、無戶籍國民）與國籍一樣只給全國總量
- [x] 依國籍的全國統計（外僑居留人數─按國籍別職業別分，年資料），只給全國總量；前 8 大國籍＋其他，並列移工人數
- [ ] 敘事文字請移民或新住民團體審閱

**第三階段：日夜潮汐**

- [x] 電信信令人口接上真實資料（縣市，2020 年 11 月），以鄉鎮檔加總驗證版本，並與同月戶籍人口比較
- [ ] 取得 2023 年 11 月等較新期別（內政部已發布，但尚未上開放資料平臺；可向統計處詢問）
- [x] 鄉鎮層級下鑽（日夜潮汐）：選縣市後可進入鄉鎮市區，鍵盤可操作；鄉鎮數字與縣市同一版本
- [x] 國內遷徙鄉鎮層級：選縣市後可看各鄉鎮市區每千人淨遷入（2018 年起，小於 10 不公開）
- [x] 英文版（頁首切換中／英，只翻前端介面文字，網址以 `lang=en` 記錄）

**第四階段：此刻**

- [ ] TDX 準即時交通圖層（金鑰經代理服務，不放前端）

**歷史篇：原住民族的遷徙**

- [ ] 噶瑪蘭族南遷路線資料，每段附出處與確定程度
- [ ] 邀請族人與研究者共同審閱；未審閱的路線不上線

**正式版（v1.0，2026-12-14 發布）條件**：三個圖層都使用真實資料、開放收錄、已知異常分析並加註，皆已完成（2026 年偏低的原因為推論，待官方說明）。

**其他**

- [x] 程式碼授權：MIT
- [x] 整理系統分析與架構文件至 [docs/system-analysis.md](docs/system-analysis.md)，讓協作者與 AI 代理不必另外取得

**長期方向：台灣整體空間地理模型**（人、地、城三層疊在同一條時間軸；詳見 [docs/system-analysis.md](docs/system-analysis.md)）

- [x] 山影底圖（20 公尺 DTM，只做靜態底圖，不做版本相減；延遲載入 `site/data/hillshade.webp`，由控制面板或網址 `h=1` 開關）
- [x] 島周圍的海流（氣象署氣候平均表層流，全年與 1–12 月；動態流線、可逐月播放，開啟時地圖擴大到海峽與東岸外海；延遲載入 `site/data/currents.json`，網址 `sea=1&sm=月`）
- [ ] 城市往上長：縣市每年新完工建物的層數組成（內政部使用執照統計）
- [ ] 地面與海岸：地層下陷逐年地圖（水利署）、縣市自然／人工海岸線時間序列（國土管理署每半年監測）
- [ ] 三層共用時間軸與疊圖；外傘頂洲、填海造陸等專題

## 授權

程式碼以 [MIT 授權](LICENSE) 釋出。

資料依「政府資料開放授權條款第 1 版」使用，來源為內政部戶政司、移民署與統計處（各圖層出處見上方「目前狀態」與網站「資料來源」）。
地圖邊界來自 [taiwan-atlas](https://github.com/dkaoster/taiwan-atlas)（MIT 授權，內政部國土測繪中心縣市、鄉鎮市區界），經 mapshaper 簡化。
