"""檢查 site/index.html 裡外部 <script> 的 integrity 是否與 CDN 上的實際檔案一致。

    python tools/check_sri.py                     # 需要能連到 CDN（CI 上執行）
    python tools/check_sri.py --local DIR         # 連不到 CDN 時改比對 npm 套件（DIR 內含 d3/、topojson/）

cdnjs 的 d3 7.9.0、topojson 3.0.2 與 npm 套件 dist/ 內的檔案逐位元組相同，所以離線時比對 npm 副本也能抓到 integrity 寫錯；
但只有 CI 的線上比對能確認 CDN 本身沒被換掉。

每個外部 script 都必須有 integrity；下載後計算 sha384，與屬性比對，不一致就失敗並印出正確值。
"""
from __future__ import annotations

import base64
import hashlib
import argparse
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

HTML = Path(__file__).resolve().parent.parent / "site" / "index.html"
TAG = re.compile(r"<script\s+[^>]*src=\"(https?://[^\"]+)\"[^>]*>", re.I)
CDNJS = re.compile(r"/ajax/libs/([^/]+)/[^/]+/(.+)$")


def fetch(url: str, local: Path | None) -> tuple[bytes, str]:
    try:
        with urlopen(Request(url, headers={"User-Agent": "EbbFlowTide-ci"}), timeout=60) as r:
            return r.read(), "CDN"
    except (URLError, OSError) as e:
        m = CDNJS.search(url)
        if local is None or not m:
            raise SystemExit(f"連不到 {url}（{e}）。離線時可加 --local <含 d3/、topojson/ 的 node_modules> 改比對 npm 副本。")
        f = local / m.group(1) / "dist" / m.group(2)
        if not f.exists():
            raise SystemExit(f"連不到 CDN，且沒有本機副本 {f}；請先 npm install d3@7.9.0 topojson@3.0.2")
        return f.read_bytes(), f"本機 npm 副本 {f}（CDN 連不到，CI 會再線上比對）"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", type=Path, help="連不到 CDN 時，改比對這個資料夾裡的 npm 套件")
    a = ap.parse_args(argv)
    html = HTML.read_text(encoding="utf-8")
    bad = 0
    for m in TAG.finditer(html):
        url, tag = m.group(1), m.group(0)
        got = re.search(r'integrity="([^"]+)"', tag)
        body, where = fetch(url, a.local)
        want = "sha384-" + base64.b64encode(hashlib.sha384(body).digest()).decode()
        if not got:
            print(f"缺少 integrity：{url}\n  應為 {want}")
            bad += 1
        elif got.group(1) != want:
            print(f"integrity 不符：{url}\n  頁面 {got.group(1)}\n  實際 {want}")
            bad += 1
        else:
            print(f"OK {url}（{where}）")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
