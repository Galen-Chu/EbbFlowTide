"""data/tide（電信信令人口）＋ data/pop（同月戶籍人口）→ 網站日夜潮汐層。

使用最新一期：夜間停留、日間活動與四時段旅次（早晨、中午、午後、晚上），平日與假日各一組。
同月戶籍人口用來比較「實際夜間停留」與「戶籍登記」的差距。縣市層級，數字都很大，
仍照規則套小格抑制。
"""
from __future__ import annotations

import json
from pathlib import Path

from privacy import assert_granularity, suppress

DATASETS = [
    {"name": "全國各縣市電信信令人口統計資料（夜間停留、日間活動、特定區域旅次）", "agency": "內政部統計處",
     "url": "https://data.gov.tw/dataset/160179"},
]
TRIPS = ["morning", "midday", "afternoon", "evening"]


def build(rec: dict, pop: dict | None = None, towns: dict | None = None) -> dict:
    assert_granularity("signaling_population", "county")
    if towns:
        assert_granularity("signaling_population", "town")
    counties = {}
    for cid, c in rec["counties"].items():
        counties[cid] = {
            "night": suppress(c["night_work"]), "day": suppress(c["day_work"]),
            "night_weekend": suppress(c["night_weekend"]), "day_weekend": suppress(c["day_weekend"]),
            "trips": [suppress(c[f"trips_{t}_work"]) for t in TRIPS],
            "trips_weekend": [suppress(c[f"trips_{t}_weekend"]) for t in TRIPS],
            "registered": pop["counties"][cid]["people_total"] if pop else None,
        }
    town_out = {code: {"c": t["county"], "n": t["name"],
                       "night": suppress(t["night_work"]), "day": suppress(t["day_work"]),
                       "night_weekend": suppress(t["night_weekend"]), "day_weekend": suppress(t["day_weekend"]),
                       "trips": [suppress(t[f"trips_{k}_work"]) for k in TRIPS],
                       "trips_weekend": [suppress(t[f"trips_{k}_weekend"]) for k in TRIPS]}
                for code, t in (towns or {}).items()}
    p = rec["period"]
    return {"source": "real", "datasets": DATASETS, "period": p, "first": p, "last": p,
            "registered_period": p if pop else None, "counties": counties, "towns": town_out}


def load(root: Path) -> dict | None:
    d = root / "data" / "tide"
    files = sorted(f for f in d.glob("*.json") if not f.stem.endswith("-towns"))
    if not files:
        return None
    rec = json.loads(files[-1].read_text(encoding="utf-8"))
    pf = root / "data" / "pop" / f"{rec['period']}.json"
    pop = json.loads(pf.read_text(encoding="utf-8")) if pf.exists() else None
    tf = d / f"{rec['period']}-towns.json"
    towns = json.loads(tf.read_text(encoding="utf-8"))["towns"] if tf.exists() else None
    return build(rec, pop, towns)


def from_demo(tide: dict) -> dict:
    counties = {cid: {"night": suppress(t["night"]), "day": suppress(t["day"]),
                      "night_weekend": None, "day_weekend": None,
                      "trips": [suppress(v) for v in t["trips"]], "trips_weekend": None, "registered": None}
                for cid, t in tide.items()}
    return {"source": "demo", "datasets": [], "period": None, "first": "", "last": "",
            "registered_period": None, "counties": counties, "towns": {}}
