"""外來人口在臺居留人數（按區域別、性別分）擷取：內政部統計查詢網 → data/residency/YYYY-MM.json。

    python fetch_residency.py                       # 最近 6 個月中缺少的期別
    python fetch_residency.py --start 10701 --end 11509
    python fetch_residency.py --start 10701 --end 11509 --overwrite

資料是「每月底持有效居留證在臺人數」（存量，不是流量）。一次查詢可取多個月，
回應 JSON 的 col 為 [身分別, 區域, 性別]，row 為統計期，orgdata[欄][列] 為數值。
年列（如「114年」）是年底存量，與 12 月相同，這裡只取月列。

區域欄含改制前的名稱（臺北縣、桃園縣、99 年改制前的臺中市等）。實測 101 到 103 年
「桃園縣(103年改制前)」與「桃園市」兩欄數字完全相同（已回溯到現行縣市），所以不能相加：
一律以現行名稱欄為準，只有現行名稱欄為 0 時才改用改制前欄位的最大值。
總數驗證會擋下任何重複或遺漏。「未詳」不屬於任何縣市，另外記錄，用來驗證總數。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codes import COUNTIES, county_from_name, roc_yyymm_to_iso  # noqa: E402
from config import RESIDENCY_ERRATA  # noqa: E402
from fetch_od import recent_periods, roc_periods  # noqa: E402
import moi_stat  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "residency"
FIRST_PERIOD = "10101"

TOTAL = "總計"
STATUSES = ["外國人", "大陸地區人民", "香港澳門居民", "無戶籍國民"]
AREA_TOTAL = "區域別總計"
UNKNOWN = "未詳"
SEX_TOTAL = "性別總計"
ALIASES = {"臺北縣": "新北市"}
MONTH_ROW = re.compile(r"^\s*(\d{2,3})年\s*(\d{1,2})月\s*$")


class ResidencyError(ValueError):
    pass


def is_current_name(area: str) -> bool:
    return "改制前" not in area and area not in ALIASES and area not in {"臺中縣", "臺南縣", "高雄縣", "桃園縣"}


def area_to_county(area: str) -> str:
    """區域欄名稱 → 地圖縣市代碼；改制前名稱對應到現行縣市。"""
    name = re.sub(r"\(.*?改制前\)", "", area).strip()
    name = ALIASES.get(name, name)
    if name == "臺中縣":
        name = "臺中市"
    elif name == "臺南縣":
        name = "臺南市"
    elif name == "高雄縣":
        name = "高雄市"
    elif name == "桃園縣":
        name = "桃園市"
    return county_from_name(name)


def parse(doc: dict, errata: dict[str, dict] | None = None) -> dict[str, dict]:
    """回應 JSON → {民國年月: {"total", "unknown", "by_status", "counties"}}。"""
    cols, rows, data = doc.get("col"), doc.get("row"), doc.get("orgdata")
    if not (cols and rows and data) or len(cols) != len(data):
        raise ResidencyError("回應缺少 col、row 或 orgdata，或欄數不一致")
    months: dict[int, str] = {}
    for i, r in enumerate(rows):
        m = MONTH_ROW.match(r[0])
        if m:
            months[i] = f"{int(m.group(1)):03d}{int(m.group(2)):02d}"
    if not months:
        return {}  # 查詢範圍內的月份都還沒發布

    ids = [c[1] for c in COUNTIES]
    out = {}
    for ri, period in months.items():
        rec = {"total": None, "unknown": {}, "by_status": {},
               "counties": {cid: {"total": 0, "parts": {s: 0 for s in STATUSES}} for cid in ids}}
        seen_counties: set[str] = set()
        variants: dict[tuple[str, str], list[tuple[bool, int]]] = {}
        for ci, (status, area, sex) in enumerate(cols):
            if sex != SEX_TOTAL:
                continue
            v = data[ci][ri]
            if not isinstance(v, int) or v < 0:
                raise ResidencyError(f"{period} {status}/{area} 不是非負整數：{v!r}")
            if status != TOTAL and status not in STATUSES:
                raise ResidencyError(f"未知的身分別：{status}")
            if area == AREA_TOTAL:
                if status == TOTAL:
                    rec["total"] = v
                else:
                    rec["by_status"][status] = v
            elif area == UNKNOWN:
                rec["unknown"][status] = v
            else:
                try:
                    cid = area_to_county(area)
                except (KeyError, ValueError) as e:
                    raise ResidencyError(f"無法對照的區域：{area}") from e
                seen_counties.add(cid)
                variants.setdefault((cid, status), []).append((is_current_name(area), v))
        for (cid, status), vs in variants.items():
            current = [v for cur, v in vs if cur]
            old = [v for cur, v in vs if not cur]
            v = current[0] if current and current[0] > 0 else max(old, default=0)
            c = rec["counties"][cid]
            if status == TOTAL:
                c["total"] = v
            else:
                c["parts"][status] = v
        if missing := set(ids) - seen_counties:
            raise ResidencyError(f"{period} 缺少縣市欄：{sorted(missing)}")
        validate(period, rec, (RESIDENCY_ERRATA if errata is None else errata).get(period))
        out[period] = rec
    return out


def implied(rec: dict, cid: str) -> dict:
    """由全國數字減去其他縣市與未詳，推得某縣市「應有」的總數與身分別人數。"""
    others = [c for k, c in rec["counties"].items() if k != cid]
    total = rec["total"] - sum(c["total"] for c in others) - rec["unknown"].get(TOTAL, 0)
    parts = {s: rec["by_status"][s] - sum(c["parts"][s] for c in others) - rec["unknown"].get(s, 0)
             for s in STATUSES}
    return {"total": total, "parts": parts}


def validate(period: str, rec: dict, erratum: dict | None = None) -> None:
    """總數必須能互相對上：縣市加總＋未詳＝全國；各縣市身分別加總＝該縣市總數。

    erratum：已知官方某縣市數字有誤的期別。確認差額只在該縣市（以全國數字推得的值
    為正且身分別加總一致）後，照官方原值保留，另記 issues。
    """
    if rec["total"] is None or set(rec["by_status"]) != set(STATUSES):
        raise ResidencyError(f"{period} 缺少全國總計或身分別總計")
    if erratum:
        cid = erratum["county"]
        imp = implied(rec, cid)
        if imp["total"] <= 0 or any(v < 0 for v in imp["parts"].values()) \
                or sum(imp["parts"].values()) != imp["total"]:
            raise ResidencyError(f"{period} 勘誤所列的 {cid} 無法解釋差額")
        if imp == {"total": rec["counties"][cid]["total"], "parts": rec["counties"][cid]["parts"]}:
            raise ResidencyError(f"{period} 已無差額，請從 RESIDENCY_ERRATA 移除")
        rec["issues"] = [{"county": cid, "official": rec["counties"][cid], "implied": imp,
                          "note": erratum["note"]}]
        return
    unknown_total = rec["unknown"].get(TOTAL, 0)
    county_sum = sum(c["total"] for c in rec["counties"].values())
    if county_sum + unknown_total != rec["total"]:
        raise ResidencyError(f"{period} 縣市加總 {county_sum} + 未詳 {unknown_total} ≠ 全國 {rec['total']}")
    if sum(rec["by_status"].values()) != rec["total"]:
        raise ResidencyError(f"{period} 身分別加總 ≠ 全國總計")
    for cid, c in rec["counties"].items():
        if sum(c["parts"].values()) != c["total"]:
            raise ResidencyError(f"{period} {cid} 身分別加總 ≠ 縣市總數")
    for s in STATUSES:
        col = sum(c["parts"][s] for c in rec["counties"].values()) + rec["unknown"].get(s, 0)
        if col != rec["by_status"][s]:
            raise ResidencyError(f"{period} {s} 各縣市加總 ≠ 全國")
    if rec["total"] == 0:
        raise ResidencyError(f"{period} 全國總數為 0，可能尚未發布")


def fetch_range(ym: str, ymt: str, get=None) -> tuple[dict, str]:
    url = moi_stat.query_url(moi_stat.RESIDENCY, ym, ymt, outmode="8")
    get = get or (lambda u: json.loads(moi_stat.get_bytes(u)[0].decode("utf-8-sig")))
    return parse(get(url)), url


def write_period(out_dir: Path, period: str, rec: dict, url: str) -> Path:
    path = out_dir / f"{roc_yyymm_to_iso(period)}.json"
    doc = {"period": roc_yyymm_to_iso(period), "dataset": "c0930105",
           "source": "內政部統計查詢網：外來人口在臺居留人數─按區域別、性別分",
           "url": url, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "unit": "每月底持有效居留證在臺人數", **rec}
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return path


def run(periods: list[str], out_dir: Path, overwrite: bool = False, get=None) -> list[str]:
    """抓指定期別（按年分批查詢），全部驗證通過才寫入；回傳寫入的西元期別。未發布的期別略過。"""
    todo = [p for p in periods if overwrite or not (out_dir / f"{roc_yyymm_to_iso(p)}.json").exists()]
    if not todo:
        return []
    fetched: dict[str, tuple[dict, str]] = {}
    by_year: dict[str, list[str]] = {}
    for p in todo:
        by_year.setdefault(p[:3], []).append(p)
    for ps in by_year.values():
        recs, url = fetch_range(min(ps), max(ps), get)
        for p in ps:
            if p in recs:
                fetched[p] = (recs[p], url)
    out_dir.mkdir(parents=True, exist_ok=True)
    return [write_period(out_dir, p, *fetched[p]).stem for p in sorted(fetched)]


def summary(out_dir: Path, written: list[str]) -> str:
    lines = ["| 期別 | 全國 | 外國人 | 中國大陸地區人民 | 香港澳門居民 | 無戶籍國民 | 未詳 |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for iso in written:
        r = json.loads((out_dir / f"{iso}.json").read_text(encoding="utf-8"))
        b = r["by_status"]
        lines.append(f"| {iso} | {r['total']:,} | " + " | ".join(f"{b[s]:,}" for s in STATUSES)
                     + f" | {r['unknown'].get(TOTAL, 0):,} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start")
    ap.add_argument("--end")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--summary", type=Path)
    a = ap.parse_args(argv)
    if a.start and a.start < FIRST_PERIOD:
        ap.error(f"資料自 {FIRST_PERIOD} 起")
    periods = roc_periods(a.start, a.end or a.start) if a.start else recent_periods(date.today(), months=6)
    written = run(periods, a.out_dir, a.overwrite)
    print(f"寫入 {len(written)} 期：{written[0]} 至 {written[-1]}" if written else "沒有新的期別")
    text = summary(a.out_dir, written) if written else "沒有新的期別\n"
    if a.summary:
        a.summary.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
