"""遷入遷出表（data/inout）與縣市間遷徙 OD（data/od）的交叉比對。

    python crosscheck.py            # 印出重疊期間各月、各縣市的差異

遷入遷出表沒有完整的縣市流向，但可以推算每個縣市的「跨縣市遷入／遷出」：
  跨縣市遷入 = 自六都 + 自臺灣省 + 自福建省 + 自他縣市 + 其他
             （= 遷入總數 − 自國外 − 本縣市他鄉鎮 − 初設戶籍 − 其他遷入登記）
OD 資料的各縣市欄加總也是跨縣市遷入。兩者在重疊期間（2023-08 起）應該一致；
一致的話，2018 到 2023-07 的淨遷徙就能放心用遷入遷出表補上。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FROM = ["ntp", "tp", "ty", "tc", "tn", "kh", "tw", "fu", "other_city", "other"]


def cross_in(c: dict) -> int:
    return sum(c.get(f"in_{k}", 0) for k in FROM)


def cross_out(c: dict) -> int:
    return sum(c.get(f"out_{k}", 0) for k in FROM)


def load(dirname: str) -> dict[str, dict]:
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "data" / dirname).glob("*.json"))}


def od_totals(od: dict) -> tuple[dict, dict]:
    ins: dict[str, int] = {}
    outs: dict[str, int] = {}
    for o, row in od.items():
        for d, v in row.items():
            outs[o] = outs.get(o, 0) + v
            ins[d] = ins.get(d, 0) + v
    return ins, outs


def compare() -> list[dict]:
    inout, od = load("inout"), load("od")
    rows = []
    for p in sorted(set(inout) & set(od)):
        ins, outs = od_totals(od[p]["od"])
        for c, v in inout[p]["counties"].items():
            rows.append({"period": p, "county": c,
                         "io_in": cross_in(v), "od_in": ins.get(c, 0),
                         "io_out": cross_out(v), "od_out": outs.get(c, 0)})
    return rows


def main() -> int:
    rows = compare()
    if not rows:
        print("沒有重疊期別可比對")
        return 1
    by_period: dict[str, list[dict]] = {}
    for r in rows:
        by_period.setdefault(r["period"], []).append(r)
    print("期別     | 遷入遷出表 跨縣市遷入 | OD 跨縣市 | 差異 | 縣市最大差異")
    worst = 0.0
    for p, rs in by_period.items():
        a, b = sum(r["io_in"] for r in rs), sum(r["od_in"] for r in rs)
        m = max(rs, key=lambda r: abs(r["io_in"] - r["od_in"]))
        diff = (a - b) / b if b else 0
        worst = max(worst, abs(diff))
        print(f"{p} | {a:>10,} | {b:>10,} | {diff:+.2%} | {m['county']} {m['io_in'] - m['od_in']:+,}")
    print(f"最大全國差異 {worst:.2%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
