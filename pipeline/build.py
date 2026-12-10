"""整理成前端用的 site/data/flows.json。

    python build.py --demo

每個資料層各自決定來源，並記在 meta.layers：
  - 國內遷徙：data/od/ 有期別檔就用真實資料，否則用示意資料
  - 移民居留、日夜潮汐：尚未接上真實資料，使用示意資料
不論來源，輸出前都會經過 privacy.py 的規則。
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import demo
import migration_real
from config import LICENSE_NOTE, MAX_ARCS_PER_VIEW, SMALL_CELL_THRESHOLD
from privacy import assert_granularity, protect_breakdown, suppress

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "flows.json"
OD_DIR = ROOT / "data" / "od"


def apply_rules(d: dict) -> dict:
    assert_granularity("domestic_migration", "county")
    assert_granularity("foreign_residents", "county")
    assert_granularity("foreign_by_nationality", "nation")
    assert_granularity("signaling_population", "county")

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
    ap.add_argument("--demo", action="store_true", help="尚未接上真實資料的圖層使用示意資料（目前必填）")
    a = ap.parse_args()
    if not a.demo:
        raise SystemExit("移民居留與日夜潮汐尚未接上真實資料，請加上 --demo")

    data = demo.make()
    migration = migration_real.load(OD_DIR) or migration_real.from_demo(data["od"])
    del data["od"]  # 國內遷徙只從 migration 讀，不留兩份
    data["migration"] = migration
    data = apply_rules(data)
    data["meta"] = {
        "layers": {"migration": migration["source"], "immigration": "demo", "tide": "demo"},
        "built": date.today().isoformat(),
        "license": LICENSE_NOTE,
        "smallCell": SMALL_CELL_THRESHOLD,
        "maxArcs": MAX_ARCS_PER_VIEW,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    supp = sum(v is None for m in migration["od"].values() for row in m.values() for v in row.values())
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
    print(f"國內遷徙：{migration['source']}，年份 {migration['years']}，抑制格數 {supp}")


if __name__ == "__main__":
    main()
