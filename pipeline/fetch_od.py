"""縣市間遷徙 OD 的每月擷取與補撈（給 GitHub Actions 用，也可在本機執行）。

    python fetch_od.py --mode discover                       # 只列出找到的各期下載網址
    python fetch_od.py --start 11208 --end 11510             # 補撈指定範圍內缺少的期別
    python fetch_od.py --start 11208 --end 11510 --overwrite # 官方修正舊資料時強制重抓
    python fetch_od.py                                       # 排程預設：最近 3 個月中缺少的期別

每期流程：找網址 → 下載 → od_loader 驗證並加總 → 寫入 data/od/YYYY-MM.json。
找不到網址的期別視為「尚未發布」，不算失敗；任何一期驗證失敗，整批以非 0 結束且不寫檔。
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import tempfile
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codes import NAME_OF, roc_yyymm_to_iso  # noqa: E402
from od_loader import net, read_month  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "od"
MANUAL_URLS = Path(__file__).resolve().parent / "sources" / "od_urls.json"

# 依序嘗試的目錄頁；官方來源優先
CATALOGS: list[tuple[str, str]] = [
    ("json", "https://data.gov.tw/api/v2/rest/dataset/168209"),
    ("html", "https://data.gov.tw/dataset/168209"),
    ("html", "https://odportal.tw/dataset/a9szd8x7"),
]
UA = {"User-Agent": "EbbFlowTide-pipeline/0.2 (+https://github.com/Galen-Chu/EbbFlowTide)"}
PERIOD_RE = re.compile(r"(?<!\d)(1\d{2}(?:0[1-9]|1[0-2]))(?!\d)")
DOWNLOAD_PAUSE_SEC = 5


# ---------------------------------------------------------------- 期別
def roc_periods(start: str, end: str) -> list[str]:
    y, m = int(start[:3]), int(start[3:])
    ey, em = int(end[:3]), int(end[3:])
    if (y, m) > (ey, em):
        raise ValueError(f"起始期別 {start} 晚於結束期別 {end}")
    out = []
    while (y, m) <= (ey, em):
        out.append(f"{y:03d}{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def recent_periods(today: date, months: int = 3) -> list[str]:
    """排程預設範圍：不含當月的最近 N 個月（官方約次月 10 日發布）。"""
    y, m = today.year - 1911, today.month
    out = []
    for _ in range(months):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        out.append(f"{y:03d}{m:02d}")
    return sorted(out)


# ---------------------------------------------------------------- 找網址
def _walk(obj: Any) -> Iterable[dict]:
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def urls_from_json(doc: Any) -> dict[str, str]:
    """在任意結構的 JSON 中找「描述含期別」且「有 http 網址」的物件。不依賴特定欄位名稱。"""
    found: dict[str, str] = {}
    for d in _walk(doc):
        strings = [v for v in d.values() if isinstance(v, str)]
        urls = [s for s in strings if s.startswith("http")]
        texts = [s for s in strings if not s.startswith("http")]
        if not urls:
            continue
        url = next((u for u in urls if ".csv" in u.lower() or "download" in u.lower()), urls[0])
        period = _period_in(url) or next((p for t in texts if (p := _period_in(t)) and "遷徙" in t), None)
        if period:
            found.setdefault(period, url)
    return found


def urls_from_html(page: str, base: str) -> dict[str, str]:
    """從 HTML 的連結找 CSV 下載網址；期別取自網址本身，否則取自連結附近的文字。"""
    found: dict[str, str] = {}
    for m in re.finditer(r'href=["\']([^"\']+)["\']', page):
        href = html.unescape(m.group(1))
        if not (".csv" in href.lower() or "download" in href.lower()):
            continue
        url = href if href.startswith("http") else _join(base, href)
        period = _period_in(href)
        if not period:
            window = re.sub(r"<[^>]+>", " ", page[max(0, m.start() - 300): m.end() + 300])
            hit = re.search(r"(1\d{2}(?:0[1-9]|1[0-2]))\s*各直轄市", window)
            period = hit.group(1) if hit else None
        if period:
            found.setdefault(period, url)
    return found


def _period_in(s: str) -> str | None:
    m = PERIOD_RE.search(s)
    return m.group(1) if m else None


def _join(base: str, href: str) -> str:
    from urllib.parse import urljoin
    return urljoin(base, href)


def fetch_text(url: str, timeout: int = 60) -> str:
    with urlopen(Request(url, headers=UA), timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def discover(log=print) -> dict[str, str]:
    """回傳 {民國年月: 下載網址}。手動設定檔優先，其次依序查目錄頁。"""
    found: dict[str, str] = {}
    if MANUAL_URLS.exists():
        manual = json.loads(MANUAL_URLS.read_text(encoding="utf-8"))
        found.update(manual)
        log(f"手動設定檔：{len(manual)} 期")
    for kind, url in CATALOGS:
        try:
            text = fetch_text(url)
            got = urls_from_json(json.loads(text)) if kind == "json" else urls_from_html(text, url)
            new = {p: u for p, u in got.items() if p not in found}
            found.update(new)
            log(f"{url}：找到 {len(got)} 期（新增 {len(new)} 期）")
        except Exception as e:  # noqa: BLE001 — 單一目錄失敗不影響其他來源
            log(f"{url}：無法使用（{type(e).__name__}: {e}）")
    return dict(sorted(found.items()))


# ---------------------------------------------------------------- 下載與寫檔
def download(url: str, dest: Path, retries: int = 3) -> str:
    for i in range(retries):
        try:
            h = hashlib.sha256()
            with urlopen(Request(url, headers=UA), timeout=300) as r, open(dest, "wb") as f:
                while chunk := r.read(1 << 20):
                    h.update(chunk)
                    f.write(chunk)
            return h.hexdigest()
        except Exception:  # noqa: BLE001
            if i == retries - 1:
                raise
            time.sleep(2 ** (i + 1))
    raise RuntimeError("unreachable")


def process(period: str, url: str, out_dir: Path, workdir: Path) -> dict:
    csv_path = workdir / f"{period}.csv"
    sha = download(url, csv_path)
    iso, od = read_month(csv_path)
    if iso != roc_yyymm_to_iso(period):
        raise ValueError(f"{period}：檔案內容的期別是 {iso}，與網址對應的期別不符（{url}）")
    total = sum(sum(r.values()) for r in od.values())
    record = {
        "period": iso,
        "source": "https://data.gov.tw/dataset/168209",
        "url": url,
        "sha256": sha,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total": total,
        "od": {o: dict(sorted(r.items())) for o, r in sorted(od.items())},
    }
    (out_dir / f"{iso}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    csv_path.unlink(missing_ok=True)
    return record


def summarize(records: list[dict], pending: list[str], skipped: list[str]) -> str:
    lines = ["## 縣市間遷徙 OD 更新", ""]
    if records:
        lines += ["| 期別 | 跨縣市遷徙 | 淨流出最多 | 淨流入最多 |", "| --- | ---: | --- | --- |"]
        for r in records:
            n = sorted(net(r["od"]).items(), key=lambda x: x[1])
            lines.append(f"| {r['period']} | {r['total']:,} | {NAME_OF[n[0][0]]} {n[0][1]:+,} | {NAME_OF[n[-1][0]]} {n[-1][1]:+,} |")
        lines.append("")
    if skipped:
        lines.append(f"已存在而略過：{', '.join(skipped)}")
    if pending:
        lines.append(f"尚未發布（找不到網址）：{', '.join(pending)}")
    lines += ["", "原始 CSV 不進版控；網址與 SHA-256 記錄在各期別檔中。"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["fetch", "discover"], default="fetch")
    ap.add_argument("--start", help="民國年月，例如 11208；省略則用最近 3 個月")
    ap.add_argument("--end", help="民國年月，例如 11510")
    ap.add_argument("--overwrite", action="store_true", help="重抓已存在的期別")
    ap.add_argument("--max-periods", type=int, default=12, help="單次最多處理的期別數")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--summary", type=Path, help="把摘要另存成檔案（給 PR 內文用）")
    a = ap.parse_args(argv)

    urls = discover()
    if a.mode == "discover":
        for p, u in urls.items():
            print(f"{p}\t{u}")
        print(f"共 {len(urls)} 期")
        return 0 if urls else 1

    if a.start:
        periods = roc_periods(a.start, a.end or a.start)
    else:
        periods = recent_periods(date.today())
    a.out_dir.mkdir(parents=True, exist_ok=True)
    skipped = [p for p in periods if (a.out_dir / f"{roc_yyymm_to_iso(p)}.json").exists() and not a.overwrite]
    todo = [p for p in periods if p not in skipped]
    pending = [p for p in todo if p not in urls]
    todo = [p for p in todo if p in urls]
    if len(todo) > a.max_periods:
        print(f"本次只處理前 {a.max_periods} 期，其餘 {len(todo) - a.max_periods} 期請再執行一次")
        todo = todo[: a.max_periods]

    records = []
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "out"
        staged.mkdir()
        for i, p in enumerate(todo):
            if i:
                time.sleep(DOWNLOAD_PAUSE_SEC)
            print(f"處理 {p}：{urls[p]}")
            try:
                records.append(process(p, urls[p], staged, Path(tmp)))
            except Exception as e:  # noqa: BLE001
                print(f"::error::{p} 失敗，整批不寫入：{e}")
                return 1
        for f in staged.glob("*.json"):  # 全部成功才搬到正式目錄
            f.replace(a.out_dir / f.name)

    text = summarize(records, pending, skipped)
    print(text)
    if a.summary:
        a.summary.write_text(text, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
