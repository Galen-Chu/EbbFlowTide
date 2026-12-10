"""把 data/od/YYYY-MM.json（各期縣市 OD）整理成網站的「國內遷徙」資料層。

輸出結構（flows.json 的 migration）：
  source      "real" 或 "demo"
  years       有資料的年份
  months      {年: 該年有幾個月的資料}；未滿 12 個月為部分年度
  od          {年: {起點: {終點: 人次或 null}}}，已套小格抑制與次級抑制
  ins / outs  {年: {縣市: 人次}}，由未抑制的原始值加總
  monthly     [[YYYY-MM, 全國跨縣市人次], ...]
  notes       {年: 說明文字}，人工撰寫的資料異常註記
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from codes import COUNTIES
from config import MIGRATION_NOTES
from od_loader import add, by_year
from privacy import protect_od

IDS = [cid for _, cid, _ in COUNTIES]
DATASET = {
    "name": "各直轄市、縣(市)間遷徙人口數按性別分",
    "agency": "內政部戶政司",
    "url": "https://data.gov.tw/dataset/168209",
}


def _totals(od: dict[str, dict[str, int]]) -> tuple[dict[str, int], dict[str, int]]:
    ins: dict[str, int] = defaultdict(int)
    outs: dict[str, int] = defaultdict(int)
    for o, row in od.items():
        for d, v in row.items():
            outs[o] += v
            ins[d] += v
    return {c: ins[c] for c in IDS}, {c: outs[c] for c in IDS}


def from_periods(months: dict[str, dict[str, dict[str, int]]], source: str = "real",
                 notes: dict[str, str] | None = None) -> dict:
    yearly = by_year(months)
    out = {"source": source, "years": sorted(yearly), "months": {}, "od": {}, "ins": {}, "outs": {},
           "monthly": [[p, sum(sum(r.values()) for r in months[p].values())] for p in sorted(months)],
           "notes": {}}
    for y, (od, n) in yearly.items():
        key = str(y)
        out["months"][key] = n
        out["od"][key] = protect_od(od, IDS)
        out["ins"][key], out["outs"][key] = _totals(od)
        if notes and key in notes:
            out["notes"][key] = notes[key]
    if months:
        out["first"], out["last"] = min(months), max(months)
    if source == "real":
        out["dataset"] = DATASET
    return out


def load(od_dir: Path) -> dict | None:
    files = sorted(od_dir.glob("*.json"))
    if not files:
        return None
    months = {}
    for f in files:
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec["period"] != f.stem:
            raise ValueError(f"{f}: 期別 {rec['period']} 與檔名不符")
        months[rec["period"]] = rec["od"]
    return from_periods(months, "real", MIGRATION_NOTES)


def from_demo(demo_od: dict[int, dict[str, dict[str, int]]]) -> dict:
    """示意資料的遷徙層（沒有 data/od 時使用），結構與真實資料相同。"""
    months = {}
    for y, od in demo_od.items():
        months[f"{y}-12"] = od  # 示意資料一年一筆，當作全年
    out = from_periods(months, "demo")
    out["months"] = {k: 12 for k in out["months"]}
    out["monthly"] = []
    return out


__all__ = ["load", "from_demo", "from_periods", "add"]
