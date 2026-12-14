"""戶政司村里資料 → 縣市加總，每月擷取與補撈（給 GitHub Actions 用）。

    python fetch_ris.py --dataset ODRP011 --start 10701 --end 10712
    python fetch_ris.py --dataset ODRP014                  # 排程預設：最近 3 個月中缺少的期別

資料集（107 年 1 月起；更早的期別 API 回傳「查無資料」）：
  ODRP011  現住人口遷入、遷出登記統計 → data/inout/YYYY-MM.json（所有數值欄位，男女合計）
  ODRP014  村里戶數、單一年齡人口     → data/pop/YYYY-MM.json（戶數與人口總數）
  ODRP010  村里出生、死亡（107/01–109/08） → data/vital/YYYY-MM.json（只留出生、死亡總數）
  ODRP060  同上，含同婚（109/09 起）     → data/vital/（同一份時間序列；ODRP010 之後只剩零星期別）

每期：抓所有分頁 → 驗證 → 依村里代碼前 5 碼加總到縣市 → 寫檔。
任何一期驗證失敗，整批以非 0 結束且不寫檔；API 回「查無資料」視為尚未發布。
"""
from __future__ import annotations

import argparse
import os
import json
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codes import (COUNTIES, NAME_OF, county_from_area_code, county_from_name,  # noqa: E402
                   normalize_area_code, roc_yyymm_to_iso)
from fetch_od import recent_periods, roc_periods  # noqa: E402
import ris_api  # noqa: E402
from ris_fields import CN_TO_EN  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IDS = [cid for _, cid, _ in COUNTIES]
BOM = "\ufeff"
ID_FIELDS = {"statistic_yyymm", "district_code", "site_id", "village"}

DATASETS = {
    "ODRP011": {
        "out_dir": ROOT / "data" / "inout",
        "town_dir": ROOT / "data" / "inout-towns",
        "town_keep": ["in_total", "out_total"],  # 鄉鎮只留遷入、遷出總數（男女合計）
        "name": "現住人口遷入、遷出登記統計表（新增區域代碼）",
        "page": "https://data.gov.tw/dataset/77144",
        "required": ["in_total_m", "in_total_f", "out_total_m", "out_total_f"],
        "keep": None,  # None＝保留所有數值欄位
    },
    "ODRP014": {
        "out_dir": ROOT / "data" / "pop",
        "town_dir": ROOT / "data" / "pop-towns",
        "town_keep": ["people_total"],
        "name": "村里戶數、單一年齡人口（新增區域代碼）",
        "page": "https://data.gov.tw/dataset/77132",
        "required": ["household_no", "people_total", "people_total_m", "people_total_f"],
        "keep": ["household_no", "people_total"],
    },
    "ODRP010": {
        "out_dir": ROOT / "data" / "vital",
        "town_dir": ROOT / "data" / "vital-towns",
        "town_keep": ["birth_total", "death_total"],
        "name": "各村(里)戶籍人口統計月報表（出生、死亡）",
        "page": "https://data.gov.tw/dataset/77140",
        "required": ["birth_total", "death_total"],
        "keep": ["birth_total", "death_total"],  # 結婚、離婚對數不用
        "until": "10908",
    },
    "ODRP060": {
        "out_dir": ROOT / "data" / "vital",
        "town_dir": ROOT / "data" / "vital-towns",
        "town_keep": ["birth_total", "death_total"],
        "name": "各村(里)人口統計月報表（含同婚；出生、死亡）",
        "page": "https://data.gov.tw/dataset/131138",
        "required": ["birth_total", "death_total"],
        "keep": ["birth_total", "death_total"],
        "from": "10909",
    },
}


def clean(row: dict, dataset: str) -> dict:
    """統一欄位名稱：去掉 BOM（107 年 1 月）與空白，中文欄位名稱（113 年 8 月）換成英文。"""
    names = CN_TO_EN.get(dataset, {})
    out = {}
    for k, v in row.items():
        k = k.replace(BOM, "").strip()
        out[names.get(k, k)] = v
    return out


def merge_sex(field: str) -> str:
    """in_total_m / in_total_f → in_total；其他欄位原樣。"""
    return field[:-2] if field.endswith(("_m", "_f")) else field


def aggregate_towns(dataset: str, rows: list[dict]) -> dict[str, dict[str, int]]:
    """把（已驗證、已清理欄名的）村里資料加總到鄉鎮市區：8 碼代碼＝縣市 5 碼＋鄉鎮 3 碼，與地圖 TOWNCODE 相同。"""
    keep = DATASETS[dataset]["town_keep"]
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in rows:
        code = normalize_area_code(r["district_code"])[:8]
        for k, v in r.items():
            if k in ID_FIELDS or merge_sex(k) not in keep:
                continue
            if DATASETS[dataset]["keep"] is not None and k not in keep:
                continue  # 人口：只取總計欄，不把 _m/_f 再加一次
            out[code][merge_sex(k)] += int(str(v).replace(",", "").strip() or 0)
    return {c: dict(sorted(v.items())) for c, v in sorted(out.items())}


def aggregate(dataset: str, period: str, rows: list[dict]) -> dict[str, dict[str, int]]:
    """驗證並把村里資料加總到縣市。格式不符一律拋出例外。"""
    cfg = DATASETS[dataset]
    if not rows:
        raise ValueError(f"{dataset}/{period}：沒有資料列")
    rows = [clean(r, dataset) for r in rows]
    missing = [f for f in ["statistic_yyymm", "district_code", "site_id", *cfg["required"]] if f not in rows[0]]
    if missing:
        raise ValueError(f"{dataset}/{period}：缺少欄位 {missing}；實際欄位 {list(rows[0])[:12]}…")
    out: dict[str, dict[str, int]] = {c: defaultdict(int) for c in IDS}
    for i, r in enumerate(rows):
        if r["statistic_yyymm"].strip() != period:
            raise ValueError(f"{dataset}/{period} 第 {i + 1} 筆：期別為 {r['statistic_yyymm']}")
        c = county_from_area_code(r["district_code"])
        if county_from_name(r["site_id"][:3]) != c:
            raise ValueError(f"{dataset}/{period} 第 {i + 1} 筆：代碼 {r['district_code']} 與 {r['site_id']} 縣市不一致")
        for k, v in r.items():
            if k in ID_FIELDS:
                continue
            if cfg["keep"] is None:
                key = merge_sex(k)  # 遷入遷出：男女合計
            elif k in cfg["keep"]:
                key = k  # 人口：只取指定的總計欄位，不合併 _m/_f，避免重複計算
            else:
                continue
            try:
                n = int(str(v).replace(",", "").strip() or 0)
            except ValueError:
                raise ValueError(f"{dataset}/{period} 第 {i + 1} 筆：{k}={v!r} 不是整數") from None
            # 村里調整欄位（vlg_chg_*）可能為負；其餘不得為負
            if n < 0 and not k.startswith("vlg_chg"):
                raise ValueError(f"{dataset}/{period} 第 {i + 1} 筆：{k} 為負數 {n}")
            out[c][key] += n
    empty = [NAME_OF[c] for c in IDS if not out[c]]
    if empty:
        raise ValueError(f"{dataset}/{period}：這些縣市沒有任何村里資料 {empty}")
    return {c: dict(sorted(v.items())) for c, v in out.items()}


def process(dataset: str, period: str, out_dir: Path,
            fetch: Callable[[str, str], list[dict]] | None = None,
            town_dir: Path | None = None) -> dict | None:
    """回傳寫入的紀錄；API 查無資料時回傳 None（尚未發布）。給 town_dir 時另寫鄉鎮加總檔。"""
    rows = (fetch or ris_api.fetch_all)(dataset, period)
    if not rows:
        return None
    counties = aggregate(dataset, period, rows)
    if town_dir is not None:
        towns = aggregate_towns(dataset, [clean(r, dataset) for r in rows])
        for key in DATASETS[dataset]["town_keep"]:
            for c in IDS:
                tsum = sum(t.get(key, 0) for code, t in towns.items() if county_from_area_code(code + "000") == c)
                if tsum != counties[c].get(key, 0):
                    raise ValueError(f"{dataset}/{period} {c} {key}：鄉鎮加總 {tsum} ≠ 縣市 {counties[c].get(key, 0)}")
        trec = {"period": roc_yyymm_to_iso(period), "dataset": dataset, "towns": towns}
        (town_dir / f"{trec['period']}.json").write_text(
            json.dumps(trec, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    rec = {
        "period": roc_yyymm_to_iso(period),
        "dataset": dataset,
        "source": DATASETS[dataset]["page"],
        "url": ris_api.BASE.format(code=dataset, yyymm=period),
        "records": len(rows),
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "counties": counties,
    }
    (out_dir / f"{rec['period']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return rec


def summarize(dataset: str, records: list[dict], pending: list[str], skipped: list[str]) -> str:
    lines = [f"## {DATASETS[dataset]['name']}（{dataset}）更新", ""]
    if records:
        if dataset == "ODRP011":
            lines += ["| 期別 | 村里筆數 | 全國遷入 | 全國遷出 |", "| --- | ---: | ---: | ---: |"]
            for r in records:
                ins = sum(c.get("in_total", 0) for c in r["counties"].values())
                outs = sum(c.get("out_total", 0) for c in r["counties"].values())
                lines.append(f"| {r['period']} | {r['records']:,} | {ins:,} | {outs:,} |")
        elif dataset in ("ODRP010", "ODRP060"):
            lines += ["| 期別 | 村里筆數 | 全國出生 | 全國死亡 |", "| --- | ---: | ---: | ---: |"]
            for r in records:
                b = sum(c.get("birth_total", 0) for c in r["counties"].values())
                d = sum(c.get("death_total", 0) for c in r["counties"].values())
                lines.append(f"| {r['period']} | {r['records']:,} | {b:,} | {d:,} |")
        else:
            lines += ["| 期別 | 村里筆數 | 全國人口 | 全國戶數 |", "| --- | ---: | ---: | ---: |"]
            for r in records:
                pop = sum(c.get("people_total", 0) for c in r["counties"].values())
                hh = sum(c.get("household_no", 0) for c in r["counties"].values())
                lines.append(f"| {r['period']} | {r['records']:,} | {pop:,} | {hh:,} |")
        lines.append("")
    if skipped:
        lines.append(f"已存在而略過：{', '.join(skipped)}")
    if pending:
        lines.append(f"尚未發布（查無資料）：{', '.join(pending)}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=sorted(DATASETS), required=True)
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--max-periods", type=int, default=24)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--summary", type=Path)
    a = ap.parse_args(argv)

    out_dir = a.out_dir or DATASETS[a.dataset]["out_dir"]
    town_dir = (a.out_dir.parent / f"{a.out_dir.name}-towns") if a.out_dir else DATASETS[a.dataset]["town_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    town_dir.mkdir(parents=True, exist_ok=True)
    periods = roc_periods(a.start, a.end or a.start) if a.start else recent_periods(date.today())
    lo, hi = DATASETS[a.dataset].get("from"), DATASETS[a.dataset].get("until")
    outside = [p for p in periods if (lo and p < lo) or (hi and p > hi)]
    if outside:
        print(f"{a.dataset} 只涵蓋 {lo or '最早'}–{hi or '最新'}，略過 {len(outside)} 期：{', '.join(outside[:6])}{'…' if len(outside) > 6 else ''}")
        periods = [p for p in periods if p not in outside]
    done = lambda p: all((d / f"{roc_yyymm_to_iso(p)}.json").exists() for d in (out_dir, town_dir))  # noqa: E731
    skipped = [p for p in periods if done(p) and not a.overwrite]
    todo = [p for p in periods if p not in skipped]
    if len(todo) > a.max_periods:
        print(f"本次只處理前 {a.max_periods} 期，其餘 {len(todo) - a.max_periods} 期請再執行一次")
        todo = todo[: a.max_periods]

    import tempfile
    records, pending = [], []
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp)
        staged_towns = staged / "towns"
        staged_towns.mkdir()
        for i, p in enumerate(todo):
            if i:
                time.sleep(1)
            try:
                rec = process(a.dataset, p, staged, town_dir=staged_towns)
            except Exception as e:  # noqa: BLE001
                print(f"::error::{a.dataset}/{p} 失敗，整批不寫入：{e}")
                return 1
            if rec is None:
                pending.append(p)
            else:
                records.append(rec)
                print(f"{a.dataset}/{p}：{rec['records']:,} 個村里")
        for f in staged.glob("*.json"):
            dest = out_dir / f.name
            if a.overwrite or not dest.exists():  # 只補鄉鎮檔時不改動既有縣市檔
                f.replace(dest)
        for f in staged_towns.glob("*.json"):
            f.replace(town_dir / f.name)

    text = summarize(a.dataset, records, pending, skipped)
    print(text)
    if a.summary:
        a.summary.write_text(text, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
