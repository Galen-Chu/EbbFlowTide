import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import migration_real  # noqa: E402
from privacy import protect_od  # noqa: E402

IDS = ["A", "B", "C", "D"]


def _hidden_count(out, cells):
    return sum(out[o][d] is None for o, d in cells)


def test_protect_od_never_leaves_a_single_hidden_cell_in_any_row_or_column():
    raw = {
        "A": {"B": 100, "C": 3, "D": 50},
        "B": {"A": 80, "C": 40, "D": 60},
        "C": {"A": 30, "B": 20, "D": 70},
        "D": {"A": 90, "B": 15, "C": 25},
    }
    out = protect_od(raw, IDS)
    assert out["A"]["C"] is None  # 小於 10
    for o in IDS:
        assert _hidden_count(out, [(o, d) for d in IDS if d != o]) != 1
    for d in IDS:
        assert _hidden_count(out, [(o, d) for o in IDS if o != d]) != 1
    for o in IDS:  # 沒被藏的格子保持原值
        for d, v in out[o].items():
            assert v is None or v == raw[o][d]


def test_protect_od_treats_missing_and_zero_as_small():
    ids = ["A", "B", "C"]
    out = protect_od({"A": {"B": 50, "C": 40}, "B": {"A": 60, "C": 30}, "C": {"A": 20}}, ids)
    assert out["C"]["B"] is None  # 缺漏視為 0，0 也抑制
    for o in ids:
        assert _hidden_count(out, [(o, d) for d in ids if d != o]) != 1
    for d in ids:
        assert _hidden_count(out, [(o, d) for o in ids if o != d]) != 1


def test_real_22_county_build_meets_invariant():
    # 以實際入庫的 40 期資料驗證：每一列、每一欄都不會只藏一格
    m = migration_real.load(Path(__file__).resolve().parent.parent / "data" / "od")
    if m is None:
        return
    ids = migration_real.IDS
    for y, od in m["od"].items():
        for o in ids:
            assert _hidden_count(od, [(o, d) for d in ids if d != o]) != 1, (y, o)
        for d in ids:
            assert _hidden_count(od, [(o, d) for o in ids if o != d]) != 1, (y, d)


def test_load_aggregates_years_and_keeps_exact_totals(tmp_path):
    def rec(period, od):
        (tmp_path / f"{period}.json").write_text(json.dumps({"period": period, "od": od}), encoding="utf-8")

    rec("2023-08", {"A": {"F": 30, "Z": 2}})
    rec("2023-09", {"A": {"F": 20}, "F": {"A": 15}})
    m = migration_real.load(tmp_path)
    assert m["source"] == "real" and m["years"] == [2023] and m["months"]["2023"] == 2
    assert m["outs"]["2023"]["A"] == 52 and m["ins"]["2023"]["F"] == 50  # 總數用原始值
    assert m["od"]["2023"]["A"]["Z"] is None  # 2 人 → 抑制
    assert m["monthly"] == [["2023-08", 32], ["2023-09", 35]]
    assert m["first"] == "2023-08" and "2023" in m["notes"]


def test_load_returns_none_without_files(tmp_path):
    assert migration_real.load(tmp_path) is None
