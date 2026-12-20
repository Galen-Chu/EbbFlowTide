# EbbFlowTide（島流）系統分析與架構文件

> **文件定位**：本文件依現行程式碼、資料管線、自動化工作流程與測試整理而成，讓協作者與 AI 代理不需取得外部文件即可完整理解系統邊界、隱私規則、資料口徑與長期演進藍圖。規範優先順序仍以根目錄 [AGENTS.md](../AGENTS.md) 與程式碼中的 `pipeline/config.py`、`pipeline/privacy.py` 為準。
>
> **其他文件**：[資料接入規格與異常紀錄](data-notes.md)、[長期方向：人、地、城](geo-roadmap.md)、[歷史篇：原住民族的遷徙（規範）](history-indigenous.md)。
>
> 早期的系統分析文件（Claude 文件）是設計歷程紀錄，其中 Vite、Cloudflare 等規劃未採用；**現行規格以本資料夾為準**。

---

## 1. 系統目標與核心原則

**Ebb & Flow（島流）** 以政府開放資料呈現臺灣人口流動，涵蓋三個主題圖層與一個靜態地形底圖：

1. **國內遷徙（Migration）**：2018 年起的縣市與鄉鎮市區戶籍遷入／遷出、縣市間 OD 流向，以及「自然增加（出生－死亡）vs 社會增加（遷入－遷出）」人口增減組成。
2. **移民居留（Residency）**：2018 年起各縣市每千名戶籍人口的外來居留人數，並列全國依身分別與依國籍（含移工人數）統計。
3. **日夜潮汐（Day/Night）**：電信信令人口（2020 年 11 月，縣市與鄉鎮市區）平日／假日夜間停留、日間活動、四時段旅次，以及與同月戶籍人口的比較。
4. **20 公尺 DTM 山影底圖（長期方向 A 期）**：源自內政部國土測繪中心 `MOI_HILLSHADE` 的靜態 WebP 底圖，延遲載入且不做跨版本高程相減。

### 核心架構原則

- **純靜態零後端**：無伺服器、無資料庫、無登入、不收集使用者位置或行為追蹤；網站直接部署於 GitHub Pages。
- **零前端建置步驟**：僅 `site/index.html` 與 `site/app.js`，外部僅以 SRI 釘選 D3 7.9.0 與 TopoJSON 3.0.2（cdnjs）。
- **隱私規則寫進程式**：小格抑制、次級抑制與公開粒度上限皆由 `pipeline/config.py` 與 `pipeline/privacy.py` 於建置期強制執行，不仰賴人工審核記憶。
- **資料異動必經 PR 審核**：所有定期排程抓取皆開立 Pull Request 並於抓取端驗證結構與加總；原始 CSV／API 回應不進版控（`pipeline/raw/` 位於 `.gitignore`）。
- **不估算補值**：官方查無資料時保留缺口並在前端明註（例如 2022 年 3 月出生死亡）；異常現象之推論寫明為推論並集中管理於 `config.MIGRATION_NOTES`。

---

## 2. 整體系統架構

```mermaid
flowchart LR
  subgraph Official["官方開放資料來源（內政部）"]
    RIS["戶政司 API<br/>ODRP011 / 014 / 010 / 060"]
    OD["data.gov.tw 168209<br/>縣市間遷徙 OD CSV"]
    MOI["內政部統計查詢網<br/>外來居留 / 外僑國籍"]
    TIDE["統計處電信信令<br/>縣市與鄉鎮開放資料"]
    NLSC["國土測繪中心 WMTS<br/>MOI_HILLSHADE (20m DTM)"]
  end

  subgraph Actions["GitHub Actions 排程與離線工具"]
    F1["fetch-ris.yml<br/>fetch-od.yml<br/>fetch-residency.yml<br/>fetch-tide.yml"]
    T1["tools/build_hillshade.py<br/>tools/simplify_boundaries.sh"]
    NF["notify-failure.yml<br/>失敗自動開 Issue"]
  end

  subgraph Repo["Git 儲存庫"]
    DATA["data/*/*.json<br/>驗證後的期別檔（PR 審核）"]
    PIPE["pipeline/build.py<br/>+ config.py + privacy.py"]
    SITE["site/<br/>index.html, app.js, data/*"]
  end

  subgraph Verify["CI 驗收與部署"]
    CI["test.yml<br/>pytest / SRI / E2E / axe / Lighthouse"]
    PAGES["pages.yml<br/>GitHub Pages 靜態部署"]
  end

  RIS & OD & MOI & TIDE --> F1 --> DATA --> PIPE --> SITE
  NLSC --> T1 --> SITE
  F1 -.失敗.-> NF
  SITE --> CI --> PAGES
  PAGES -.失敗.-> NF
```

---

## 3. 資料管線與資料口徑

`pipeline/` 全部以 **Python 3.12 標準函式庫**撰寫（無第三方相依），確保 CI 與排程長期穩定。

### 3.1 模組職責

| 模組 | 職責 | 關鍵驗證與防呆 |
| --- | --- | --- |
| `config.py` | 集中管理隱私規則、資料來源 URL、異常註記（`MIGRATION_NOTES`）、身分別顯示名（`STATUS_LABELS`）與官方勘誤表（`RESIDENCY_ERRATA`） | 任何放寬規則須改此檔並經 code review |
| `privacy.py` | 小格抑制（`<10`）、二維／OD 次級抑制（`protect_od`、`protect_table`、`protect_breakdown`）、粒度斷言（`assert_granularity`） | 0 亦視為 `<10` 抑制；違規粒度直接讓建置失敗 |
| `codes.py` | 戶政 11 碼區域別代碼 ↔ 5 碼縣市 ↔ 單字母 `COUNTYID`、`TOWN_MERGE`、民國年月（`11510`）↔ 西元（`2026-10`） | 補回 112-08 金門／連江缺開頭 0 的 10 碼代碼；不認得代碼一律拋錯不猜 |
| `ris_api.py` / `ris_fields.py` | 戶政司開放資料分頁擷取、禮貌間隔與退避重試、113 年 8 月起中文欄名對照英文欄名 | 辨識「查無資料」回應，避免寫入空期別檔 |
| `fetch_ris.py` | 擷取並加總村里遷入遷出（ODRP011）、人口（ODRP014）與出生死亡（2020-08 前 ODRP010、之後 ODRP060 含同婚） | 同時輸出縣市檔與鄉鎮檔（`data/*-towns/`） |
| `od_loader.py` / `fetch_od.py` | 縣市間遷徙 OD CSV 擷取、格式驗證與補撈 | 支援 115-11 起英文欄名與雙標題列；任一期驗證失敗整批不寫入 |
| `moi_stat.py` / `fetch_residency.py` / `fetch_nationality.py` | 內政部統計查詢網擷取外來人口居留（縣市存量）與全國外僑國籍／職業 | 非 JSON 維護頁自動重試並回報；101–103 年桃園改制前防重複計算；`RESIDENCY_ERRATA` 登記 2022-04 花蓮縣差額 |
| `fetch_tide.py` / `tide_real.py` | 電信信令縣市與鄉鎮擷取及組合 | 以鄉鎮檔加總反驗縣市檔（容許 0.1%），且要求全國平日日夜總數一致，選定與內政部 110 年新聞稿吻合版本 |
| `migration_real.py` / `residency_real.py` | 將期別檔按年／最新月份組合成前端 JSON 結構 | 2020-03 前高雄三民／鳳山依 `TOWN_MERGE` 併回現行代碼；兩段式時間軸（2018–2023 六都流向、2024+ 全縣市 OD） |
| `crosscheck.py` | 逐月比對 `data/inout/` 推算之跨縣市遷入與 `data/od/` 總數 | 重疊期間全國總數最大差 ≤ 0.01%，六都逐格最大差 1 人 |
| `inout_components.py` | 1–N 月遷入遷出分項逐年比較（跨縣市、跨鄉鎮、同鄉鎮變更、自國外、初設戶籍） | 驗證 2026 年整體偏低非統計口徑錯誤，並提供 2024–2026 平均對照 |
| `build.py` | 彙整各圖層、執行 `apply_rules` 與分離鄉鎮檔，產出 `site/data/flows.json` 與 `site/data/towns-data.json` | 印出各層來源、年份與抑制格數供審核 |

### 3.2 網站靜態資料產物與體積預算

| 檔案 | 載入時機 | 約略體積 | 說明 |
| --- | --- | --- | --- |
| `site/data/flows.json` | 首屏載入（`<link rel="preload">`） | ~57 KB | 縣市層級三模式主資料與 `meta`；體積增加 >10 KB 須於 PR 說明 |
| `site/data/counties.json` | 首屏載入（`<link rel="preload">`） | ~44 KB | `taiwan-atlas` 縣市界經 mapshaper 簡化 25%，含 `COUNTYENG` |
| `site/data/towns.json` | 首次下鑽鄉鎮時延遲載入 | ~276 KB | `taiwan-atlas` 鄉鎮界經 mapshaper 簡化 40%，含 368 個 `TOWNENG` |
| `site/data/towns-data.json` | 首次下鑽鄉鎮時延遲載入 | ~180 KB | 國內遷徙（逐年含出生死亡）與日夜潮汐鄉鎮資料 |
| `site/data/hillshade.webp` + `hillshade.json` | 開啟「20m 山影」或網址 `h=1` 時延遲載入 | ~74 KB + 0.5 KB | 內政部國土測繪中心 `MOI_HILLSHADE` 靜態灰階山影與精確 WGS84／EPSG:3857 邊界 |
| `site/data/currents.json` | 開啟「表層海流」或網址 `sea=1` 時延遲載入 | ~77 KB | 中央氣象署 C-A0090-001 氣候平均表層流（0.25 度、全年＋1–12 月，公分／秒） |

### 3.3 已知資料缺口與異常處理

- **2022 年 3 月出生／死亡缺口**：戶政司三個開放資料集皆查無該月資料，管線記於 `migration.changeGaps["2022"]`，該年不拆自然／社會增加組成，前端加註說明。
- **2022 年 4 月花蓮縣外來居留勘誤**：官方全國總計比縣市加總多 2,036 人，登記於 `config.RESIDENCY_ERRATA["11104"]`，期別檔保留官方原值並附 `issues`。
- **2024–2026 國內遷徙波動**：2025 年 2、3、5 月高峰推測與房屋稅差別稅率 2.0 設籍期限有關；2026 年偏低但 2024–2026 三年平均與 2018–2023 一致，推測為提前遷移與房市交易量低點所致，皆明註為推論並提醒「戶籍遷徙不一定等於實際搬家」。

---

## 4. 隱私與社群安全模型

所有隱私保護皆於 `pipeline/config.py` 定義、由 `pipeline/privacy.py` 強制執行，並以 `tests/` 與 `tests/e2e/test_site.py` 持續驗證：

1. **小格抑制（Primary Suppression）**：年度加總後任何小於 `SMALL_CELL_THRESHOLD`（`10`）之格子（包含 `0`）一律轉為 `null`，前端與 CSV 下載統一顯示為 `<10`。
2. **次級抑制（Secondary Suppression）**：由於網站同時公開各縣市遷入／遷出總數或行列總計，若某縣市之列或欄（僅計算所有格子皆已知者）恰好僅隱藏 1 格，演算法會迭代再隱藏該列／欄中原始值最小的可見格，防止以總數相減反推個體。
3. **公開粒度上限（`MAX_GRANULARITY`）**：
   - 國內戶籍遷徙、電信信令日夜人口：最細至 `town`（鄉鎮市區）。
   - 國際遷入遷出、外來人口居留總數：最細至 `county`（縣市），不公開縣市以下分佈。
   - 外來人口依身分別、依國籍、逾期居留：最細至 `nation`（全國總量）；且逾期居留不上地圖。
4. **流線數量上限**：單一畫面最多繪製 `MAX_ARCS_PER_VIEW = 40` 條流線，避免低流量視覺放大。
5. **CSV 下載合規**：前端 CSV 匯出直接讀取已通過管線抑制的 `flows.json` 與 `towns-data.json`，保留 `<10` 並維持移民居留「縣市只給 `total`、身分別與國籍只給 `level=nation`」之結構，不放寬任何門檻。
6. **歷史篇原住民族路線（未來）**：未具 `reviewed_by` 之路線不得上線；不標示未經族人同意之傳統領域或聖地位置。完整規範見 [history-indigenous.md](history-indigenous.md)。
7. **不收集使用者資料**：不要求定位權限、不放第三方追蹤器；目前不做任何流量分析。

### 4.1 威脅模型

本專案最大的風險不是個資外洩，而是移民資料被拿來定位或針對特定群體，所以規則寫在程式裡，在建置時強制執行。

| 威脅 | 可能作法 | 對策 |
| --- | --- | --- |
| 再識別 | 把村里小數字與公開資訊交叉比對 | 小格抑制、粒度上限、次級抑制 |
| 差分攻擊 | 比較兩種交叉表的差額 | 次級抑制；不同時公開可互相相減的細表 |
| 針對性動員 | 截圖特定國籍分布做仇恨宣傳 | 國籍、身分別只給全國；逾期居留不上地圖；敘事以移民為台灣流動的一部分 |
| 地圖被當成查緝或騷擾指南 | 用逾期居留、查處案件找人 | 這類資料不上地圖，最多只給全國趨勢 |
| 誤讀與誤用 | 把戶籍數當成實際居住人數 | 每個圖層寫明資料定義與限制（例如「戶籍遷徙不一定等於實際搬家」） |

### 4.2 用詞與審查流程

- **用詞**：使用「移工」、「新住民」、「外來人口」等移民署現行用語，不使用「外勞」等帶歧視意涵的詞；官方「大陸地區人民」在網站標示為「中國大陸地區人民」（`config.STATUS_LABELS`）。
- **改規則**：修改 `config.py` 的隱私規則必須開 PR，並由作者以外的人審查。
- **新資料層**：先在 `MAX_GRANULARITY` 登記最細層級，未登記的資料層無法建置。
- **移民敘事**：移民相關的敘事文字，發布前請至少一位移民或新住民組織的夥伴閱讀（README 待辦）。
- **通報**：收到隱私問題通報時，先下架該圖層再調查。網站尚未提供 `/.well-known/security.txt` 與回報信箱（待辦）。

---

## 5. 前端架構、狀態、資安與可及性

### 5.1 版面與渲染管線

- **響應式版面**：桌面版為左圖右欄（地圖＋控制面板／結果面板）；手機版（`≤900px`）固定為「控制項在上 → 地圖在中 → 選取結果在下」，並在 390px 寬度測試標籤防重疊與觸控提示框。
- **海流畫布**：`<canvas id="sea">` 在 SVG 之下（縣市蓋住陸地上的流線，開啟時離島小框填底色），`pointer-events: none`；只在海流開啟、非鄉鎮下鑽時跑 `requestAnimationFrame`，`prefers-reduced-motion` 時改畫靜態流線。
- **SVG 圖層順序（由底至頂）**：
  1. `<defs>`（`#clipLand`、`#clipTown` 向量裁切遮罩）
  2. `gLand`（縣市多邊形與離島金門／連江小框；金門小框以 `insetCore()` 排除離主島 60 km 以上的烏坵）
  3. `gHill`（選用 20m 山影底圖，`pointer-events: none`，淺色 `multiply`／深色 `soft-light`）
  4. `gArc`（遷徙流線，`pointer-events: none`）／`gBub`（日夜潮汐比例圓，`pointer-events: none`）
  5. `gLbl`（縣市標籤，六都優先且依中／英文字寬計算碰撞盒）
  6. `gTown` 與 `gTownHill`（鄉鎮下鑽多邊形與鄉鎮山影疊加層）

### 5.2 網址 Hash 狀態機

所有互動狀態皆透過 `history.replaceState` 同步至 URL hash，並支援分享還原與舊網址（如 `#tide`）向後相容：

| 參數 | 意義 | 預設值（省略條件） |
| --- | --- | --- |
| `mode` | 模式：`migration` / `immigration` / `tide` | 必寫 |
| `y` | 年份（非 `tide` 模式） | 該模式最新年 |
| `v` | 國內遷徙著色：`nat`（自然增加） | `mig`（淨遷徙）時省略 |
| `k` | 日夜潮汐時段：`day` | `night` 時省略 |
| `w` | 日夜潮汐平假日：`weekend` | `work` 時省略 |
| `c` | 選取縣市 `COUNTYID`（如 `A`） | 未選取時省略 |
| `town` | `1` 代表進入該縣市鄉鎮下鑽 | 未下鑽時省略 |
| `t` | 選取鄉鎮 8 碼 `TOWNCODE` | 未選取時省略 |
| `h` | `1` 代表開啟 20m DTM 山影底圖 | 關閉時省略 |
| `sea` | `1` 代表開啟海流（地圖改用較大的海域範圍） | 關閉時省略 |
| `sm` | 海流月份 `1`–`12` | 全年平均時省略；無效值視為全年 |
| `lang` | `en` 代表英文版介面 | 中文（`zh-Hant-TW`）時省略 |

### 5.3 資安、效能與可及性

- **Content Security Policy（CSP）**：`default-src 'self'; script-src 'self' https://cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'`。嚴禁 inline script 與 `'unsafe-eval'`。
- **SRI 驗證**：所有 CDN `<script>` 具 `sha384` `integrity` 屬性，CI 執行 `tools/check_sri.py` 即時比對 CDN 實檔雜湊。
- **CLS 與首屏效能**：Google Fonts 以 `preload` + `display=optional` 避免字型交換重排；載入前透過 `.main.loading` 預留面板高度；鄉鎮與山影資源全數延遲載入。CI 跑三次 Lighthouse 取中位數，門檻為 **效能 ≥ 85、可及性 ≥ 95、最佳做法 ≥ 90**。
- **無障礙設計**：本島縣市與鄉鎮 Tab 順序皆由北到南（離島小框排最後），支援 `Enter`／空白鍵選取與 `Esc` 逐層返回；所有切換按鈕具備 `aria-pressed` 或 `aria-selected`；狀態與下載結果透過 `aria-live="polite"` 播報；切換語言時同步更新 `<html lang>`；顏色以外皆搭配數值、長條圖與文字摘要。

---

## 6. 自動化排程、CI／CD 與維運

| Workflow | 觸發條件 / 排程 | 功能說明 |
| --- | --- | --- |
| `test.yml` | 每個 PR 與 `push main` | `pytest` 單元測試、SRI 檢查、`build.py --demo`、Playwright E2E + axe-core（serious/critical 零違規）、Lighthouse 三次中位數門檻檢查 |
| `pages.yml` | `push main` 與手動觸發 | 重建 `site/data/` 並部署 `site/` 至 GitHub Pages |
| `fetch-od.yml` | 每月 15 日 02:17 UTC（臺北 10:17） | 抓取最近 3 個月缺少之縣市 OD，驗證後開 PR |
| `fetch-ris.yml` | 每月 15 日 03:37 UTC（臺北 11:37） | 依序抓取 ODRP011、ODRP014、ODRP060 缺少期別並合開 PR |
| `fetch-residency.yml` | 每月 15 日 04:47 UTC（臺北 12:47） | 抓取最近 6 個月外來居留與年度國籍統計並開 PR |
| `fetch-tide.yml` | 每季（1、4、7、10 月 20 日 05:23 UTC） | 檢查電信信令有無新期別，鄉鎮反驗通過才開 PR |
| `probe-*.yml` | 手動觸發（`workflow_dispatch`） | 探測戶政司 API、內政部統計查詢網與電信信令新欄位／格式 |
| `notify-failure.yml` | 上述排程或部署失敗時 | 自動開啟或更新 GitHub Issue 通知維護者 |

---

## 7. 長期演進藍圖：「人、地、城」台灣整體空間地理模型

未來規劃將「人（流動）」、「地（地形與海岸）」、「城（建成環境）」三層疊加於共用時間軸，同時延續純靜態、低體積與嚴格隱私原則。各層的資料來源、限制與陷阱（例如 DTM 不做版本相減、海岸線重新數化誤差）見 [geo-roadmap.md](geo-roadmap.md)。

| 期別 | 主題 | 狀態 | 核心資料與約束 |
| --- | --- | --- | --- |
| **A 期** | **20 公尺 DTM 山影底圖** | **已完成** | 內政部國土測繪中心 `MOI_HILLSHADE` 靜態 WebP 底圖（延遲載入，不做跨版本高程相減） |
| **A2 期** | **島周圍的海流** | **已完成** | 中央氣象署 C-A0090-001 氣候平均表層流（全年＋各月，延遲載入 77 KB，動態流線；不進時間軸） |
| **B 期** | **城市往上長** | 規劃中 | 內政部使用執照統計（縣市每年新完工建物樓層數組成）；含起造人與地址的原始資料僅在管線內加總，嚴禁進 `data/` 或 `site/` |
| **C 期** | **地面與海岸** | 規劃中 | 水利署地層下陷逐年地圖、國土管理署每半年自然／人工海岸線監測時間序列 |
| **D 期** | **三層共用時間軸與專題** | 規劃中 | 三層跨維度疊圖；外傘頂洲、填海造陸等專題；TDX 準即時交通圖層（金鑰經代理不進前端）；原住民族遷徙歷史篇（噶瑪蘭族南遷等，須具 `reviewed_by` 族人與研究者共審才可上線） |
