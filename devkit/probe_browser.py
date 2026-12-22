"""確認 Playwright 能啟動 Chromium；能就印出版本並以 0 結束。devkit/setup.sh 使用。"""
import importlib.metadata as md
import sys

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit(2)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        print(f"Playwright {md.version('playwright')}、Chromium {b.version}")
        b.close()
except Exception as e:  # 瀏覽器沒裝或對不上版本
    print(str(e).splitlines()[0], file=sys.stderr)
    sys.exit(1)
