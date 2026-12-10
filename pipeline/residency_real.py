"""data/residency（外來人口居留，月底存量）＋ data/pop（戶籍人口）→ 網站移民居留層。

每一年取「居留與人口都有資料的最後一個月」：完整年度為 12 月底，當年度為最新月份。
縣市著色用每千名戶籍人口的外來居留人數；分母是同一個月的戶籍人口。

隱私：外來居留最細到縣市，縣市只公開總數；身分別（外國人、中國大陸地區人民、
香港澳門居民、無戶籍國民）與國籍一樣只給全國總量，避免把特定群體畫在地圖上。
網站顯示名稱依 config.STATUS_LABELS（「大陸地區人民」顯示為「中國大陸地區人民」）。
"""
from __future__ import annotations

import json
from pathlib import Path

from codes import COUNTIES
from config import RESIDENCY_NOTES, STATUS_LABELS
from privacy import assert_granularity, suppress

STATUSES = ["外國人", "大陸地區人民", "香港澳門居民", "無戶籍國民"]
DATASETS = [
    {"name": "外來人口在臺居留人數─按區域別、性別分", "agency": "內政部移民署",
     "url": "https://data.gov.tw/dataset/14372"},
    {"name": "村里戶數、單一年齡人口", "agency": "內政部戶政司",
     "url": "https://data.gov.tw/dataset/77132"},
]


def label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def _read_dir(d: Path) -> dict[str, dict]:
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(d.glob("*.json"))}


NAT_TOP = 8
NAT_DATASET = {"name": "外僑居留人數─按國籍別職業別分", "agency": "內政部移民署",
               "url": "https://data.gov.tw/dataset/13504"}


def nationality_view(nat: dict[str, dict], years: list[str]) -> dict[str, dict]:
    """每個網站年度配上「不晚於該年的最新一年」國籍統計：前幾大國籍＋其他、移工人數。只有全國。"""
    assert_granularity("foreign_by_nationality", "nation")
    out = {}
    have = sorted(nat)
    for y in years:
        usable = [n for n in have if n <= y]
        if not usable:
            continue
        r = nat[usable[-1]]
        ranked = sorted(r["by_nationality"].items(), key=lambda kv: (-kv[1], kv[0]))
        top = [[k, suppress(v)] for k, v in ranked if k not in ("其他", "無國籍")][:NAT_TOP]
        shown = {k for k, _ in top}
        rest = sum(v for k, v in r["by_nationality"].items() if k not in shown)
        out[y] = {"year": int(usable[-1]), "total": r["total"], "top": top + [["其他", suppress(rest)]],
                  "migrant_workers": suppress(r["by_occupation"].get("移工", 0))}
    return out


def build(res: dict[str, dict], pop: dict[str, dict], notes: dict[str, str] | None = None,
          nat: dict[str, dict] | None = None) -> dict:
    assert_granularity("foreign_residents", "county")
    assert_granularity("foreign_by_status", "nation")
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
        counties[y] = {cid: {"total": suppress(r["counties"][cid]["total"])} for cid in ids}
        national[y] = {"total": r["total"], "parts": {label(s): r["by_status"][s] for s in STATUSES},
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
    nationality = nationality_view(nat or {}, years)
    return {
        "source": "real",
        "datasets": DATASETS + ([NAT_DATASET] if nationality else []),
        "nationality": nationality,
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
    nd = root / "data" / "nationality"
    return build(_read_dir(rd), _read_dir(pd), RESIDENCY_NOTES, _read_dir(nd) if nd.is_dir() else None)


def from_demo(foreign: dict, counties: list[dict]) -> dict:
    """示意資料轉成同樣的結構，前端只需處理一種格式。"""
    ids = [c["id"] for c in counties]
    years = sorted(foreign, key=int)
    out_c, nat, pops = {}, {}, {}
    for y in years:
        ys = str(y)
        out_c[ys] = {cid: {"total": suppress(foreign[y][cid]["total"])} for cid in ids}
        nat[ys] = {"total": sum(foreign[y][cid]["total"] for cid in ids),
                   "parts": {label(s): sum(foreign[y][cid]["parts"][s] for cid in ids) for s in STATUSES},
                   "unknown": 0}
        pops[ys] = {c["id"]: c["pop"] for c in counties}
    return {"source": "demo", "datasets": [], "years": [int(y) for y in years],
            "first": f"{years[0]}", "last": f"{years[-1]}", "months": {str(y): 12 for y in years},
            "counties": out_c, "national": nat, "pop": pops, "monthly": [], "notes": {}, "nationality": {}}
