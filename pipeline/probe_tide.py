"""探查電信信令人口資料集（data.gov.tw）：列出各資料集的下載網址與欄位，
並把鄉鎮資料加總到縣市，比對縣市資料集的各個版本，判斷哪些檔案屬於同一版本。

    python probe_tide.py
"""
from __future__ import annotations

import csv
import io
import json
from urllib.request import Request, urlopen

UA = {"User-Agent": "EbbFlowTide-pipeline/0.3 (+https://github.com/Galen-Chu/EbbFlowTide)"}
COUNTY = {"night": "160179", "day": "160180", "trips": "160178"}
TOWN_CANDIDATES = ["162907", "162908", "162909"]


def get(url: str) -> bytes:
    with urlopen(Request(url, headers=UA), timeout=90) as r:
        return r.read()


def resources(ds: str) -> tuple[str, list[str]]:
    meta = json.loads(get(f"https://data.gov.tw/api/v2/rest/dataset/{ds}"))
    res = meta.get("result", meta)
    return res.get("title", ""), [d.get("resourceDownloadUrl") for d in res.get("distribution", [])]


def table(url: str) -> tuple[list[str], list[list[str]]]:
    rows = list(csv.reader(io.StringIO(get(url).decode("utf-8-sig"))))
    return rows[0], [r for r in rows[1:] if r and r[0][:1].isdigit()]


def by_county(head, data, col) -> dict[str, float]:
    out: dict[str, float] = {}
    for r in data:
        out[r[0]] = out.get(r[0], 0) + float(r[col])
    return out


def main() -> None:
    county = {}
    for kind, ds in COUNTY.items():
        title, urls = resources(ds)
        county[kind] = [table(u) for u in urls]
        print(kind, ds, title, "versions:", len(urls), [u.split("/resource/")[1][:8] for u in urls])
    for ds in TOWN_CANDIDATES:
        try:
            title, urls = resources(ds)
        except Exception as e:  # noqa: BLE001
            print(ds, "失敗", repr(e))
            continue
        print("=====", ds, title, len(urls))
        if "電信信令" not in title:
            continue
        for u in urls:
            head, data = table(u)
            print("  head:", head[:9], "rows:", len(data))
            agg = {j: by_county(head, data, j) for j in range(4, len(head) - 1)}
            for j, a in agg.items():
                best = []
                for kind, versions in county.items():
                    for vi, (chead, cdata) in enumerate(versions):
                        cmap = {r[0]: r for r in cdata}
                        for k in range(2, len(chead) - 1):
                            rel = max(abs(a[c] - float(cmap[c][k])) / max(float(cmap[c][k]), 1)
                                      for c in a if c in cmap)
                            best.append((rel, f"{kind} 版本{vi + 1} {chead[k]}"))
                best.sort()
                print(f"    {head[j]}: 最接近 {best[0][1]}（最大相對差 {best[0][0]:.5%}），其次 {best[1][1]}（{best[1][0]:.5%}）")


if __name__ == "__main__":
    main()
