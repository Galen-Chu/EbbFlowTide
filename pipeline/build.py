"""把 raw/ 的資料（或示意資料）整理成前端用的 site/data/flows.json。

    python build.py --demo      # 用示意資料
    python build.py             # 用 raw/ 的真實資料（需先跑 fetch.py）

不論哪種模式，輸出前都會經過 privacy.py 的規則。
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import demo
from config import LICENSE_NOTE, MAX_ARCS_PER_VIEW, SMALL_CELL_THRESHOLD
from privacy import assert_granularity, protect_breakdown, suppress, suppress_od

OUT = Path(__file__).parent.parent / "site" / "data" / "flows.json"


def load_real() -> dict:
    """真實模式：把 raw/ 轉成與 demo.make() 相同結構。

    已完成：國內遷徙 OD（od_loader.py，raw/od/*.csv）。
    待完成：遷入遷出總量（2023 年以前）、人口基準、外來人口居留、信令人口。
    全部完成前，網站繼續使用示意資料，不混用真實與示意數字。"""
    raise NotImplementedError(
        "OD 已可用 od_loader.py 讀取；其餘資料層尚未接上，請先用 --demo（見 SA 文件「真實資料接入規格」）"
    )


def apply_rules(d: dict) -> dict:
    assert_granularity("domestic_migration", "county")
    assert_granularity("foreign_residents", "county")
    assert_granularity("foreign_by_nationality", "nation")
    assert_granularity("signaling_population", "county")

    d["od"] = {y: suppress_od(m) for y, m in d["od"].items()}
    for y, rows in d["foreign"].items():
        for cid, r in rows.items():
            r["total"] = suppress(r["total"])
            r["parts"] = protect_breakdown(r["total"] or 0, r["parts"])
    d["nationality"] = {y: {k: suppress(v) for k, v in m.items()} for y, m in d["nationality"].items()}
    for r in d["tide"].values():
        r["night"], r["day"] = suppress(r["night"]), suppress(r["day"])
        r["trips"] = [suppress(v) for v in r["trips"]]
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    data = demo.make() if a.demo else load_real()
    data = apply_rules(data)
    data["meta"] = {
        "demo": a.demo,
        "built": date.today().isoformat(),
        "license": LICENSE_NOTE,
        "smallCell": SMALL_CELL_THRESHOLD,
        "maxArcs": MAX_ARCS_PER_VIEW,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    supp = sum(v is None for m in data["od"].values() for row in m.values() for v in row.values())
    print(f"wrote {OUT} ({OUT.stat().st_size/1024:.0f} KB), OD 抑制格數：{supp}")


if __name__ == "__main__":
    main()
