import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

from codes import county_from_area_code, county_from_name, roc_yyymm_to_iso  # noqa: E402
from od_loader import by_year, net, read_month  # noqa: E402

HEADER = "統計年月,區域別代碼,區域別,村里名稱,性別,遷入地,人數\n"


def write(tmp_path, rows, name="m.csv"):
    p = tmp_path / name
    p.write_text("﻿" + HEADER + "".join(r + "\n" for r in rows), encoding="utf-8")
    return p


def test_period_and_codes():
    assert roc_yyymm_to_iso("11505") == "2026-05"
    assert county_from_area_code("65000010001") == "F"
    assert county_from_name("台北市") == "A"  # 台／臺 都要認得
    with pytest.raises(ValueError):
        county_from_area_code("6500001")
    with pytest.raises(ValueError):
        roc_yyymm_to_iso("11513")


def test_direction_origin_is_village_dest_is_column(tmp_path):
    rows = [
        "11505,63000010001,臺北市松山區,某里,男,新北市,3",
        "11505,63000010001,臺北市松山區,某里,女,新北市,2",
        "11505,65000010001,新北市板橋區,留侯里,男,臺北市,1",
        "11505,65000010001,新北市板橋區,留侯里,女,新北市,0",
    ]
    period, od = read_month(write(tmp_path, rows))
    assert period == "2026-05"
    assert od["A"]["F"] == 5  # 臺北 → 新北，男女相加
    assert od["F"]["A"] == 1
    assert net(od) == {"A": -4, "F": 4}


def test_accepts_english_header(tmp_path):
    # 115 年 11 月起欄位改為英文名稱
    p = tmp_path / "en.csv"
    p.write_text(
        "statistic_yyymm,district_code,site_id,village,sex,move_in_place,population\n"
        "11511,63000010001,臺北市松山區,某里,男,新北市,4\n"
        "11511,63000010001,臺北市松山區,某里,女,新北市,1\n",
        encoding="utf-8",
    )
    period, od = read_month(p)
    assert period == "2026-11" and od["A"]["F"] == 5


def test_accepts_two_header_rows(tmp_path):
    # 115 年 11 月檔案：第一行英文欄位名，第二行中文欄位名
    p = tmp_path / "en2.csv"
    p.write_text(
        "﻿statistic_yyymm,district_code,site_id,village,sex,move_in_place,population\n"
        "統計年月,區域別代碼,區域別,村里名稱,性別,遷入地,人數\n"
        "11511,63000010001,臺北市松山區,某里,男,新北市,4\n"
        "11511,63000010001,臺北市松山區,某里,女,新北市,1\n",
        encoding="utf-8",
    )
    period, od = read_month(p)
    assert period == "2026-11" and od["A"]["F"] == 5


def test_header_row_later_in_file_is_still_an_error(tmp_path):
    p = tmp_path / "bad2.csv"
    p.write_text(
        "statistic_yyymm,district_code,site_id,village,sex,move_in_place,population\n"
        "11511,63000010001,臺北市松山區,某里,男,新北市,4\n"
        "統計年月,區域別代碼,區域別,村里名稱,性別,遷入地,人數\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        read_month(p)


def test_rejects_wrong_header(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="欄位"):
        read_month(p)


def test_rejects_intra_county_moves(tmp_path):
    rows = ["11505,65000010001,新北市板橋區,留侯里,男,新北市,2", "11505,65000010001,新北市板橋區,留侯里,女,臺北市,1"]
    with pytest.raises(ValueError, match="縣市內"):
        read_month(write(tmp_path, rows))


def test_rejects_mixed_periods_and_unknown_county(tmp_path):
    with pytest.raises(ValueError, match="兩個期別"):
        read_month(write(tmp_path, ["11505,63000010001,臺北市松山區,b,男,新北市,1", "11506,63000010001,臺北市松山區,b,女,新北市,1"]))
    with pytest.raises(ValueError, match="未知的縣市名稱"):
        read_month(write(tmp_path, ["11505,63000010001,臺北市松山區,b,男,火星市,1", "11505,63000010001,臺北市松山區,b,女,新北市,1"]))


def test_restores_dropped_leading_zero(tmp_path):
    # 112 年 8 月檔案：金門 09020… 被存成 9020…
    assert county_from_area_code("9020010001") == "W"
    assert county_from_area_code("9007040002") == "Z"
    rows = ["11208,9020010001,金門縣金城鎮,東門里,男,臺北市,2", "11208,9020010001,金門縣金城鎮,東門里,女,臺北市,1"]
    period, od = read_month(write(tmp_path, rows))
    assert period == "2023-08" and od["W"]["A"] == 3
    with pytest.raises(ValueError):
        county_from_area_code("650000100")  # 其他長度仍然報錯


def test_rejects_code_name_mismatch(tmp_path):
    rows = ["11505,63000010001,新北市板橋區,留侯里,男,桃園市,1", "11505,63000010001,新北市板橋區,留侯里,女,桃園市,1"]
    with pytest.raises(ValueError, match="不一致"):
        read_month(write(tmp_path, rows))


def test_by_year_counts_months():
    m = {"2026-04": {"A": {"F": 2}}, "2026-05": {"A": {"F": 3}}, "2025-12": {"A": {"F": 1}}}
    years = by_year(m)
    assert years[2026] == ({"A": {"F": 5}}, 2)
    assert years[2025][1] == 1
