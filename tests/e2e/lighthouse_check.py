"""讀 Lighthouse JSON 報告，分數低於門檻就失敗。

用法：python tests/e2e/lighthouse_check.py run1.json [run2.json ...]
給多份報告時取各分數與指標的中位數（單次效能分數在 CI 上起伏可達 10 分）。
門檻寫在 THRESHOLDS；2026-12 效能優化後中位數為 97，門檻設 85，用來擋明顯退步。
"""
from __future__ import annotations

import json
import statistics
import sys

THRESHOLDS = {"performance": 0.85, "accessibility": 0.95, "best-practices": 0.9}


def median_report(reports: list[dict]) -> dict:
    """各分類分數與主要指標取中位數，其餘沿用第一份。"""
    out = json.loads(json.dumps(reports[0]))
    for key in out["categories"]:
        out["categories"][key]["score"] = statistics.median(r["categories"][key]["score"] for r in reports)
    for key in ("largest-contentful-paint", "total-blocking-time", "cumulative-layout-shift", "first-contentful-paint"):
        if key in out["audits"] and all(key in r["audits"] for r in reports):
            vals = [r["audits"][key]["numericValue"] for r in reports]
            v = statistics.median(vals)
            unit = "" if key == "cumulative-layout-shift" else " ms"
            out["audits"][key]["displayValue"] = f"{v:.3f}" if not unit else f"{v:.0f}{unit}"
    return out


def check(report: dict) -> list[str]:
    cats = report["categories"]
    fails = []
    for key, minimum in THRESHOLDS.items():
        score = cats[key]["score"]
        line = f"{cats[key]['title']}: {score * 100:.0f}（門檻 {minimum * 100:.0f}）"
        print(line)
        if score is None or score < minimum:
            fails.append(line)
    for audit in ("first-contentful-paint", "largest-contentful-paint", "total-blocking-time", "cumulative-layout-shift"):
        a = report["audits"].get(audit)
        if a:
            print(f"  {a['title']}: {a.get('displayValue', '')}")
    # 版面跳動與長任務的來源，方便追查（報告本身存成 artifact）
    for key in ("layout-shifts", "layout-shift-elements"):
        items = report["audits"].get(key, {}).get("details", {}).get("items", [])
        for it in items[:5]:
            node = it.get("node", {})
            print(f"  shift {it.get('score', it.get('weightedScore', '')):.3f} {node.get('selector', '')} {node.get('snippet', '')[:80]}"
                  if isinstance(it.get("score", it.get("weightedScore")), (int, float)) else f"  shift {node.get('selector', '')}")
        if items:
            break
    for it in report["audits"].get("long-tasks", {}).get("details", {}).get("items", [])[:5]:
        print(f"  long task {it.get('duration', 0):.0f} ms {str(it.get('url', ''))[-60:]}")
    return fails


def main(paths: list[str]) -> int:
    reports = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            reports.append(json.load(f))
    if len(reports) > 1:
        print("各次效能分數：", [round(r["categories"]["performance"]["score"] * 100) for r in reports], "（取中位數）")
    fails = check(median_report(reports))
    if fails:
        print("未達門檻：", "；".join(fails))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
