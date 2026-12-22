"""替網站畫面截圖，供自己檢查或附在 PR 說明。也會回報瀏覽器主控台錯誤。

    python devkit/shot.py                                    # 預設幾個代表畫面，中文＋英文，桌面＋手機
    python devkit/shot.py "#mode=tide&c=M&town=1" "#mode=migration&y=2025&v=nat"
    python devkit/shot.py --lang zh --width 390 "#mode=immigration"

截圖存在 .devkit/shots/。連不到 cdnjs 時，會用 LOCAL_LIBS（devkit/setup.sh 設定）提供 d3、topojson。
改了版面就要看 1280 與 390 兩種寬度；改了文字就要看中英兩種語言。
"""
from __future__ import annotations

import argparse
import functools
import http.server
import os
import re
import socketserver
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = [
    "#mode=migration&y=2025",
    "#mode=migration&y=2025&v=nat&c=H",
    "#mode=immigration",
    "#mode=tide&c=M&town=1&h=1",
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hashes", nargs="*", help="網址 # 後面的狀態（含 #）")
    ap.add_argument("--lang", choices=["zh", "en", "both"], default="both")
    ap.add_argument("--width", type=int, action="append", help="視窗寬度，可重複；預設 1280 與 390")
    ap.add_argument("--out", type=Path, default=ROOT / ".devkit" / "shots")
    a = ap.parse_args(argv)
    from playwright.sync_api import sync_playwright

    hashes = a.hashes or DEFAULT
    widths = a.width or [1280, 390]
    langs = ["zh", "en"] if a.lang == "both" else [a.lang]
    a.out.mkdir(parents=True, exist_ok=True)
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "site")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    libs = os.environ.get("LOCAL_LIBS")
    errors = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for h in hashes:
            h = h if h.startswith("#") else "#" + h
            for lang in langs:
                for w in widths:
                    page = browser.new_page(viewport={"width": w, "height": 900 if w > 900 else 844})
                    msgs = []
                    page.on("console", lambda m: m.type == "error" and msgs.append(m.text))
                    page.on("pageerror", lambda e: msgs.append(str(e)))
                    if libs:
                        page.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
                        page.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
                        page.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
                    url = base + h + ("&lang=en" if lang == "en" and "lang=" not in h else "")
                    page.goto(url)
                    page.wait_for_selector("path.county", state="attached", timeout=15000)
                    page.wait_for_timeout(1200)
                    name = re.sub(r"[^A-Za-z0-9=]+", "_", h.strip("#")) or "home"
                    f = a.out / f"{name}__{lang}_{w}.png"
                    page.screenshot(path=str(f), full_page=True)
                    print(f"{f.relative_to(ROOT)}" + (f"  主控台錯誤：{msgs}" if msgs else ""))
                    errors += len(msgs)
                    page.close()
        browser.close()
    srv.shutdown()
    if errors:
        print(f"共 {errors} 個主控台錯誤", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
