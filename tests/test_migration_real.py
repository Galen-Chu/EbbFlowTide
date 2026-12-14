import sys
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import migration_real  # noqa: E402
from privacy import protect_od  # noqa: E402

IDS = ["A", "B", "C", "D"]
ROOT = Path(__file__).resolve().parent.parent


def _hidden(out, cells):
    return sum(out[o].get(d, "x") is None for o, d in cells)


def test_protect_od_never_leaves_a_single_hidden_cell_in_any_row_or_column():
    raw = {"A": {"B": 100, "C": 3, "D": 50}, "B": {"A": 80, "C": 40, "D": 60},
           "C": {"A": 30, "B": 20, "D": 70}, "D": {"A": 90, "B": 15, "C": 25}}
    out = protect_od(raw, IDS)
    assert out["A"]["C"] is None
    for o in IDS:
        assert _hidden(out, [(o, d) for d in IDS if d != o]) != 1
    for d in IDS:
        assert _hidden(out, [(o, d) for o in IDS if o != d]) != 1
    for o in IDS:
        for d, v in out[o].items():
            assert v is None or v == raw[o][d]


def test_protect_od_partial_matrix_only_outputs_known_pairs():
    known = {("A", "B"), ("B", "A"), ("A", "C"), ("C", "A"), ("A", "D"), ("D", "A")}  # 只有與 A 相關
    raw = {"A": {"B": 50, "C": 4, "D": 60}, "B": {"A": 30}, "C": {"A": 40}, "D": {"A": 20}}
    out = protect_od(raw, IDS, known=known)
    assert "C" not in out["B"] and "D" not in out["C"]  # 未知流向不輸出
    assert out["A"]["C"] is None and out["A"]["B"] is None or out["A"]["D"] is None  # A 列完整 → 次級抑制
    assert _hidden(out, [("A", d) for d in "BCD"]) != 1


def _inout(**c):
    base = {k: 0 for k in ["in_total", "out_total"]}
    return {cid: {**base, **c.get(cid, {})} for cid in migration_real.IDS}


def test_municipal_flows_from_in_out_fields():
    month = _inout(N={"in_tp": 7, "out_tc": 5}, A={"in_ntp": 9}, F={"out_tp": 9})
    od = migration_real.municipal_flows(month)
    assert od["A"]["N"] == 7 and od["N"]["B"] == 5  # 臺北→彰化、彰化→臺中
    assert od["F"]["A"] == 9  # 新北→臺北（由臺北的 in_ntp）


def test_build_uses_full_od_only_when_it_covers_every_month():
    inout = {p: {"counties": _inout(N={"in_tp": 20, "out_tp": 12})} for p in
             ["2023-07", "2023-08", "2024-01", "2024-02"]}
    od = {p: {"od": {"A": {"N": 20}, "N": {"A": 12}}} for p in ["2023-08", "2024-01", "2024-02"]}
    pop = {p: {"counties": {c: {"people_total": 1000} for c in migration_real.IDS}} for p in inout}
    m = migration_real.build(inout, od, pop)
    assert m["years"] == [2023, 2024]
    assert m["scope"] == {"2023": "municipal", "2024": "full"}  # 2023-07 沒有 OD → 整年用六都流向
    assert m["ins"]["2023"]["N"] == 40 and m["outs"]["2023"]["N"] == 24  # 總數一律取自遷入遷出統計
    assert m["od"]["2024"]["A"]["N"] == 40 and m["pop"]["2024"]["A"] == 1000
    assert m["months"] == {"2023": 2, "2024": 2} and len(m["monthly"]) == 4


def test_real_build_meets_invariants():
    m = migration_real.load(ROOT)
    if m is None:
        return
    ids = migration_real.IDS
    for y, od in m["od"].items():
        for o in ids:
            line = [(o, d) for d in ids if d != o]
            if all(d in od[o] for _o, d in line):
                assert _hidden(od, line) != 1, (y, o)
        for d in ids:
            line = [(o, d) for o in ids if o != d]
            if all(d in od[o] for o, _d in line):
                assert _hidden(od, line) != 1, (y, d)


def test_town_years_sums_months_and_suppresses():
    import migration_real as mr
    it = {"2025-01": {"towns": {"63000010": {"in_total": 6, "out_total": 2}, "63000020": {"in_total": 100, "out_total": 80}}},
          "2025-02": {"towns": {"63000010": {"in_total": 3, "out_total": 1}, "63000020": {"in_total": 50, "out_total": 40}}},
          "2026-01": {"towns": {"63000010": {"in_total": 20, "out_total": 30}}}}
    pt = {"2025-01": {"towns": {"63000010": {"people_total": 1000}, "63000020": {"people_total": 2000}}},
          "2025-02": {"towns": {"63000010": {"people_total": 1002}, "63000020": {"people_total": 2002}}}}
    out = mr.town_years(it, pt, ["2025", "2026"])
    assert "2026" not in out  # 沒有人口資料的年份略過
    assert out["2025"]["63000010"] == [None, None, 1001]  # 9、3 都小於 10
    assert out["2025"]["63000020"] == [150, 120, 2001]


def test_town_years_merges_split_kaohsiung_codes():
    import migration_real as mr
    it = {"2019-01": {"towns": {"64000051": {"in_total": 30, "out_total": 20}, "64000052": {"in_total": 40, "out_total": 10}}}}
    pt = {"2019-01": {"towns": {"64000051": {"people_total": 1000}, "64000052": {"people_total": 3000}}}}
    out = mr.town_years(it, pt, ["2019"])
    assert out["2019"] == {"64000050": [70, 30, 4000]}


def test_real_town_codes_match_boundaries_after_merge():
    import json
    from codes import TOWN_MERGE
    root = Path(__file__).resolve().parents[1]
    files = sorted((root / "data" / "inout-towns").glob("*.json")) + sorted((root / "data" / "pop-towns").glob("*.json"))
    if not files:
        pytest.skip("尚未補撈鄉鎮資料")
    topo = json.loads((root / "site" / "data" / "towns.json").read_text(encoding="utf-8"))
    atlas = {g["properties"]["TOWNCODE"] for g in topo["objects"]["towns"]["geometries"]}
    for f in files:
        codes = {TOWN_MERGE.get(c, c) for c in json.loads(f.read_text(encoding="utf-8"))["towns"]}
        assert codes == atlas, (f.name, sorted(codes ^ atlas))


def _vital(b, d):
    return {"counties": {c: {"birth_total": b, "death_total": d} for c in migration_real.IDS}}


def test_change_splits_natural_and_social_only_for_full_years():
    inout = {p: {"counties": _inout(A={"in_total": 50, "out_total": 30})} for p in ["2024-01", "2024-02", "2025-01"]}
    pop = {p: {"counties": {c: {"people_total": 1000} for c in migration_real.IDS}} for p in inout}
    vital = {"2024-01": _vital(12, 5), "2024-02": _vital(8, 15)}  # 2025-01 沒有出生死亡
    m = migration_real.build(inout, {}, pop, vital=vital)
    assert list(m["change"]) == ["2024"]
    assert "changeGaps" not in m  # 2025 整年都沒有出生死亡，不算缺口
    assert m["change"]["2024"]["A"] == [20, 20, 40]  # 出生 20、死亡 20、社會增加 (50-30)*2
    assert m["change"]["2024"]["B"] == [20, 20, 0]
    assert m["births"] == [["2024-01", 12 * 22], ["2024-02", 8 * 22]]
    assert any("131138" in d["url"] for d in m["datasets"])


def test_change_suppresses_small_birth_and_death_counts():
    inout = {"2024-01": {"counties": _inout()}}
    pop = {"2024-01": {"counties": {c: {"people_total": 100} for c in migration_real.IDS}}}
    m = migration_real.build(inout, {}, pop, vital={"2024-01": _vital(3, 12)})
    assert m["change"]["2024"]["C"] == [None, 12, 0]


def test_town_years_adds_births_and_deaths_when_every_month_has_them():
    import migration_real as mr
    it = {m: {"towns": {"63000010": {"in_total": 60, "out_total": 20}}} for m in ["2025-01", "2025-02", "2026-01"]}
    pt = {m: {"towns": {"63000010": {"people_total": 1000}}} for m in it}
    vt = {m: {"towns": {"63000010": {"birth_total": 6, "death_total": 9}}} for m in ["2025-01", "2025-02"]}
    out = mr.town_years(it, pt, ["2025", "2026"], vt)
    assert out["2025"]["63000010"] == [120, 40, 1000, 12, 18]
    assert out["2026"]["63000010"] == [60, 20, 1000]  # 2026 沒有出生死亡 → 只留三項


def test_real_population_change_matches_natural_plus_social():
    """有出生死亡資料時，年底人口－前一年底人口 ≈ 出生－死亡＋遷入－遷出（差額來自行政區調整等，應很小）。"""
    import json
    root = ROOT / "data"
    if not (root / "vital").is_dir():
        pytest.skip("尚未補撈出生死亡資料")
    m = migration_real.load(ROOT)
    for y, ch in m["change"].items():
        a, b = root / "pop" / f"{int(y) - 1}-12.json", root / "pop" / f"{y}-12.json"
        if not (a.exists() and b.exists()):
            continue
        pa, pb = (json.loads(f.read_text(encoding="utf-8"))["counties"] for f in (a, b))
        for c, (bi, de, so) in ch.items():
            if bi is None or de is None:
                continue
            diff = pb[c]["people_total"] - pa[c]["people_total"] - (bi - de + so)
            assert abs(diff) <= max(50, pb[c]["people_total"] * 0.0005), (y, c, diff)


def test_change_gaps_mark_years_with_missing_months():
    inout = {p: {"counties": _inout()} for p in ["2022-02", "2022-03", "2022-04"]}
    pop = {p: {"counties": {c: {"people_total": 100} for c in migration_real.IDS}} for p in inout}
    m = migration_real.build(inout, {}, pop, vital={"2022-02": _vital(20, 20), "2022-04": _vital(20, 20)})
    assert m["change"] == {} and m["changeGaps"] == {"2022": ["2022-03"]}
