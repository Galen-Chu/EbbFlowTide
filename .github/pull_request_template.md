## 做了什麼

<!-- 一個 PR 一件事。對應的 issue：#… -->

## 怎麼驗證

<!-- 數字和官方哪份資料比對過？附上截圖（python devkit/shot.py …）。 -->

## 檢查

- [ ] `devkit/check.sh` 全部 PASS（改版面或載入方式另跑 `--lighthouse`）
- [ ] 沒有放寬隱私規則（小格抑制、`MAX_GRANULARITY`）；新輸出只含已抑制的數字
- [ ] 沒有手改 `data/` 或 `site/data/`；改了管線已重跑 `build.py --demo` 並提交
- [ ] 官方查無的期別沒有估算補值，已記錄缺口
- [ ] 新資料來源的授權已寫在下方
- [ ] 中英文、1280／390 寬都看過
- [ ] 已更新 `CHANGELOG.md`，以及相關的 `docs/`、`AGENTS.md`

## 檔案大小與已知限制

<!-- devkit/budgets.json 有沒有調整？為什麼？還有哪些已知限制？ -->
