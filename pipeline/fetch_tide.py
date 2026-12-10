"""電信信令人口（日夜潮汐）擷取：data.gov.tw 縣市資料集 → data/tide/YYYY-MM.json。

    python fetch_tide.py                # 依 SOURCES 抓取、驗證並寫入
    python fetch_tide.py --overwrite

資料是一個月內行動裝置最常出現位置的推估：夜間停留（19 時至隔日 7 時）、
日間活動（7 時至 19 時），以及特定區域旅次。不定期發布，目前開放資料只有 109 年 11 月。

版本：縣市資料集各有兩個 109 年 11 月的檔案，數字不同、順序也不一致。本專案採用
與內政部 110 年新聞稿一致的組合（臺北市平日日間 350.8 萬、夜間 279 萬，差 71.8 萬），
也就是鄉鎮資料集加總後能對上的那一組：鄉鎮夜間只有一個版本，對上縣市夜間版本 1；
鄉鎮旅次只有一個版本，對上縣市旅次版本 2。所用檔案寫死在 SOURCES，換檔需經 review。
每次抓取都把鄉鎮檔加總回縣市比對，對不上就停止。
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codes import BY_CODE  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "tide"
UA = {"User-Agent": "EbbFlowTide-pipeline/0.3 (+https://github.com/Galen-Chu/EbbFlowTide)"}
DL = "https://opdadm.moi.gov.tw/api/v1/no-auth/resource/api/dataset/{ds}/resource/{res}/download"

# 縣市資料集所用的檔案（data.gov.tw 160179、160180、160178）
SOURCES = {
    "night": DL.format(ds="C7C19026-93FC-4547-BFC7-D5F1B2D011D4", res="83B53BB1-BC5D-4997-BFDB-29922E23A1B1"),
    "day": DL.format(ds="CEDE9469-1707-4A48-87C6-50327228B680", res="AC28862A-D164-46AC-B055-9BA3B1BC04B1"),
    "trips": DL.format(ds="07CB9101-22C9-44FA-BF7B-DD854EEEB7BA", res="A26E5F8E-BB66-4BFC-9EC3-AAC8F70DDC8A"),
}
# 鄉鎮資料集（用來驗證縣市檔的版本；任一個檔案加總後對上即可）
TOWN_DATASETS = {"night": "162908", "day": "162907", "trips": "162909"}
PAGES = {"night": "https://data.gov.tw/dataset/160179", "day": "https://data.gov.tw/dataset/160180",
         "trips": "https://data.gov.tw/dataset/160178"}

FIELDS = {
    "night": {"night_work": "NIGHT_WORK", "night_weekend": "NIGHT_WEEKEND"},
    "day": {"day_work": "DAY_WORK", "day_weekend": "DAY_WEEKEND"},
    "trips": {f"trips_{t}_{w}": f"{t.upper()}_{w.upper()}"
              for w in ("work", "weekend") for t in ("morning", "midday", "afternoon", "evening")},
}
# 鄉鎮檔可能用中文欄名
TOWN_ALIASES = {"NIGHT_WORK": "平日夜間停留人數_統計", "NIGHT_WEEKEND": "假日夜間停留人數_統計",
                "MORNING_WORK": "平日早晨旅次_統計", "MIDDAY_WORK": "平日中午旅次_統計",
                "AFTERNOON_WORK": "平日午後旅次_統計", "EVENING_WORK": "平日晚上旅次_統計",
                "MORNING_WEEKEND": "假日早晨旅次_統計", "MIDDAY_WEEKEND": "假日中午旅次_統計",
                "AFTERNOON_WEEKEND": "假日午後旅次_統計", "EVENING_WEEKEND": "假日晚上旅次_統計"}
INFO = re.compile(r"^(\d{2,3})Y(\d{1,2})M$")
# 鄉鎮加總與縣市的相對差上限。實測同一版本最大差 0.043%（某縣市平日晚上旅次），
# 不同版本之間至少差 1.5%，所以 0.1% 足以分辨版本。
TOWN_TOLERANCE = 1e-3
TOTAL_TOLERANCE = 1e-4  # 全國平日夜間與日間總數的相對差上限


class TideError(ValueError):
    pass


def get(url: str) -> bytes:
    with urlopen(Request(url, headers=UA), timeout=90) as r:
        return r.read()


def parse_csv(text: str) -> tuple[list[str], list[list[str]]]:
    """回傳（欄名, 資料列）。第二列中文標題與空白列略過。"""
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    if not rows:
        raise TideError("空檔案")
    return [h.strip() for h in rows[0]], [r for r in rows[1:] if r and r[0].strip().isdigit()]


def col(head: list[str], name: str) -> int:
    for n in (name, TOWN_ALIASES.get(name, "")):
        if n in head:
            return head.index(n)
    raise TideError(f"找不到欄位 {name}：{head}")


def period_of(head: list[str], rows: list[list[str]]) -> str:
    j = next((i for i, h in enumerate(head) if h.startswith("INFO_TIME") or h.startswith("資料時間")), None)
    if j is None:
        raise TideError("找不到資料時間欄")
    vals = {r[j].strip() for r in rows}
    if len(vals) != 1:
        raise TideError(f"同一檔案有多個資料時間：{vals}")
    m = INFO.match(vals.pop())
    if not m:
        raise TideError("資料時間格式不符")
    return f"{int(m.group(1)) + 1911:04d}-{int(m.group(2)):02d}"


def county_table(kind: str, text: str) -> tuple[str, dict[str, dict[str, int]]]:
    head, rows = parse_csv(text)
    period = period_of(head, rows)
    out: dict[str, dict[str, int]] = {}
    for r in rows:
        code = r[0].strip().zfill(5)
        if code not in BY_CODE:
            raise TideError(f"未知的縣市代碼：{code}")
        rec = {}
        for key, name in FIELDS[kind].items():
            v = float(r[col(head, name)])
            if v < 0:
                raise TideError(f"{code} {name} 為負數")
            rec[key] = round(v)
        out[BY_CODE[code]] = rec
    if set(out) != set(BY_CODE.values()):
        raise TideError(f"{kind} 縣市不齊：缺 {sorted(set(BY_CODE.values()) - set(out))}")
    return period, out


def town_sums(kind: str, text: str) -> dict[str, dict[str, float]]:
    head, rows = parse_csv(text)
    sums: dict[str, dict[str, float]] = {}
    for r in rows:
        cid = BY_CODE.get(r[0].strip().zfill(5))
        if cid is None:
            raise TideError(f"鄉鎮檔有未知縣市代碼：{r[0]}")
        d = sums.setdefault(cid, {})
        for key, name in FIELDS[kind].items():
            try:
                d[key] = d.get(key, 0.0) + float(r[col(head, name)])
            except TideError:
                pass  # 鄉鎮檔不一定有所有欄位
    return sums


def town_table(kind: str, text: str) -> dict[str, dict]:
    """鄉鎮檔 → {8 碼鄉鎮代碼: {"county", "name", 各欄}}。"""
    head, rows = parse_csv(text)
    out = {}
    for r in rows:
        cid = BY_CODE.get(r[0].strip().zfill(5))
        code = r[2].strip().zfill(8)
        if cid is None or len(code) != 8 or not code.isdigit():
            raise TideError(f"鄉鎮代碼格式不符：{r[:4]}")
        rec = {"county": cid, "name": r[3].strip()}
        for key, name in FIELDS[kind].items():
            try:
                v = float(r[col(head, name)])
            except TideError:
                continue
            if v < 0:
                raise TideError(f"{code} {name} 為負數")
            rec[key] = round(v)
        out[code] = rec
    return out


def matches(county: dict[str, dict[str, int]], towns: dict[str, dict[str, float]]) -> bool:
    keys = {k for d in towns.values() for k in d}
    if not keys or set(towns) != set(county):
        return False
    return all(abs(towns[c][k] - county[c][k]) <= max(2, TOWN_TOLERANCE * county[c][k])
               for c in county for k in keys)


def town_texts(dataset: str) -> list[str]:
    meta = json.loads(get(f"https://data.gov.tw/api/v2/rest/dataset/{dataset}"))
    res = meta.get("result", meta)
    return [get(d["resourceDownloadUrl"]).decode("utf-8-sig") for d in res.get("distribution", [])
            if d.get("resourceDownloadUrl")]


def build(texts: dict[str, str], towns: dict[str, list[str]]) -> dict:
    """texts：縣市檔內容；towns：各類鄉鎮檔內容。驗證後回傳期別紀錄。"""
    counties: dict[str, dict] = {}
    town_out: dict[str, dict] = {}
    periods = set()
    for kind, text in texts.items():
        p, table = county_table(kind, text)
        periods.add(p)
        matched = [t for t in towns.get(kind, []) if matches(table, town_sums(kind, t))]
        if not matched:
            raise TideError(f"{kind}：縣市檔與鄉鎮檔加總對不上，可能換了版本")
        for cid, rec in table.items():
            counties.setdefault(cid, {}).update(rec)
        for code, rec in town_table(kind, matched[0]).items():  # 與縣市同版本的鄉鎮數字
            town_out.setdefault(code, {}).update(rec)
    keys = {k for f in FIELDS.values() for k in f}
    if any(set(t) - {"county", "name"} != keys for t in town_out.values()):
        raise TideError("各鄉鎮的欄位不齊，三類鄉鎮檔的鄉鎮清單可能不同")
    if len(periods) != 1:
        raise TideError(f"三個縣市檔的資料時間不同：{periods}")
    night = sum(c["night_work"] for c in counties.values())
    day = sum(c["day_work"] for c in counties.values())
    if abs(night - day) > TOTAL_TOLERANCE * night:
        raise TideError(f"全國平日夜間 {night} 與日間 {day} 差太多，可能混用了版本")
    return {"period": periods.pop(), "counties": counties, "towns": town_out}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    a = ap.parse_args(argv)
    texts = {k: get(u).decode("utf-8-sig") for k, u in SOURCES.items()}
    towns = {k: town_texts(ds) for k, ds in TOWN_DATASETS.items()}
    rec = build(texts, towns)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    meta = {"period": rec["period"], "source": "內政部統計處：全國各縣市、鄉鎮市區電信信令人口統計資料",
            "pages": PAGES, "urls": SOURCES, "town_datasets": TOWN_DATASETS,
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "unit": "人（一個月內行動裝置最常出現位置的推估）；旅次為人次"}
    for suffix, body in (("", {"counties": rec["counties"]}), ("-towns", {"towns": rec["towns"]})):
        path = a.out_dir / f"{rec['period']}{suffix}.json"
        if path.exists() and not a.overwrite:
            print(f"{path.name} 已存在，略過")
            continue
        path.write_text(json.dumps({**meta, **body}, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8")
        print(f"寫入 {path.name}")
    c = rec["counties"]["A"]
    print(f"臺北市平日日間 {c['day_work']:,}、夜間 {c['night_work']:,}，差 {c['day_work'] - c['night_work']:,}；"
          f"鄉鎮 {len(rec['towns'])} 個")
    return 0


if __name__ == "__main__":
    sys.exit(main())
