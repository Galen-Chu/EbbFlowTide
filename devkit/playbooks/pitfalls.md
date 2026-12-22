# 已知陷阱

實際踩過的問題。遇到相同狀況時照這裡做，不要繞過限制。

## 開發環境

| 狀況 | 做法 |
| --- | --- |
| 連不到 ris.gov.tw、statis.moi.gov.tw、cdnjs | 很多沙箱有網路白名單。官方 API 用 `probe-*.yml`／`fetch-*.yml` 在 GitHub Actions 上跑；前端函式庫用 `devkit/setup.sh` 下載的 npm 副本（`LOCAL_LIBS`） |
| `pip install playwright==…` 後瀏覽器啟動不了 | Playwright 版本要對上已安裝的瀏覽器。`devkit/setup.sh` 不會換掉能用的版本；被換掉時重裝原本的版本 |
| `devkit/check.sh` 的 grep 結果時有時無 | 腳本用了 `set -o pipefail`；`echo … \| grep -q` 會因 SIGPIPE 誤判，改用 `grep -q … <<<"$var"` |
| 本機 axe 比 CI 新，多出違規 | 是真的問題（例如可見文字不在無障礙名稱裡），修掉；CI 的版本也該跟上 |

## GitHub

| 狀況 | 做法 |
| --- | --- |
| force-push 被拒 | 不要繞過。要同步 `main` 就 merge，再一般 push |
| 機器人（`GITHUB_TOKEN`）開的資料 PR 沒有 CI | 正常現象。自己確認只改了 `data/`、摘要數字合理再合併 |
| GraphQL 不能用 | 用 REST：`gh api repos/{o}/{r}/pulls …`；草稿轉正式：`POST /repos/{o}/{r}/pulls/{n}/ccr/ready_for_review` |
| 疊在一起的 PR 合併後，下一個 PR 改 base 回 422 | GitHub 已自動改成 `main`，直接合併即可 |
| 不能建立 release 或推 tag | 權限限制；把 release 說明交給維護者手動建立 |

## 官方資料

| 狀況 | 做法 |
| --- | --- |
| 113 年 8 月（11308）欄位變中文 | ODRP011、ODRP014、ODRP060 都是；對照寫在 `ris_fields.py` |
| 某期「查無資料」 | 先重跑單期；仍查無就記錄缺口、網站加註，**不估算補值**（2018-10 曾是暫時性、2022-03 出生死亡是永久缺漏） |
| 內政部統計查詢網回 HTML「網站維護中」 | 暫時性；`moi_stat.py` 會重試並顯示頁面文字，排程失敗會自動開 issue，之後重跑 |
| 高雄三民、鳳山在 2020-02 前拆兩碼 | `codes.TOWN_MERGE` 併回 |
| 112 年 8 月 OD 金門、連江代碼少開頭 0 | `od_loader.py` 只對 10 碼且以 9 開頭者補 0 並比對縣市名 |
| 信令同一期有兩個版本 | 採用與新聞稿一致、鄉鎮加總對得上的版本，寫死在 `fetch_tide.py` 的 `SOURCES` |
| 官方數字本身錯誤 | 期別檔保留原值，在 `config.RESIDENCY_ERRATA` 之類的勘誤表登記並附 `issues` |

## 網站

| 狀況 | 做法 |
| --- | --- |
| 疊加的圖層擋住點選 | `pointer-events:none` |
| 重繪後鍵盤焦點跑掉 | 不要在每次繪圖時重新排序元素；進入時排序一次 |
| 手機上點選後提示框立刻消失 | 觸控後短時間內忽略合成的 `mouseleave`（`touchTip`） |
| 版面跳動（CLS）變大 | 字型 `display=optional`；資料載入前保留面板空間；長的說明文字放地圖下方 |
