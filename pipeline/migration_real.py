"""組合網站的「國內遷徙」資料層。

資料來源（皆為內政部戶政司）：
  data/inout/  遷入遷出統計（2018-01 起）：各縣市跨縣市遷入、遷出總數，以及與六都相關的流向
  data/od/     縣市間遷徙（2023-08 起）：完整的縣市 × 縣市流向
  data/pop/    村里人口（2018-01 起）：人口基準，計算每千人淨遷徙
  data/vital/  村里出生、死亡（2018-01 起）：與遷入遷出相減，拆出人口增減的自然與社會部分

規則：
  - 縣市遷入、遷出、淨遷徙與每月總數一律取自遷入遷出統計，整條時間軸口徑一致
    （與縣市間遷徙在重疊期間交叉比對一致，見 crosscheck.py）。
  - 流線：某年每個月都有縣市間遷徙資料時，用完整流向（scope="full"）；
    否則用遷入遷出統計中與六都相關的流向（scope="municipal"），整年同一口徑。

輸出結構（flows.json 的 migration）：
  source / datasets / years / first / last
  months    {年: 該年有幾個月}
  scope     {年: "full" | "municipal"}
  od        {年: {起點: {終點: 人次或 null}}}，已套小格抑制與次級抑制；未知的流向不輸出
  ins/outs  {年: {縣市: 跨縣市遷入／遷出人次}}
  pop       {年: {縣市: 當年各月人口平均}}
  monthly   [[YYYY-MM, 全國跨縣市遷徙人次], ...]
  notes     {年: 說明文字}
  change    {年: {縣市: [出生, 死亡, 社會增加]}}，只收出生死亡與遷入遷出整年都有的年份；
            社會增加＝所有遷入－所有遷出（含國外、初設戶籍、縣市內跨鄉鎮，後者在縣市內相抵）
  births    [[YYYY-MM, 全國出生數], ...]
  changeGaps {年: [缺出生死亡的月份]}，該年不拆組成（例如 2022-03 官方 API 查無資料）
  towns     {年: {8 碼代碼: [遷入, 遷出, 平均人口, 出生, 死亡]}}（出生死亡整年都有時才有後兩項）
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from codes import COUNTIES, TOWN_MERGE
from config import MIGRATION_NOTES
from crosscheck import FROM, cross_in, cross_out
from od_loader import by_year
from privacy import assert_granularity, protect_od, suppress

IDS = [cid for _, cid, _ in COUNTIES]
MUNI = {"ntp": "F", "tp": "A", "ty": "H", "tc": "B", "tn": "D", "kh": "E"}  # 欄位代號 → 縣市
DATASETS = [
    {"name": "現住人口遷入、遷出登記統計", "agency": "內政部戶政司", "url": "https://data.gov.tw/dataset/77144"},
    {"name": "各直轄市、縣(市)間遷徙人口數按性別分", "agency": "內政部戶政司", "url": "https://data.gov.tw/dataset/168209"},
    {"name": "村里戶數、單一年齡人口", "agency": "內政部戶政司", "url": "https://data.gov.tw/dataset/77132"},
]
VITAL_DATASETS = [
    {"name": "各村(里)戶籍人口統計月報表", "agency": "內政部戶政司", "url": "https://data.gov.tw/dataset/77140"},
    {"name": "各村(里)人口統計月報表(含同婚)", "agency": "內政部戶政司", "url": "https://data.gov.tw/dataset/131138"},
]
assert set(FROM) >= set(MUNI)


def _load_dir(d: Path) -> dict[str, dict]:
    out = {}
    for f in sorted(d.glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec["period"] != f.stem:
            raise ValueError(f"{f}: 期別 {rec['period']} 與檔名不符")
        out[f.stem] = rec
    return out


def town_years(inout_t: dict[str, dict], pop_t: dict[str, dict], years: list[str],
               vital_t: dict[str, dict] | None = None) -> dict[str, dict]:
    """鄉鎮市區年度數字：{年: {8 碼代碼: [遷入, 遷出, 平均人口]}}；
    該年每個月都有出生死亡資料時，再加上 [出生, 死亡]（小於 10 不公開）。

    遷入、遷出為當年各月 in_total、out_total 的加總（含跨縣市、縣市內跨鄉鎮、國外與初設戶籍），
    小於 10 的不公開；人口為當年各月人口的平均。只用鄉鎮遷入遷出與人口都有的月份。
    舊代碼依 TOWN_MERGE 併回現行行政區（兩半之間的遷徙會同時算進遷入與遷出，淨遷入不受影響）。
    """
    assert_granularity("domestic_migration", "town")
    out = {}
    for y in years:
        months = [m for m in sorted(inout_t) if m.startswith(y) and m in pop_t]
        if not months:
            continue
        ins, outs, pops = defaultdict(int), defaultdict(int), defaultdict(list)
        for m in months:
            for code, t in inout_t[m]["towns"].items():
                code = TOWN_MERGE.get(code, code)
                ins[code] += t.get("in_total", 0)
                outs[code] += t.get("out_total", 0)
            month_pop: dict[str, int] = defaultdict(int)
            for code, t in pop_t[m]["towns"].items():
                month_pop[TOWN_MERGE.get(code, code)] += t["people_total"]
            for code, v in month_pop.items():
                pops[code].append(v)
        vit = vital_t if vital_t and all(m in vital_t for m in months) else None
        births, deaths = defaultdict(int), defaultdict(int)
        for m in months if vit else []:
            for code, t in vit[m]["towns"].items():
                code = TOWN_MERGE.get(code, code)
                births[code] += t.get("birth_total", 0)
                deaths[code] += t.get("death_total", 0)
        out[y] = {code: [suppress(ins[code]), suppress(outs[code]), round(sum(p) / len(p))]
                  + ([suppress(births[code]), suppress(deaths[code])] if vit else [])
                  for code, p in sorted(pops.items()) if code in ins}
    return out


def municipal_flows(month: dict[str, dict[str, int]]) -> dict[str, dict[str, int]]:
    """由某月各縣市的遷入遷出欄位，還原「至少一端是六都」的流向。

    縣市 c 的 in_tp ＝ 臺北市 → c；c 的 out_tp ＝ c → 臺北市。六都本身的同市欄位為 0（市內遷徙另計）。
    兩端都是六都的流向（如新北→臺北）同時出現在遷入端與遷出端，只取遷入端。
    """
    munis = set(MUNI.values())
    od: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for c, f in month.items():
        for key, m in MUNI.items():
            if m == c:
                continue
            od[m][c] += f.get(f"in_{key}", 0)
            if c not in munis:  # 兩端都是六都時，只從遷入端計算，避免同一流向算兩次
                od[c][m] += f.get(f"out_{key}", 0)
    return {o: dict(r) for o, r in od.items()}


def municipal_pairs() -> set[tuple[str, str]]:
    munis = set(MUNI.values())
    return {(o, d) for o in IDS for d in IDS if o != d and (o in munis or d in munis)}


def _sum_od(months: list[dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for m in months:
        for o, r in m.items():
            for d, v in r.items():
                out[o][d] += v
    return {o: dict(r) for o, r in out.items()}


def build(inout: dict[str, dict], od: dict[str, dict], pop: dict[str, dict],
          notes: dict[str, str] | None = None, vital: dict[str, dict] | None = None) -> dict:
    if not inout:
        raise ValueError("沒有遷入遷出統計資料")
    years = sorted({int(p[:4]) for p in inout})
    out = {"source": "real", "datasets": DATASETS, "years": years,
           "first": min(inout), "last": max(inout),
           "months": {}, "scope": {}, "od": {}, "ins": {}, "outs": {}, "pop": {},
           "monthly": [], "notes": {}, "change": {}, "births": []}
    vital = vital or {}
    if vital:
        out["datasets"] = DATASETS + VITAL_DATASETS
    for p in sorted(vital):
        out["births"].append([p, sum(c.get("birth_total", 0) for c in vital[p]["counties"].values())])
    for p in sorted(inout):
        out["monthly"].append([p, sum(cross_in(c) for c in inout[p]["counties"].values())])

    od_years = {y: n for y, (_od, n) in by_year({p: r["od"] for p, r in od.items()}).items()}
    for y in years:
        key = str(y)
        months = [p for p in inout if p.startswith(f"{y}-")]
        out["months"][key] = len(months)
        ins, outs = defaultdict(int), defaultdict(int)
        for p in months:
            for c, f in inout[p]["counties"].items():
                ins[c] += cross_in(f)
                outs[c] += cross_out(f)
        out["ins"][key] = {c: ins[c] for c in IDS}
        out["outs"][key] = {c: outs[c] for c in IDS}

        full = od_years.get(y) == len(months) and all(p in od for p in months)
        if full:
            out["scope"][key] = "full"
            out["od"][key] = protect_od(_sum_od([od[p]["od"] for p in months]), IDS)
        else:
            out["scope"][key] = "municipal"
            raw = _sum_od([municipal_flows(inout[p]["counties"]) for p in months])
            out["od"][key] = protect_od(raw, IDS, known=municipal_pairs())

        pm = [p for p in months if p in pop]
        if pm:
            out["pop"][key] = {c: round(sum(pop[p]["counties"][c]["people_total"] for p in pm) / len(pm)) for c in IDS}
        gaps = [p for p in months if p not in vital]
        if vital and gaps and len(gaps) < len(months):  # 部分月份沒有出生死亡：不拆組成，網站說明原因
            out.setdefault("changeGaps", {})[key] = gaps
        if months and not gaps:
            ch = {c: [0, 0, 0] for c in IDS}
            for p in months:
                for c in IDS:
                    v, f = vital[p]["counties"][c], inout[p]["counties"][c]
                    ch[c][0] += v.get("birth_total", 0)
                    ch[c][1] += v.get("death_total", 0)
                    ch[c][2] += f.get("in_total", 0) - f.get("out_total", 0)
            out["change"][key] = {c: [suppress(b), suppress(d), s] for c, (b, d, s) in ch.items()}
        if notes and key in notes:
            out["notes"][key] = notes[key]
    return out


def load(root: Path) -> dict | None:
    """root 為 repo 根目錄。沒有遷入遷出資料時回傳 None。"""
    inout = _load_dir(root / "data" / "inout") if (root / "data" / "inout").exists() else {}
    if not inout:
        return None
    od = _load_dir(root / "data" / "od") if (root / "data" / "od").exists() else {}
    pop = _load_dir(root / "data" / "pop") if (root / "data" / "pop").exists() else {}
    vital = _load_dir(root / "data" / "vital") if (root / "data" / "vital").exists() else {}
    out = build(inout, od, pop, MIGRATION_NOTES, vital)
    it, pt, vt = root / "data" / "inout-towns", root / "data" / "pop-towns", root / "data" / "vital-towns"
    if it.is_dir() and pt.is_dir():
        out["towns"] = town_years(_load_dir(it), _load_dir(pt), [str(y) for y in out["years"]],
                                  _load_dir(vt) if vt.is_dir() else None)
    return out


def from_demo(demo_od: dict[int, dict[str, dict[str, int]]]) -> dict:
    """示意資料的遷徙層（沒有真實資料時使用），結構與真實資料相同。"""
    out = {"source": "demo", "years": sorted(demo_od), "months": {}, "scope": {}, "od": {},
           "ins": {}, "outs": {}, "pop": {}, "monthly": [], "notes": {}, "towns": {}, "change": {}, "births": []}
    for y, od in demo_od.items():
        key = str(y)
        out["months"][key] = 12
        out["scope"][key] = "full"
        out["od"][key] = protect_od(od, IDS)
        ins, outs = defaultdict(int), defaultdict(int)
        for o, r in od.items():
            for d, v in r.items():
                outs[o] += v
                ins[d] += v
        out["ins"][key] = {c: ins[c] for c in IDS}
        out["outs"][key] = {c: outs[c] for c in IDS}
    return out
