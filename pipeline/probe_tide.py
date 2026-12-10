"""探查電信信令人口資料集（data.gov.tw）：列出各資料集的下載網址，下載並印出欄位與開頭幾列。

    python probe_tide.py 160179 160180 160178 162908
"""
from __future__ import annotations

import json
import sys
from urllib.request import Request, urlopen

UA = {"User-Agent": "EbbFlowTide-pipeline/0.3 (+https://github.com/Galen-Chu/EbbFlowTide)"}


def get(url: str) -> bytes:
    with urlopen(Request(url, headers=UA), timeout=90) as r:
        return r.read()


def main(ids: list[str]) -> None:
    for i in ids:
        print(f"===== dataset {i}")
        try:
            meta = json.loads(get(f"https://data.gov.tw/api/v2/rest/dataset/{i}"))
        except Exception as e:  # noqa: BLE001
            print("API 失敗", repr(e))
            continue
        res = meta.get("result", meta)
        print("title:", res.get("title"))
        for d in res.get("distribution", []):
            url = d.get("resourceDownloadUrl") or d.get("downloadURL")
            print("resource:", d.get("resourceDescription"), d.get("resourceFormat"), url,
                  d.get("resourceModifiedDate"))
            if not url:
                continue
            try:
                body = get(url)
            except Exception as e:  # noqa: BLE001
                print("  下載失敗", repr(e))
                continue
            text = body.decode("utf-8-sig", "replace")
            lines = text.splitlines()
            print(f"  bytes={len(body)} lines={len(lines)}")
            for ln in lines[:6]:
                print("  |", ln[:300])
            infos = sorted({ln.split(",")[-1] for ln in lines[1:] if ln})
            print("  last-column values:", infos[:10])
            # 各數值欄的全國加總（跳過第二列中文標題），用來判斷不同版本如何配對
            import csv, io
            rows = list(csv.reader(io.StringIO(text)))
            head, data = rows[0], [r for r in rows[1:] if r and r[0][:1].isdigit()]
            sums = {}
            for j, h in enumerate(head):
                try:
                    sums[h] = round(sum(float(r[j]) for r in data))
                except ValueError:
                    pass
            print("  rows:", len(data), "sums:", {k: v for k, v in sums.items() if not k.endswith("ID") and "代碼" not in k})


if __name__ == "__main__":
    main(sys.argv[1:])
