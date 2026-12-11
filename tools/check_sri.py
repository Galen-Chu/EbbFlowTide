"""檢查 site/index.html 裡外部 <script> 的 integrity 是否與 CDN 上的實際檔案一致。

    python tools/check_sri.py           # 需要能連到 CDN（CI 上執行）

每個外部 script 都必須有 integrity；下載後計算 sha384，與屬性比對，不一致就失敗並印出正確值。
"""
from __future__ import annotations

import base64
import hashlib
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

HTML = Path(__file__).resolve().parent.parent / "site" / "index.html"
TAG = re.compile(r"<script\s+[^>]*src=\"(https?://[^\"]+)\"[^>]*>", re.I)


def main() -> int:
    html = HTML.read_text(encoding="utf-8")
    bad = 0
    for m in TAG.finditer(html):
        url, tag = m.group(1), m.group(0)
        got = re.search(r'integrity="([^"]+)"', tag)
        with urlopen(Request(url, headers={"User-Agent": "EbbFlowTide-ci"}), timeout=60) as r:
            body = r.read()
        want = "sha384-" + base64.b64encode(hashlib.sha384(body).digest()).decode()
        if not got:
            print(f"缺少 integrity：{url}\n  應為 {want}")
            bad += 1
        elif got.group(1) != want:
            print(f"integrity 不符：{url}\n  頁面 {got.group(1)}\n  實際 {want}")
            bad += 1
        else:
            print(f"OK {url}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
