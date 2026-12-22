# 審查另一個代理的 PR

「驗收 OK 可以直接合併」是這個專案的規則，所以審查者要真的驗收，不只看 CI。

## 1. 先看清楚是哪個 PR

```bash
gh api "repos/Galen-Chu/EbbFlowTide/pulls?state=open" --jq '.[] | "#\(.number) [\(.head.ref) → \(.base.ref)] \(.title)"'
```

- **合併前一定再確認 head ref**，曾經誤合併過 Dependabot 的 PR。
- 疊在一起的 PR（base 不是 `main`）：由下往上審、由下往上合併；用 merge commit（不要 squash），合併一個後把下一個的 base 改成 `main`。

## 2. CI 與本機

```bash
git fetch origin <branch> && git switch --detach origin/<branch>
devkit/check.sh                  # 本機的 axe 可能比 CI 新，能多抓到問題
```

疊在一起的 PR：在最上層分支跑一次，就涵蓋全部。

## 3. 逐項看

| 看什麼 | 怎麼看 |
| --- | --- |
| 隱私 | 新的輸出（網站、CSV、JSON）有沒有低於 10 的人數、有沒有比 `MAX_GRANULARITY` 更細的層級；實際下載 CSV 看 |
| 數字 | PR 說明有沒有和官方數字交叉比對；自己抽一兩個數字對官方頁面 |
| 授權 | 新資料來源的授權；打不開資料集頁面就在回覆中註明 |
| 畫面 | `python devkit/shot.py <相關 hash>`，中英 × 1280／390 都看 |
| 大小 | `budgets.json` 有沒有被調高；調高要有理由與 Lighthouse 結果 |
| 文件 | `CHANGELOG.md`、`docs/`、`AGENTS.md` 是否同步 |
| 範圍 | 一個 PR 一件事；有沒有順手改了無關的檔案 |

## 4. 處理問題

- 小問題（例如無障礙名稱）：直接在該分支補一個 commit，說明原因，CI 綠了再合併。
- 規則問題（隱私、授權、估算補值）：不要合併，在 PR 留言說明，交給人決定。

## 5. 合併後

確認 `Deploy site to GitHub Pages` 成功，`main` 上 `devkit/check.sh` 仍全綠。
