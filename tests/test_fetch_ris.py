import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import fetch_ris  # noqa: E402
from codes import COUNTIES  # noqa: E402


def village(period, code, site, **vals):
    row = {"statistic_yyymm": period, "district_code": code, "site_id": site, "village": "某里"}
    row.update({k: str(v) for k, v in vals.items()})
    return row


def all_counties(period, extra=None, **vals):
    """每個縣市一個村里，確保 22 縣市都有資料。"""
    rows = []
    for code, _cid, name in COUNTIES:
        rows.append(village(period, f"{code}010001", f"{name}某區", **vals))
    return rows + (extra or [])


IN_OUT = dict(in_total_m=3, in_total_f=2, out_total_m=1, out_total_f=1, in_tp_m=1, in_tp_f=0, vlg_chg_add_m=0)


def test_aggregate_merges_sex_and_strips_bom():
    rows = all_counties("11505", **IN_OUT)
    rows[0] = {("﻿" + k if k == "statistic_yyymm" else k): v for k, v in rows[0].items()}
    out = fetch_ris.aggregate("ODRP011", "11505", rows)
    assert out["A"]["in_total"] == 5 and out["A"]["out_total"] == 2 and out["A"]["in_tp"] == 1


def test_aggregate_accepts_chinese_field_names():
    # 113 年 8 月（2024-08）：兩個資料集都改用中文欄位名稱
    cn = {"statistic_yyymm": "統計年月", "district_code": "區域別代碼", "site_id": "區域別", "village": "村里名稱",
          "in_total_m": "遷入人數_合計_男", "in_total_f": "遷入人數_合計_女",
          "out_total_m": "遷出人數_合計_男", "out_total_f": "遷出人數_合計_女",
          "in_tp_m": "遷入人數_自他省（市）_臺北市_男", "in_tp_f": "遷入人數_自他省（市）_臺北市_女",
          "vlg_chg_add_m": "行政區域調整人數_增_男"}
    rows = [{cn[k]: v for k, v in r.items()} for r in all_counties("11308", **IN_OUT)]
    out = fetch_ris.aggregate("ODRP011", "11308", rows)
    assert out["A"]["in_total"] == 5 and out["A"]["in_tp"] == 1
    pop = [{"統計年月": "11308", "區域別代碼": f"{code}010001", "區域別": f"{name}某區", "村里": "某里",
            "戶數": "10", "人口數": "30", "人口數-男": "14", "人口數-女": "16"} for code, _c, name in COUNTIES]
    assert fetch_ris.aggregate("ODRP014", "11308", pop)["F"] == {"household_no": 10, "people_total": 30}


def test_aggregate_keeps_only_selected_population_fields():
    rows = all_counties("11505", household_no=10, people_total=30, people_total_m=14, people_total_f=16, people_age_000_m=1)
    out = fetch_ris.aggregate("ODRP014", "11505", rows)
    assert out["F"] == {"household_no": 10, "people_total": 30}


def test_aggregate_handles_leading_zero_county_codes():
    rows = [r for r in all_counties("11208", **IN_OUT) if not r["district_code"].startswith("0")]
    rows.append(village("11208", "9020010001", "金門縣金城鎮", **IN_OUT))
    rows.append(village("11208", "9007010001", "連江縣南竿鄉", **IN_OUT))
    out = fetch_ris.aggregate("ODRP011", "11208", rows)
    assert out["W"]["in_total"] == 5 and out["Z"]["in_total"] == 5


@pytest.mark.parametrize("mutate, match", [
    (lambda r: r.update(statistic_yyymm="11504"), "期別"),
    (lambda r: r.update(site_id="臺北市松山區"), "不一致"),
    (lambda r: r.update(in_total_m="-1"), "負數"),
    (lambda r: r.update(in_total_m="abc"), "不是整數"),
])
def test_aggregate_rejects_bad_rows(mutate, match):
    rows = all_counties("11505", **IN_OUT)
    mutate(rows[1])
    with pytest.raises(ValueError, match=match):
        fetch_ris.aggregate("ODRP011", "11505", rows)


def test_aggregate_rejects_missing_fields_and_missing_counties():
    with pytest.raises(ValueError, match="缺少欄位"):
        fetch_ris.aggregate("ODRP011", "11505", all_counties("11505", in_total_m=1))
    with pytest.raises(ValueError, match="沒有任何村里"):
        fetch_ris.aggregate("ODRP011", "11505", all_counties("11505", **IN_OUT)[:-1])


def test_main_writes_skips_and_marks_unpublished(tmp_path, monkeypatch):
    def fake_fetch(code, ym):
        return [] if ym == "11506" else all_counties(ym, **IN_OUT)
    monkeypatch.setattr(fetch_ris.ris_api, "fetch_all", fake_fetch)
    monkeypatch.setattr(fetch_ris.time, "sleep", lambda s: None)
    out = tmp_path / "inout"
    assert fetch_ris.main(["--dataset", "ODRP011", "--start", "11505", "--end", "11506", "--out-dir", str(out)]) == 0
    rec = json.loads((out / "2026-05.json").read_text(encoding="utf-8"))
    assert rec["records"] == 22 and rec["counties"]["A"]["in_total"] == 5
    assert not (out / "2026-06.json").exists()


def test_main_one_bad_period_writes_nothing(tmp_path, monkeypatch):
    def fake_fetch(code, ym):
        rows = all_counties(ym, **IN_OUT)
        if ym == "11506":
            rows[0]["in_total_m"] = "x"
        return rows
    monkeypatch.setattr(fetch_ris.ris_api, "fetch_all", fake_fetch)
    monkeypatch.setattr(fetch_ris.time, "sleep", lambda s: None)
    out = tmp_path / "inout"
    assert fetch_ris.main(["--dataset", "ODRP011", "--start", "11505", "--end", "11506", "--out-dir", str(out)]) == 1
    assert not list(out.glob("*.json"))


def test_main_writes_town_files_and_backfills_towns_only(tmp_path, monkeypatch):
    def fake_fetch(code, ym):
        extra = [village(ym, "63000020002", "臺北市另區", in_total_m=4, in_total_f=4, out_total_m=2, out_total_f=0)]
        return all_counties(ym, extra=extra, **IN_OUT)
    monkeypatch.setattr(fetch_ris.ris_api, "fetch_all", fake_fetch)
    monkeypatch.setattr(fetch_ris.time, "sleep", lambda s: None)
    out = tmp_path / "inout"
    assert fetch_ris.main(["--dataset", "ODRP011", "--start", "11505", "--out-dir", str(out)]) == 0
    towns = json.loads((tmp_path / "inout-towns" / "2026-05.json").read_text(encoding="utf-8"))["towns"]
    assert towns["63000010"] == {"in_total": 5, "out_total": 2}
    assert towns["63000020"] == {"in_total": 8, "out_total": 2}
    assert len(towns) == 23  # 每縣市一個鄉鎮，臺北市兩個
    # 縣市檔已存在、鄉鎮檔不見時：只補鄉鎮檔，不改縣市檔
    county = out / "2026-05.json"
    before = county.read_text(encoding="utf-8")
    (tmp_path / "inout-towns" / "2026-05.json").unlink()
    assert fetch_ris.main(["--dataset", "ODRP011", "--start", "11505", "--out-dir", str(out)]) == 0
    assert (tmp_path / "inout-towns" / "2026-05.json").exists()
    assert county.read_text(encoding="utf-8") == before


def test_population_towns_do_not_double_count_sex(tmp_path, monkeypatch):
    def fake_fetch(code, ym):
        return all_counties(ym, household_no=3, people_total=10, people_total_m=6, people_total_f=4)
    monkeypatch.setattr(fetch_ris.ris_api, "fetch_all", fake_fetch)
    monkeypatch.setattr(fetch_ris.time, "sleep", lambda s: None)
    out = tmp_path / "pop"
    assert fetch_ris.main(["--dataset", "ODRP014", "--start", "11505", "--out-dir", str(out)]) == 0
    towns = json.loads((tmp_path / "pop-towns" / "2026-05.json").read_text(encoding="utf-8"))["towns"]
    assert towns["63000010"] == {"people_total": 10}


VITAL = dict(birth_total=3, birth_total_m=2, birth_total_f=1, death_total=2, death_m=1, death_f=1, marry_pair=1, divorce_pair=0)


def test_vital_keeps_only_birth_and_death_totals():
    out = fetch_ris.aggregate("ODRP010", "10701", all_counties("10701", **VITAL))
    assert out["A"] == {"birth_total": 3, "death_total": 2}


def test_vital_accepts_chinese_field_names_in_odrp060():
    # ODRP060 在 113 年 8 月同樣改用中文欄名，且結婚、離婚分異性／同性
    rows = [{"統計年月": "11308", "區域別代碼": f"{code}010001", "區域別": f"{name}某區", "村里名稱": "某里",
             "出生數": "4", "出生數-男": "2", "出生數-女": "2", "死亡數": "5", "死亡數-男": "3", "死亡數-女": "2",
             "結婚對數_異性": "1", "結婚對數_同性": "0"} for code, _c, name in COUNTIES]
    assert fetch_ris.aggregate("ODRP060", "11308", rows)["F"] == {"birth_total": 4, "death_total": 5}


def test_vital_datasets_split_at_2020_09_into_one_folder(tmp_path, monkeypatch):
    asked = []

    def fake_fetch(code, ym):
        asked.append((code, ym))
        return all_counties(ym, **VITAL)
    monkeypatch.setattr(fetch_ris.ris_api, "fetch_all", fake_fetch)
    monkeypatch.setattr(fetch_ris.time, "sleep", lambda s: None)
    out = tmp_path / "vital"
    assert fetch_ris.main(["--dataset", "ODRP010", "--start", "10907", "--end", "10910", "--out-dir", str(out)]) == 0
    assert fetch_ris.main(["--dataset", "ODRP060", "--start", "10907", "--end", "10910", "--out-dir", str(out)]) == 0
    assert asked == [("ODRP010", "10907"), ("ODRP010", "10908"), ("ODRP060", "10909"), ("ODRP060", "10910")]
    assert sorted(f.name for f in out.glob("*.json")) == ["2020-07.json", "2020-08.json", "2020-09.json", "2020-10.json"]
    towns = json.loads((tmp_path / "vital-towns" / "2020-09.json").read_text(encoding="utf-8"))["towns"]
    assert towns["63000010"] == {"birth_total": 3, "death_total": 2}
