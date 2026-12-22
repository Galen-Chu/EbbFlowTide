# 接一個新的戶政司資料集（ODRPxxx）

範例：出生、死亡（PR #52–#55）。戶政司 API：`https://www.ris.gov.tw/rs-opendata/api/v1/datastore/{ODRPxxx}/{民國年月}`，每頁 2,000 列。

## 1. 先探測，不要猜欄位

很多開發環境連不到 ris.gov.tw，所以用 GitHub Actions 探測：

```bash
gh workflow run probe-ris.yml -f dataset=ODRP060 -f periods="10909 11308 11510"
# 若 gh workflow run 不能用，改用 REST：
gh api repos/Galen-Chu/EbbFlowTide/actions/workflows/probe-ris.yml/dispatches \
  -f ref=main -f 'inputs[dataset]=ODRP060' -f 'inputs[periods]=10909 11308 11510'
```

期別一定要包含：最早一期、**11308**（113 年 8 月，戶政司各資料集改用中文欄名的那期）、最新一期。
看 log 的「回應欄位」：英文欄名、中文欄名、筆數，以及哪些期別回「查無資料」。

同一主題可能分成多個資料集（例如出生死亡 2020-08 前為 ODRP010、之後為 ODRP060）；資料集頁面通常寫了涵蓋期間，但**以探測結果為準**。

## 2. 改管線

| 檔案 | 改什麼 |
| --- | --- |
| `pipeline/fetch_ris.py` | `DATASETS` 加一項：`out_dir`、`town_dir`、`keep`（只留需要的欄位）、`required`、`name`、`page`；分段資料集加 `from`／`until`（民國年月） |
| `pipeline/ris_fields.py` | 中文欄名 → 英文欄名的對照（從探測 log 抄，**不要猜**） |
| `.github/workflows/fetch-ris.yml` | `options` 加資料集；排程的 `datasets`；`git add` 的資料夾清單（新資料夾要先 `mkdir -p`，見 PR #14） |
| `pipeline/<layer>_real.py`、`build.py` | 用新資料算網站要的數字；縣市／鄉鎮人數一律經過 `privacy.suppress` |
| `docs/data-notes.md` | 資料集總覽表加一列；驗證結果與缺口 |

## 3. 測試

- `tests/test_fetch_ris.py`：只保留需要的欄位、中文欄名那期能讀、分段資料集寫進同一資料夾（參考 `test_vital_*`）。
- 管線測試：數字怎麼組合；小數字被抑制；缺月份時的行為。
- **對官方數字做交叉驗證**，寫進測試或 PR 說明（例如全國出生數與官方公告一致、人口變化＝出生－死亡＋遷入－遷出）。

`devkit/check.sh --quick` 通過後開 PR，等 CI 綠燈再合併。

## 4. 補撈歷史資料（合併之後，在 main 上執行）

```bash
gh api repos/Galen-Chu/EbbFlowTide/actions/workflows/fetch-ris.yml/dispatches -f ref=main \
  -f 'inputs[dataset]=ODRP060' -f 'inputs[start]=10909' -f 'inputs[end]=11512' -f 'inputs[max_periods]=80'
```

- 同一個工作流程有 concurrency 群組，多次觸發會排隊依序跑。每期約 4 頁，80 期約 15 分鐘。
- 工作流程會開一個資料 PR（分支 `data/ris-<run id>`）。**機器人開的 PR 不會觸發 CI**：自己檢查「只改了 `data/`」與 PR 內文的摘要數字是否合理，再合併。
- PR 內文列出的「待發布／查無資料」期別：重跑一次單期確認；仍查無就**記錄為缺口，不要估算補值**（例：2022-03 出生死亡，見 `changeGaps`）。

## 5. 重建網站資料

在自己的分支 merge `main`，執行 `cd pipeline && python build.py --demo`，提交 `site/data/`，接著做網站（見 [add-site-view.md](add-site-view.md)）。
