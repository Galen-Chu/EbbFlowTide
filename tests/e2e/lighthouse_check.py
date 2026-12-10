"""讀 Lighthouse JSON 報告，分數低於門檻就失敗。

用法：python tests/e2e/lighthouse_check.py report.json
門檻寫在 THRESHOLDS；效能分數受 CDN 與執行環境影響，門檻刻意放寬，主要用來擋明顯退步。
"""
from __future__ import annotations

import json
import sys

THRESHOLDS = {"performance": 0.6, "accessibility": 0.9, "best-practices": 0.8}


def check(report: dict) -> list[str]:
    cats = report["categories"]
    fails = []
    for key, minimum in THRESHOLDS.items():
        score = cats[key]["score"]
        line = f"{cats[key]['title']}: {score * 100:.0f}（門檻 {minimum * 100:.0f}）"
        print(line)
        if score is None or score < minimum:
            fails.append(line)
    for audit in ("largest-contentful-paint", "total-blocking-time", "cumulative-layout-shift"):
        a = report["audits"].get(audit)
        if a:
            print(f"  {a['title']}: {a.get('displayValue', '')}")
    return fails


def main(path: str) -> int:
    with open(path, encoding="utf-8") as f:
        fails = check(json.load(f))
    if fails:
        print("未達門檻：", "；".join(fails))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
