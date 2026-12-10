import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import fetch_tide as ft  # noqa: E402
import tide_real  # noqa: E402
from codes import COUNTIES  # noqa: E402

CODES = [(c[0], c[2]) for c in COUNTIES]


def county_csv(kind: str, scale: float = 1.0, info: str = "109Y11M", drop: str = "") -> str:
    names = list(ft.FIELDS[kind].values())
    lines = ["COUNTY_ID,COUNTY," + ",".join(names) + ",INFO_TIME", "縣市代碼,縣市名稱," + ",".join("x" * len(names)) + ",資料時間"]
    for i, (code, name) in enumerate(CODES):
        if name == drop:
            continue
        vals = [round((100000 + i * 1000 + j) * scale, 2) for j in range(len(names))]
        lines.append(f"{code.lstrip('0')},{name}," + ",".join(str(v) for v in vals) + f",{info}")
    return "\n".join(lines) + "\n"


def town_csv(kind: str, scale: float = 1.0) -> str:
    """把縣市數字拆成兩個鄉鎮，加總回去會相等。"""
    names = list(ft.FIELDS[kind].values())
    head = ["縣市代碼", "縣市名稱", "鄉鎮市區代碼", "鄉鎮市區名稱"] + [ft.TOWN_ALIASES.get(n, n) for n in names] + ["資料時間_統計"]
    lines = [",".join(head)]
    for i, (code, name) in enumerate(CODES):
        vals = [(100000 + i * 1000 + j) * scale for j in range(len(names))]
        for k, t in enumerate((0.4, 0.6)):
            lines.append(f"{code},{name},{code}0{k}0,區{k},"
                         + ",".join(f"{v * t:.2f}" for v in vals) + ",109Y11M")
    return "\n".join(lines) + "\n"


def test_build_validates_against_towns():
    texts = {"night": county_csv("night"), "day": county_csv("day"), "trips": county_csv("trips")}
    towns = {k: [town_csv(k, 1.03), town_csv(k)] for k in texts}  # 其中一個版本對得上即可
    rec = ft.build(texts, towns)
    assert rec["period"] == "2020-11"
    assert set(rec["counties"]) == {c[1] for c in COUNTIES}
    assert rec["counties"]["W"]["night_work"] > 0  # 代碼少了開頭 0 也能對照（09020）


def test_build_rejects_wrong_version():
    texts = {"night": county_csv("night"), "day": county_csv("day"), "trips": county_csv("trips")}
    towns = {k: [town_csv(k, 1.03)] for k in texts}
    with pytest.raises(ft.TideError):
        ft.build(texts, towns)


def test_build_rejects_missing_county_and_mixed_periods():
    towns = {k: [town_csv(k)] for k in ft.FIELDS}
    with pytest.raises(ft.TideError):
        ft.build({"night": county_csv("night", drop="連江縣"), "day": county_csv("day"),
                  "trips": county_csv("trips")}, towns)
    with pytest.raises(ft.TideError):
        ft.build({"night": county_csv("night"), "day": county_csv("day", info="112Y11M"),
                  "trips": county_csv("trips")}, towns)


def test_build_rejects_mismatched_day_night_totals():
    towns = {"night": [town_csv("night")], "day": [town_csv("day", 1.1)], "trips": [town_csv("trips")]}
    texts = {"night": county_csv("night"), "day": county_csv("day", 1.1), "trips": county_csv("trips")}
    with pytest.raises(ft.TideError):
        ft.build(texts, towns)


def test_tide_real_shape():
    texts = {"night": county_csv("night"), "day": county_csv("day"), "trips": county_csv("trips")}
    rec = ft.build(texts, {k: [town_csv(k)] for k in texts})
    pop = {"counties": {c[1]: {"people_total": 5} for c in COUNTIES}}
    out = tide_real.build(rec, pop)
    a = out["counties"]["A"]
    assert out["source"] == "real" and out["period"] == "2020-11"
    assert len(a["trips"]) == 4 and a["registered"] == 5


def test_towns_kept_from_matching_version():
    texts = {"night": county_csv("night"), "day": county_csv("day"), "trips": county_csv("trips")}
    rec = ft.build(texts, {k: [town_csv(k, 1.03), town_csv(k)] for k in texts})
    assert len(rec["towns"]) == 2 * len(COUNTIES)
    t = rec["towns"]["65000000"]
    assert t["county"] == "F" and t["name"] == "區0"
    # 鄉鎮數字來自對得上的版本（倍率 1.0），加總等於縣市
    f_night = sum(v["night_work"] for v in rec["towns"].values() if v["county"] == "F")
    assert abs(f_night - rec["counties"]["F"]["night_work"]) <= 2
    out = tide_real.build(rec, None, rec["towns"])
    assert out["towns"]["65000000"]["c"] == "F" and len(out["towns"]["65000000"]["trips"]) == 4


def test_town_codes_match_boundaries():
    import json
    root = Path(__file__).resolve().parents[1]
    tf = sorted((root / "data" / "tide").glob("*-towns.json"))
    if not tf:
        pytest.skip("尚未抓取鄉鎮資料")
    topo = json.loads((root / "site" / "data" / "towns.json").read_text(encoding="utf-8"))
    atlas = {g["properties"]["TOWNCODE"] for g in topo["objects"]["towns"]["geometries"]}
    towns = json.loads(tf[-1].read_text(encoding="utf-8"))["towns"]
    assert set(towns) == atlas
