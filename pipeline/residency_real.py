"""data/residency（外來人口居留，月底存量）＋ data/pop（戶籍人口）→ 網站移民居留層。

每一年取「居留與人口都有資料的最後一個月」：完整年度為 12 月底，當年度為最新月份。
縣市著色用每千名戶籍人口的外來居留人數；分母是同一個月的戶籍人口。

隱私：外來居留最細到縣市；身分別（外國人、大陸地區人民、香港澳門居民、無戶籍國民）
在縣市層級套小格抑制與二維次級抑制，因為各縣市總數與全國各身分別人數都會公開。
依國籍的細分不在這份資料裡，也只會給全國總量。
"""
from __future__ import annotations

import json
from pathlib import Path

from codes import COUNTIES
from config import RESIDENCY_NOTES
from privacy import protect_table, suppress

STATUSES = ["外國人", "大陸地區人民", "香港澳門居民", "無戶籍國民"]
DATASETS = [
    {"name": "外來人口在臺居留人數─按區域別、性別分", "agency": "內政部移民署",
     "url": "https://data.gov.tw/dataset/14372"},
    {"name": "村里戶數、單一年齡人口", "agency": "內政部戶政司",
     "url": "https://data.gov.tw/dataset/77132"},
]


def _read_dir(d: Path) -> dict[str, dict]:
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(d.glob("*.json"))}


def build(res: dict[str, dict], pop: dict[str, dict], notes: dict[str, str] | None = None) -> dict:
    ids = [c[1] for c in COUNTIES]
    pick: dict[str, str] = {}
    for iso in sorted(set(res) & set(pop)):
        pick[iso[:4]] = iso  # 排序後每年最後一個共同月份
    if not pick:
        raise ValueError("外來居留與人口統計沒有重疊的月份")
    years = sorted(pick)

    counties, national, pops, months, notes_out = {}, {}, {}, {}, {}
    for y in years:
        iso = pick[y]
        r, p = res[iso], pop[iso]
        raw = {cid: dict(r["counties"][cid]["parts"]) for cid in ids}
        parts = protect_table(raw)
        counties[y] = {cid: {"total": suppress(r["counties"][cid]["total"]), "parts": parts[cid]}
                       for cid in ids}
        national[y] = {"total": r["total"], "parts": {s: r["by_status"][s] for s in STATUSES},
                       "unknown": r["unknown"].get("總計", 0)}
        pops[y] = {cid: p["counties"][cid]["people_total"] for cid in ids}
        months[y] = int(iso[5:])
        parts_note = []
        if months[y] < 12:
            parts_note.append(f"{y} 年為 {months[y]} 月底的人數（最新一期）。")
        for issue in r.get("issues", []):
            parts_note.append(f"官方資料疑有錯誤：{issue['note']}")
        if (notes or {}).get(y):
            parts_note.append(notes[y])
        if parts_note:
            notes_out[y] = " ".join(parts_note)

    first = f"{years[0]}-01"
    monthly = [[iso, res[iso]["total"]] for iso in sorted(res) if iso >= first]
    return {
        "source": "real",
        "datasets": DATASETS,
        "years": [int(y) for y in years],
        "first": monthly[0][0],
        "last": monthly[-1][0],
        "months": months,
        "counties": counties,
        "national": national,
        "pop": pops,
        "monthly": monthly,
        "notes": notes_out,
    }


def load(root: Path) -> dict | None:
    rd, pd = root / "data" / "residency", root / "data" / "pop"
    if not rd.is_dir() or not pd.is_dir() or not any(rd.glob("*.json")):
        return None
    return build(_read_dir(rd), _read_dir(pd), RESIDENCY_NOTES)


def from_demo(foreign: dict, counties: list[dict]) -> dict:
    """示意資料轉成同樣的結構，前端只需處理一種格式。"""
    ids = [c["id"] for c in counties]
    years = sorted(foreign, key=int)
    out_c, nat, pops = {}, {}, {}
    for y in years:
        ys = str(y)
        raw = {cid: foreign[y][cid]["parts"] for cid in ids}
        parts = protect_table(raw)
        out_c[ys] = {cid: {"total": suppress(foreign[y][cid]["total"]), "parts": parts[cid]} for cid in ids}
        nat[ys] = {"total": sum(foreign[y][cid]["total"] for cid in ids),
                   "parts": {s: sum(foreign[y][cid]["parts"][s] for cid in ids) for s in STATUSES},
                   "unknown": 0}
        pops[ys] = {c["id"]: c["pop"] for c in counties}
    return {"source": "demo", "datasets": [], "years": [int(y) for y in years],
            "first": f"{years[0]}", "last": f"{years[-1]}", "months": {str(y): 12 for y in years},
            "counties": out_c, "national": nat, "pop": pops, "monthly": [], "notes": {}}
