"""整理成前端用的 site/data/flows.json。

    python build.py --demo

每個資料層各自決定來源，並記在 meta.layers：
  - 國內遷徙：data/inout/ 有期別檔就用真實資料（另用 data/od/、data/pop/），否則用示意資料
  - 移民居留、日夜潮汐：尚未接上真實資料，使用示意資料
不論來源，輸出前都會經過 privacy.py 的規則。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import demo
import migration_real
import residency_real
import tide_real
from config import LICENSE_NOTE, MAX_ARCS_PER_VIEW, SMALL_CELL_THRESHOLD
from privacy import assert_granularity, suppress

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "flows.json"
TOWNS_OUT = OUT.parent / "towns-data.json"


def apply_rules(d: dict) -> dict:
    assert_granularity("domestic_migration", "county")
    assert_granularity("foreign_residents", "county")
    assert_granularity("foreign_by_nationality", "nation")
    assert_granularity("signaling_population", "county")

    # 移民居留在 residency_real 內處理：縣市只公開總數，身分別只給全國
    # 日夜潮汐在 tide_real 內套小格抑制
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="尚未接上真實資料的圖層（日夜潮汐，以及缺資料時的其他圖層）使用示意資料（目前必填）")
    a = ap.parse_args()
    if not a.demo:
        raise SystemExit("日夜潮汐尚未接上真實資料，請加上 --demo")

    data = demo.make()
    migration = migration_real.load(ROOT) or migration_real.from_demo(data["od"])
    del data["od"]  # 國內遷徙只從 migration 讀，不留兩份
    data["migration"] = migration
    immigration = residency_real.load(ROOT) or residency_real.from_demo(data["foreign"], data["counties"])
    del data["foreign"], data["nationality"]
    data["immigration"] = immigration
    data["tide"] = tide_real.load(ROOT) or tide_real.from_demo(data["tide"])
    data = apply_rules(data)
    data["meta"] = {
        "layers": {"migration": migration["source"], "immigration": immigration["source"], "tide": data["tide"]["source"]},
        "built": date.today().isoformat(),
        "license": LICENSE_NOTE,
        "smallCell": SMALL_CELL_THRESHOLD,
        "maxArcs": MAX_ARCS_PER_VIEW,
    }
    # 鄉鎮資料只在下鑽時需要，另存一檔延後載入；主檔只留「哪些年份有鄉鎮資料」
    towns = {"migration": migration.pop("towns", {}) or {}, "tide": data["tide"].pop("towns", {}) or {}}
    migration["townYears"] = sorted(int(y) for y in towns["migration"])
    data["tide"]["hasTowns"] = bool(towns["tide"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # 一律 UTF-8：沒指定時 Windows 用 cp1252／cp950，遇到中文會在寫到一半時崩潰並留下空檔
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    TOWNS_OUT.write_text(json.dumps(towns, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {TOWNS_OUT} ({TOWNS_OUT.stat().st_size / 1024:.0f} KB)")
    supp = sum(v is None for m in migration["od"].values() for row in m.values() for v in row.values())
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
    print(f"國內遷徙：{migration['source']}，年份 {migration['years']}，抑制格數 {supp}")
    print(f"移民居留：{immigration['source']}，年份 {immigration['years']}，縣市只公開總數")
    print(f"日夜潮汐：{data['tide']['source']}，資料時點 {data['tide']['period']}")


if __name__ == "__main__":
    # 摘要含中文；Windows 主控台或管線預設不是 UTF-8 時，print 會丟 UnicodeEncodeError
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
