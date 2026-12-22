# Dev kit：給開發代理的工具包

[AGENTS.md](../AGENTS.md) 說「規則是什麼」；這個資料夾給「怎麼做、怎麼驗」。
接手工作的代理（Antigravity、Claude、Codex 等）照下面的順序做，就能在開 PR 前自己確認符合 CI 與專案規則。

## 30 秒上手

```bash
devkit/setup.sh            # 建 .venv、裝 pytest／Playwright／Chromium，下載 d3、topojson、axe-core（版本同 CI）
source .devkit/env.sh      # 設定 LOCAL_LIBS、AXE_PATH
devkit/check.sh            # 跑 CI 會跑的檢查，最後印摘要；全部 PASS 才開 PR
```

- 已在虛擬環境或容器裡：`devkit/setup.sh --system`。已能啟動的 Playwright 不會被換掉。
- 只改文件或想快速確認：`devkit/check.sh --quick`（單元測試、資料防線、提交衛生，約 10 秒）。
- 改了版面或載入方式：`devkit/setup.sh --lighthouse` 一次，之後 `devkit/check.sh --lighthouse`。
- 連不到 cdnjs 也能跑：npm 上的 d3 7.9.0、topojson 3.0.2 與 cdnjs 檔案逐位元組相同，e2e 與 SRI 會改用本機副本（CI 仍會線上比對）。

## 內容

| 檔案 | 用途 |
| --- | --- |
| `setup.sh` | 安裝與 CI 相同版本的工具；可重複執行 |
| `check.sh` | 本機版 CI：單元測試＋資料防線、SRI、e2e＋可及性、提交衛生，選用 Lighthouse |
| `shot.py` | 截圖（預設中英 × 1280／390），並回報主控台錯誤；改畫面後自己看過再開 PR |
| `budgets.json` | 檔案大小預算，由 `tests/test_site_data_guard.py` 在 CI 強制 |
| `probe_browser.py` | `setup.sh` 用來確認 Chromium 能啟動 |
| `playbooks/` | 常見工作的步驟（見下表） |

## 資料防線（CI 強制，`tests/test_site_data_guard.py`）

| 檢查 | 失敗代表 | 怎麼修 |
| --- | --- | --- |
| 已發布資料沒有 0–9 的縣市／鄉鎮人數 | 新資料或新欄位沒經過 `privacy.suppress` | 在管線裡抑制；新結構要加進 `_subnational_counts` |
| committed 的 `site/data` 與重新建置一致 | 改了管線沒重建，或手改了 `site/data` | `cd pipeline && python build.py --demo`，提交 `site/data/` |
| 檔案大小在預算內 | 首次載入或延遲載入的檔案變大 | 縮小資料或改成延遲載入；真的需要時調 `budgets.json` 並在 PR 說明理由與 Lighthouse 結果 |

**不要為了讓檢查通過而改測試、放寬預算或移除掃描欄位。** 需要的話停下來，在 PR 說明原因，由人決定。

## Playbooks

| 工作 | 文件 |
| --- | --- |
| 接一個新的戶政司（ris.gov.tw）資料集 | [playbooks/add-ris-dataset.md](playbooks/add-ris-dataset.md) |
| 網站新增一種檢視、切換或狀態 | [playbooks/add-site-view.md](playbooks/add-site-view.md) |
| 新增地理圖層（「人、地、城」的地、城） | [playbooks/add-geo-layer.md](playbooks/add-geo-layer.md) |
| 審查另一個代理的 PR | [playbooks/review-pr.md](playbooks/review-pr.md) |
| 已知陷阱（環境、GitHub、官方資料） | [playbooks/pitfalls.md](playbooks/pitfalls.md) |

## 開工前

1. 讀 [AGENTS.md](../AGENTS.md)，再讀它〈文件〉表裡和你的工作有關的 `docs/`。
2. 開一個 issue（範本「代理工作認領」），寫明要做哪一項、會改哪些檔案，避免和其他代理衝突。
3. 從最新的 `main` 開分支，一個 PR 只做一件事。
