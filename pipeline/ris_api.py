"""戶政司開放資料 API（ris.gov.tw/rs-opendata）的共用擷取與探查。

    python ris_api.py probe ODRP011 10401 11505   # 印出各期回應結構、欄位與第一筆資料

API 以分頁回傳 JSON；此模組不假設欄位名稱，探查結果用來決定解析方式。
"""
from __future__ import annotations

import json
import sys
import time
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "https://www.ris.gov.tw/rs-opendata/api/v1/datastore/{code}/{yyymm}"
UA = {"User-Agent": "EbbFlowTide-pipeline/0.3 (+https://github.com/Galen-Chu/EbbFlowTide)"}
PAGE_PAUSE_SEC = 0.5


def get_json(url: str, retries: int = 3, timeout: int = 60) -> Any:
    for i in range(retries):
        try:
            with urlopen(Request(url, headers=UA), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except HTTPError as e:
            if e.code == 404 or i == retries - 1:
                raise
        except Exception:  # noqa: BLE001
            if i == retries - 1:
                raise
        time.sleep(2 ** (i + 1))
    raise RuntimeError("unreachable")


def records_of(doc: Any) -> list[dict]:
    """回應中第一個「元素為 dict 的 list」視為資料列。"""
    if isinstance(doc, list) and doc and isinstance(doc[0], dict):
        return doc
    if isinstance(doc, dict):
        for v in doc.values():
            found = records_of(v)
            if found:
                return found
    return []


def total_pages(doc: Any) -> int:
    if isinstance(doc, dict):
        for k in ("totalPage", "totalPages", "total_page"):
            if k in doc:
                return int(doc[k] or 1)
    return 1


def fetch_all(code: str, yyymm: str, log=print) -> list[dict]:
    """抓某資料集某期的所有分頁。"""
    url = BASE.format(code=code, yyymm=yyymm)
    first = get_json(f"{url}?page=1")
    rows = records_of(first)
    pages = total_pages(first)
    for p in range(2, pages + 1):
        time.sleep(PAGE_PAUSE_SEC)
        rows += records_of(get_json(f"{url}?page={p}"))
    log(f"{code}/{yyymm}: {pages} 頁，{len(rows)} 筆")
    return rows


def probe(code: str, periods: list[str]) -> None:
    for ym in periods:
        url = BASE.format(code=code, yyymm=ym)
        print(f"\n===== {code} {ym}  {url}")
        try:
            doc = get_json(f"{url}?page=1")
        except Exception as e:  # noqa: BLE001
            print(f"無法取得：{type(e).__name__}: {e}")
            continue
        meta = {k: v for k, v in doc.items() if not isinstance(v, list)} if isinstance(doc, dict) else {}
        rows = records_of(doc)
        print("回應欄位（不含資料列）：", json.dumps(meta, ensure_ascii=False))
        print("總頁數：", total_pages(doc), "；第 1 頁筆數：", len(rows))
        if rows:
            print("資料欄位（", len(rows[0]), "個）：", json.dumps(list(rows[0].keys()), ensure_ascii=False))
            for r in rows[:2]:
                print("範例：", json.dumps(r, ensure_ascii=False)[:1500])
        time.sleep(1)


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "probe":
        probe(sys.argv[2], sys.argv[3:])
    else:
        print(__doc__)
        sys.exit(2)
