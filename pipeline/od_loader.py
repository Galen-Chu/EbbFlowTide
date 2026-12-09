"""縣市間遷徙 OD 載入（data.gov.tw 資料集 168209）。

每月一個 CSV，欄位：統計年月,區域別代碼,區域別,村里名稱,性別,遷入地,人數
資料方向（以 115 年 5 月資料驗證）：
  - 「區域別代碼／村里名稱」＝遷出地（起點）
  - 「遷入地」＝遷入縣市（終點）
  - 同縣市內遷徙不在此資料（起點＝終點的格子全為 0）
已知格式差異：112 年 8 月檔案中金門、連江代碼少了開頭的 0（10 碼），由 codes.normalize_area_code 補回。

用法：
    python od_loader.py raw/od/*.csv    # 印出各月摘要與淨遷徙
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

from codes import NAME_OF, county_from_area_code, county_from_name, roc_yyymm_to_iso

HEADER = ["統計年月", "區域別代碼", "區域別", "村里名稱", "性別", "遷入地", "人數"]
# 115 年 11 月起改用英文欄位名稱，順序與意義不變
HEADER_EN = ["statistic_yyymm", "district_code", "site_id", "village", "sex", "move_in_place", "population"]
HEADERS = (HEADER, HEADER_EN)
SEXES = {"男", "女"}

OD = dict[str, dict[str, int]]


def read_month(path: str | Path) -> tuple[str, OD]:
    """讀一個月的 CSV，回傳 (西元年月, 縣市 OD)。格式不符一律拋出例外。"""
    od: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    period = None
    sexes_seen: set[str] = set()
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if header not in HEADERS:
            raise ValueError(f"{path}: 欄位與預期不同\n  預期 {HEADER} 或 {HEADER_EN}\n  實際 {header}")
        for lineno, row in enumerate(reader, start=2):
            if not row:
                continue
            if lineno == 2 and row in HEADERS and row != header:
                continue  # 雙標題：英文欄位名下一行再接中文欄位名（115 年 11 月起）
            ym, code, area, _village, sex, dest, count = row
            p = roc_yyymm_to_iso(ym)
            if period is None:
                period = p
            elif p != period:
                raise ValueError(f"{path}:{lineno}: 同一檔案出現兩個期別 {period} 與 {p}")
            if sex not in SEXES:
                raise ValueError(f"{path}:{lineno}: 未知性別 {sex!r}（整列：{row}）")
            sexes_seen.add(sex)
            n = int(count)
            if n < 0:
                raise ValueError(f"{path}:{lineno}: 人數為負 {n}")
            o, d = county_from_area_code(code), county_from_name(dest)
            if county_from_name(area[:3]) != o:
                raise ValueError(f"{path}:{lineno}: 代碼 {code} 與區域別 {area} 的縣市不一致")
            od[o][d] += n
    if period is None:
        raise ValueError(f"{path}: 沒有資料")
    if sexes_seen != SEXES:
        raise ValueError(f"{path}: 性別不完整，只有 {sexes_seen}")
    for c in od:
        if od[c].get(c, 0):
            raise ValueError(f"{path}: {NAME_OF[c]} 縣市內遷徙不為 0，資料定義可能已改變")
    return period, {o: {d: v for d, v in row.items() if d != o} for o, row in od.items()}


def add(a: OD, b: OD) -> OD:
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for m in (a, b):
        for o, row in m.items():
            for d, v in row.items():
                out[o][d] += v
    return {o: dict(r) for o, r in out.items()}


def by_year(months: dict[str, OD]) -> dict[int, tuple[OD, int]]:
    """月 OD → 年 OD，回傳 {年: (OD, 該年月數)}。月數不足 12 時由呼叫端決定是否公開。"""
    years: dict[int, tuple[OD, int]] = {}
    for period in sorted(months):
        y = int(period[:4])
        prev, n = years.get(y, ({}, 0))
        years[y] = (add(prev, months[period]), n + 1)
    return years


def net(od: OD) -> dict[str, int]:
    ins: dict[str, int] = defaultdict(int)
    outs: dict[str, int] = defaultdict(int)
    for o, row in od.items():
        for d, v in row.items():
            outs[o] += v
            ins[d] += v
    return {c: ins[c] - outs[c] for c in set(ins) | set(outs)}


def main(paths: list[str]) -> None:
    for p in sorted(paths):
        period, od = read_month(p)
        total = sum(sum(r.values()) for r in od.values())
        small = sum(1 for r in od.values() for v in r.values() if 0 < v < 10)
        print(f"{period}  跨縣市遷徙 {total:,} 人，1–9 人的格子 {small} 個")
        for c, v in sorted(net(od).items(), key=lambda x: x[1]):
            print(f"    {NAME_OF[c]} {v:+,}")


if __name__ == "__main__":
    main(sys.argv[1:])
