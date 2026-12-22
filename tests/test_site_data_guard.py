"""網站資料的最後一道防線：檢查「實際會發布的」site/data，而不是管線的中間結果。

1. 隱私：縣市、鄉鎮層級的人數不得出現 0–9（應已抑制為 null）。
2. 同步：committed 的 site/data 與從 data/ 重新建置的結果一致（忽略建置日期）。
3. 大小：各檔案不超過 tests/budgets.json 的預算。

失敗時請修正管線或重新建置，不要改這個測試或放寬預算來讓它通過；
確實需要調整預算時，在 PR 說明理由與 Lighthouse 結果。
"""
import gzip
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site" / "data"
THRESHOLD = 10


def _load(name):
    return json.loads((SITE / name).read_text(encoding="utf-8"))


def _small(v):
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v < THRESHOLD


def _subnational_counts(flows, towns):
    """逐一列出縣市、鄉鎮層級的人數格子：(路徑, 值)。淨值、比率、全國總量不列入。"""
    m, im, td = flows["migration"], flows["immigration"], flows["tide"]
    for y, rows in m.get("od", {}).items():
        for o, row in rows.items():
            for d, v in row.items():
                yield f"migration.od.{y}.{o}.{d}", v
    for key in ("ins", "outs"):
        for y, row in m.get(key, {}).items():
            for c, v in row.items():
                yield f"migration.{key}.{y}.{c}", v
    for y, row in m.get("change", {}).items():
        for c, (b, d, _net) in row.items():  # 社會增加是淨值，可以是任何數字
            yield f"migration.change.{y}.{c}.births", b
            yield f"migration.change.{y}.{c}.deaths", d
    for y, row in im.get("counties", {}).items():
        for c, v in row.items():
            yield f"immigration.counties.{y}.{c}.total", v.get("total") if isinstance(v, dict) else v
    for c, v in td.get("counties", {}).items():
        for k, x in v.items():
            for i, n in enumerate(x if isinstance(x, list) else [x]):
                yield f"tide.counties.{c}.{k}[{i}]", n
    labels = ["in", "out", "pop", "births", "deaths"]
    for y, row in towns.get("migration", {}).items():
        for t, vals in row.items():
            for i, n in enumerate(vals):
                yield f"towns.migration.{y}.{t}.{labels[i]}", n
    for t, v in towns.get("tide", {}).items():
        for k, x in v.items():
            if k in ("c", "n"):
                continue
            for i, n in enumerate(x if isinstance(x, list) else [x]):
                yield f"towns.tide.{t}.{k}[{i}]", n


def test_no_small_cells_in_published_data():
    flows, towns = _load("flows.json"), _load("towns-data.json")
    cells = list(_subnational_counts(flows, towns))
    assert len(cells) > 10_000, "掃描到的格子太少，資料結構可能改了：請更新 _subnational_counts"
    leaks = [(p, v) for p, v in cells if _small(v)]
    assert not leaks, f"{len(leaks)} 個縣市／鄉鎮格子小於 {THRESHOLD} 卻未抑制，例如：{leaks[:5]}"


def test_scan_catches_an_injected_small_cell():
    """確認掃描本身有效：故意放一個 7，必須被抓到。"""
    flows, towns = _load("flows.json"), _load("towns-data.json")
    y = next(iter(flows["migration"]["od"]))
    flows["migration"]["od"][y]["A"]["F"] = 7
    assert any(_small(v) for _p, v in _subnational_counts(flows, towns))


def test_committed_site_data_matches_a_fresh_build(tmp_path):
    for d in ("pipeline", "data", "site"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__", "raw"))
    r = subprocess.run([sys.executable, "build.py", "--demo"], cwd=tmp_path / "pipeline",
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    for name in ("flows.json", "towns-data.json"):
        committed, fresh = (json.loads(p.read_text(encoding="utf-8"))
                            for p in (SITE / name, tmp_path / "site" / "data" / name))
        for x in (committed, fresh):
            x.get("meta", {}).pop("built", None)
        assert committed == fresh, (
            f"site/data/{name} 與從 data/ 重新建置的結果不同：改了管線或 data/ 後請執行 "
            "`cd pipeline && python build.py --demo` 並提交 site/data/；不要手改 site/data/")


BUDGETS = json.loads((ROOT / "tests" / "budgets.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("path,limit", sorted(BUDGETS["files"].items()))
def test_file_size_budget(path, limit):
    size = (ROOT / path).stat().st_size
    assert size <= limit["max_bytes"], (
        f"{path} 為 {size:,} bytes，超過預算 {limit['max_bytes']:,}（{limit['why']}）")


def test_first_load_gzip_budget():
    b = BUDGETS["first_load_gzip"]
    total = sum(len(gzip.compress((ROOT / p).read_bytes(), 9)) for p in b["files"])
    assert total <= b["max_bytes"], f"首次載入 gzip 後 {total:,} bytes，超過預算 {b['max_bytes']:,}（{b['why']}）"
