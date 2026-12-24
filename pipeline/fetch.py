"""真實資料擷取。需在可連到 ris.gov.tw / data.gov.tw 的電腦上執行。

用法：
    python fetch.py inout 11409          # 抓某月村里遷入遷出
    python fetch.py od path/to/od.csv    # 匯入手動下載的縣市間遷徙 CSV
原始檔一律存到 raw/，不做任何修改，方便日後重跑與稽核。
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

from config import SOURCES

RAW = Path(__file__).parent / "raw"
RAW.mkdir(exist_ok=True)
UA = {"User-Agent": "islandflow-pipeline/0.1 (research; contact: you@example.com)"}


def get_json(url: str, retries: int = 3) -> dict:
    for i in range(retries):
        try:
            with urlopen(Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == retries - 1:
                raise
            time.sleep(2 ** i)
            print(f"retry {url}: {e}", file=sys.stderr)
    raise RuntimeError("unreachable")


def fetch_inout(yyymm: str) -> Path:
    """戶政司 ODRP011：回傳分頁 JSON，逐頁抓完合併。"""
    base = SOURCES["ris_inout_village"].format(yyymm=yyymm)
    rows, page = [], 1
    while True:
        data = get_json(f"{base}?page={page}")
        rows += data.get("responseData", [])
        total = int(data.get("totalPage", 1) or 1)
        if page >= total:
            break
        page += 1
        time.sleep(0.5)  # 對政府伺服器客氣一點
    out = RAW / f"inout_{yyymm}.json"
    out.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(f"saved {len(rows)} rows -> {out}")
    return out


def import_od_csv(path: str) -> Path:
    """縣市間遷徙 CSV 欄位各期略有不同，這裡只做原樣保存 + 欄位檢查。"""
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("CSV 沒有資料")
    print("欄位：", list(rows[0].keys()))
    out = RAW / Path(path).name
    out.write_text(Path(path).read_text(encoding="utf-8-sig"), encoding="utf-8")
    return out


if __name__ == "__main__":
    cmd, arg = sys.argv[1], sys.argv[2]
    {"inout": fetch_inout, "od": import_od_csv}[cmd](arg)
