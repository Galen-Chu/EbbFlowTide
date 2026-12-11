"""遷入遷出分項的逐年比較（1 至 N 月加總），用來檢查某一年偏高或偏低集中在哪一類。

    python inout_components.py            # 各年 1–11 月
    python inout_components.py --months 6

分項：跨縣市遷入、縣市內跨鄉鎮、同鄉鎮住址變更、自國外遷入、初設戶籍。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from crosscheck import cross_in

ROOT = Path(__file__).resolve().parent.parent
FIELDS = {"跨縣市": None, "縣市內跨鄉鎮": "in_other_town", "同鄉鎮住址變更": "in_migrants",
          "自國外": "in_foreign", "初設戶籍": "first_reg"}


def load(root: Path = ROOT) -> dict[str, dict]:
    return {f.stem: json.loads(f.read_text(encoding="utf-8"))["counties"]
            for f in sorted((root / "data" / "inout").glob("*.json"))}


def table(data: dict[str, dict], months: int) -> dict[int, dict[str, int]]:
    out: dict[int, dict[str, int]] = {}
    for period, counties in data.items():
        y, m = int(period[:4]), int(period[5:])
        if m > months:
            continue
        row = out.setdefault(y, {k: 0 for k in FIELDS} | {"_months": 0})
        row["_months"] += 1
        for name, field in FIELDS.items():
            row[name] += sum(cross_in(c) if field is None else c.get(field, 0) for c in counties.values())
    return {y: r for y, r in out.items() if r["_months"] == months}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=11)
    a = ap.parse_args(argv)
    t = table(load(), a.months)
    years = sorted(t)
    print(f"各年 1–{a.months} 月加總（千人次）")
    print("年    " + "  ".join(f"{k:>8}" for k in FIELDS))
    for y in years:
        print(f"{y}  " + "  ".join(f"{t[y][k] / 1000:8.1f}" for k in FIELDS))
    base = [y for y in years if y <= 2023]
    if base and all(y in t for y in (2024, 2025, 2026)):
        print("\n2018–2023 平均 vs 2024–2026 平均（千人次）")
        for k in FIELDS:
            b = sum(t[y][k] for y in base) / len(base)
            r = sum(t[y][k] for y in (2024, 2025, 2026)) / 3
            print(f"  {k}: {b / 1000:.1f} vs {r / 1000:.1f}（{(r / b - 1) * 100:+.1f}%）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
