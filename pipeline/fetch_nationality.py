"""外僑居留人數（按國籍別、職業別分）擷取：內政部統計查詢網 → data/nationality/YYYY.json。

    python fetch_nationality.py                  # 最近 2 個年度中缺少的
    python fetch_nationality.py --start 107 --end 114

年資料（年底），只有全國，對象是持外國護照的外僑（不含中國大陸地區、港澳人民）。
回應 JSON 的 col 為國籍（第一欄為總計），row 為 [年, "性別/職業"]，orgdata[欄][列]。
本專案只公開全國數字：依國籍的總數，以及依職業的總數（例如移工）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moi_stat  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "nationality"
FIRST_YEAR = 85
TOTAL = "總計"
SEX_TOTAL = "性別總計"
OCC_TOTAL = "職業別總計"
YEAR_ROW = re.compile(r"^\s*(\d{2,3})年\s*$")


class NationalityError(ValueError):
    pass


def parse(doc: dict) -> dict[str, dict]:
    """回應 JSON → {民國年: {"total", "by_nationality", "by_occupation"}}。"""
    cols, rows, data = doc.get("col"), doc.get("row"), doc.get("orgdata")
    if not (cols and rows and data) or len(cols) != len(data):
        raise NationalityError("回應缺少 col、row 或 orgdata，或欄數不一致")
    names = [c[0] for c in cols]
    if names[0] != TOTAL:
        raise NationalityError(f"第一欄應為總計，實際為 {names[0]!r}")
    out: dict[str, dict] = {}
    for ri, (ylabel, key) in enumerate((r[0], r[1]) for r in rows):
        m = YEAR_ROW.match(ylabel)
        if not m:
            continue
        year = f"{int(m.group(1)):03d}"
        sex, _, occ = key.partition("/")
        rec = out.setdefault(year, {"total": None, "by_nationality": {}, "by_occupation": {}, "_sex": {}})
        vals = [data[ci][ri] for ci in range(len(cols))]
        if any(not isinstance(v, int) or v < 0 for v in vals):
            raise NationalityError(f"{year} {key} 有非負整數以外的值")
        if occ == OCC_TOTAL:
            rec["_sex"][sex] = vals[0]
        if sex != SEX_TOTAL:
            continue
        if occ == OCC_TOTAL:
            rec["total"] = vals[0]
            rec["by_nationality"] = dict(zip(names[1:], vals[1:]))
        else:
            rec["by_occupation"][occ] = vals[0]
    for year, rec in out.items():
        validate(year, rec)
        sexes = rec.pop("_sex")
        if len(sexes) == 3 and sexes[SEX_TOTAL] != sum(v for k, v in sexes.items() if k != SEX_TOTAL):
            raise NationalityError(f"{year} 男女加總 ≠ 性別總計")
    return out


def validate(year: str, rec: dict) -> None:
    if not rec["total"]:
        raise NationalityError(f"{year} 沒有總計或總計為 0")
    if sum(rec["by_nationality"].values()) != rec["total"]:
        raise NationalityError(f"{year} 各國籍加總 ≠ 總計")
    if not rec["by_occupation"] or sum(rec["by_occupation"].values()) != rec["total"]:
        raise NationalityError(f"{year} 各職業加總 ≠ 總計")


def fetch(start: str, end: str, get=None) -> tuple[dict, str]:
    url = moi_stat.query_url(moi_stat.NATIONALITY, f"{start}00", f"{end}00")
    get = get or (lambda u: json.loads(moi_stat.get_bytes(u)[0].decode("utf-8-sig")))
    return parse(get(url)), url


def run(start: str, end: str, out_dir: Path, overwrite: bool = False, get=None) -> list[str]:
    years = [f"{y:03d}" for y in range(int(start), int(end) + 1)]
    todo = [y for y in years if overwrite or not (out_dir / f"{int(y) + 1911}.json").exists()]
    if not todo:
        return []
    recs, url = fetch(todo[0], todo[-1], get)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for y in todo:
        if y not in recs:
            continue  # 尚未發布
        iso = str(int(y) + 1911)
        doc = {"year": iso, "dataset": "c0930103",
               "source": "內政部統計查詢網：外僑居留人數─按國籍別職業別分",
               "url": url, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "unit": "年底外僑居留人數（持外國護照者）", **recs[y]}
        (out_dir / f"{iso}.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        written.append(iso)
    return written


def summary(out_dir: Path, written: list[str]) -> str:
    lines = ["| 年 | 外僑居留 | 前五大國籍 | 移工 |", "| --- | ---: | --- | ---: |"]
    for iso in written:
        r = json.loads((out_dir / f"{iso}.json").read_text(encoding="utf-8"))
        top = sorted(r["by_nationality"].items(), key=lambda kv: -kv[1])[:5]
        lines.append(f"| {iso} | {r['total']:,} | " + "、".join(f"{k} {v:,}" for k, v in top)
                     + f" | {r['by_occupation'].get('移工', 0):,} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    this = date.today().year - 1911
    ap.add_argument("--start", default=str(this - 2), help="民國年")
    ap.add_argument("--end", default=str(this - 1), help="民國年")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--summary", type=Path)
    a = ap.parse_args(argv)
    if int(a.start) < FIRST_YEAR:
        ap.error(f"資料自民國 {FIRST_YEAR} 年起")
    written = run(a.start, a.end, a.out_dir, a.overwrite)
    print(f"寫入 {len(written)} 年：{', '.join(written)}" if written else "沒有新的年度")
    text = summary(a.out_dir, written) if written else ""
    if a.summary:
        with a.summary.open("a", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
