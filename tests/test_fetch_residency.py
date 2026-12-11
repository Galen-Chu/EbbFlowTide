import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import fetch_residency as fr  # noqa: E402
import residency_real  # noqa: E402
from codes import COUNTIES  # noqa: E402
from privacy import protect_table  # noqa: E402

STATUSES = fr.STATUSES
# 官方欄位順序的縮影：含改制前名稱與未詳
AREAS = (["區域別總計", "新北市", "臺北縣", "臺北市", "桃園市", "桃園縣(103年改制前)", "臺中市",
          "臺中市(99年改制前)", "臺中縣", "臺南市", "臺南市(99年改制前)", "臺南縣", "高雄市",
          "高雄市(99年改制前)", "高雄縣"]
         + [c[2] for c in COUNTIES if c[2] not in {"新北市", "臺北市", "桃園市", "臺中市", "臺南市", "高雄市"}]
         + ["未詳"])


OLD = {"臺北縣", "桃園縣(103年改制前)", "臺中市(99年改制前)", "臺中縣", "臺南市(99年改制前)", "臺南縣",
       "高雄市(99年改制前)", "高雄縣"}


def make_doc(months: list[str], seed: int = 1, unknown: int = 0, taoyuan: str = "") -> dict:
    """依官方結構產生一致的 JSON：col=[身分別, 區域, 性別]，orgdata[欄][列]。

    taoyuan="dup"：改制前桃園縣欄與桃園市欄數字相同（官方 101–103 年的實際情形）；
    taoyuan="old"：只有改制前欄位有數字，現行欄為 0。全國總計只算一次。
    """
    rnd = random.Random(seed)
    rows = [["114年", ""]] + [[f"{m[:3]}年 {int(m[3:])}月", ""] for m in months]
    # base[status][area] per month
    vals = {}
    for mi in range(len(months)):
        for s in STATUSES:
            for a in AREAS[1:]:
                if a == "未詳":
                    v = unknown
                elif a in OLD:
                    v = 0
                else:
                    v = rnd.randint(0, 3000) if s != "外國人" else rnd.randint(500, 90000)
                vals[(mi, s, a)] = v
            if taoyuan == "dup":
                vals[(mi, s, "桃園縣(103年改制前)")] = vals[(mi, s, "桃園市")]
            elif taoyuan == "old":
                vals[(mi, s, "桃園縣(103年改制前)")], vals[(mi, s, "桃園市")] = vals[(mi, s, "桃園市")], 0
    cols, data = [], []
    for s in ["總計"] + STATUSES:
        for a in AREAS:
            for sex in ["性別總計", "男", "女"]:
                series = []
                for mi in range(len(months)):
                    ss = STATUSES if s == "總計" else [s]
                    aa = [x for x in AREAS[1:] if x not in OLD or (taoyuan == "old" and x.startswith("桃園縣"))] \
                        if a == "區域別總計" else [a]
                    v = sum(vals[(mi, x, y)] for x in ss for y in aa)
                    series.append(v if sex == "性別總計" else v // 2)
                cols.append([s, a, sex])
                data.append([series[-1]] + series)  # 年列＝最後一個月
    return {"col": cols, "row": rows, "orgdata": data}


def test_parse_merges_old_names_and_validates():
    for mode in ("dup", "old", ""):
        doc = make_doc(["11411", "11412"], taoyuan=mode, unknown=3)
        recs = fr.parse(doc)  # 驗證會擋下重複計算
        assert sorted(recs) == ["11411", "11412"]
        r = recs["11412"]
        assert set(r["counties"]) == {c[1] for c in COUNTIES}
        assert r["counties"]["H"]["total"] > 0
        assert r["unknown"]["總計"] == 3 * len(STATUSES)
        assert sum(c["total"] for c in r["counties"].values()) + r["unknown"]["總計"] == r["total"]


def test_parse_rejects_inconsistent_totals():
    doc = make_doc(["11412"])
    doc["orgdata"][0][1] += 5  # 全國總計多 5 人
    with pytest.raises(fr.ResidencyError):
        fr.parse(doc)


def test_parse_rejects_unknown_area():
    doc = make_doc(["11412"])
    i = next(i for i, c in enumerate(doc["col"]) if c[1] == "澎湖縣")
    for j in range(i, i + 3):
        doc["col"][j][1] = "火星市"
    with pytest.raises(fr.ResidencyError):
        fr.parse(doc)


def test_parse_no_month_rows_means_unpublished():
    doc = make_doc(["11412"])
    doc["row"] = [["115年", ""], ["115年", ""]]
    assert fr.parse(doc) == {}


def test_run_writes_and_skips_existing(tmp_path):
    docs = {"114": make_doc(["11411", "11412"]), "115": make_doc(["11501"], seed=2)}
    calls = []

    def get(url):
        calls.append(url)
        return docs["115" if "ym=115" in url else "114"]

    written = fr.run(["11411", "11412", "11501", "11502"], tmp_path, get=get)
    assert written == ["2025-11", "2025-12", "2026-01"]  # 11502 尚未發布
    assert len(calls) == 2  # 每個民國年查一次
    rec = json.loads((tmp_path / "2026-01.json").read_text(encoding="utf-8"))
    assert rec["period"] == "2026-01" and rec["dataset"] == "c0930105"
    assert fr.run(["11411", "11412"], tmp_path, get=get) == []


def test_protect_table_invariants():
    rnd = random.Random(5)
    for _ in range(200):
        raw = {r: {c: rnd.choice([0, 3, 9, 10, 12, 50, 400]) for c in "abcd"} for r in "pqrstu"}
        out = protect_table(raw)
        cells = [(r, c) for r in raw for c in raw[r]]
        for r, c in cells:
            if raw[r][c] < 10:
                assert out[r][c] is None
            elif out[r][c] is not None:
                assert out[r][c] == raw[r][c]
        lines = [[(r, c) for c in "abcd"] for r in raw] + [[(r, c) for r in raw] for c in "abcd"]
        for line in lines:
            hidden = sum(out[r][c] is None for r, c in line)
            assert hidden != 1 or hidden == len(line)


def _pop(people: int) -> dict:
    return {"counties": {c[1]: {"people_total": people, "household_no": 1} for c in COUNTIES}}


def test_residency_build_picks_last_common_month(tmp_path):
    fr.run(["11411", "11412"], tmp_path / "res", get=lambda u: make_doc(["11411", "11412"]))
    fr.run(["11501", "11502"], tmp_path / "res", get=lambda u: make_doc(["11501", "11502"], seed=3))
    res = residency_real._read_dir(tmp_path / "res")
    pop = {"2025-11": _pop(1000), "2025-12": _pop(2000), "2026-01": _pop(3000), "2026-02": _pop(4000)}
    out = residency_real.build(res, pop, {"2025": "測試註記"})
    assert out["years"] == [2025, 2026]
    assert out["months"] == {"2025": 12, "2026": 2}
    assert out["pop"]["2026"]["A"] == 4000  # 分母用同一個月
    assert out["national"]["2025"]["total"] == res["2025-12"]["total"]
    assert "2 月底" in out["notes"]["2026"] and out["notes"]["2025"] == "測試註記"
    assert [m for m, _ in out["monthly"]] == ["2025-11", "2025-12", "2026-01", "2026-02"]
    for y in out["counties"].values():
        for c in y.values():
            assert set(c) == {"total"}  # 縣市不公開身分別
    assert "中國大陸地區人民" in out["national"]["2025"]["parts"]
    assert "大陸地區人民" not in out["national"]["2025"]["parts"]


def test_residency_real_data_if_present():
    root = Path(__file__).resolve().parents[1]
    out = residency_real.load(root)
    if out is None:
        pytest.skip("data/residency 尚未補撈")
    for y in out["years"]:
        n = out["national"][str(y)]
        assert n["total"] == sum(n["parts"].values())
        assert sum(c["total"] or 0 for c in out["counties"][str(y)].values()) + n["unknown"] == n["total"]


def test_erratum_keeps_official_values_and_records_issue():
    doc = make_doc(["11104"])
    i = next(i for i, c in enumerate(doc["col"]) if c == ["總計", "花蓮縣", "性別總計"])
    j = next(i for i, c in enumerate(doc["col"]) if c == ["外國人", "花蓮縣", "性別總計"])
    for k in (i, j):
        doc["orgdata"][k] = [v - 200 for v in doc["orgdata"][k]]  # 官方縣市欄少 200 人
    with pytest.raises(fr.ResidencyError):
        fr.parse(doc, errata={})
    errata = {"11104": {"county": "U", "note": "測試"}}
    r = fr.parse(doc, errata=errata)["11104"]
    assert r["issues"][0]["implied"]["total"] - r["counties"]["U"]["total"] == 200
    assert r["counties"]["U"]["total"] == r["issues"][0]["official"]["total"]  # 官方原值不改


def test_erratum_must_be_removed_when_data_is_fixed():
    with pytest.raises(fr.ResidencyError):
        fr.parse(make_doc(["11104"]), errata={"11104": {"county": "U", "note": "已修正"}})


import fetch_nationality as fn  # noqa: E402

NATS = ["美國", "日本", "印尼", "菲律賓", "泰國", "越南", "馬來西亞", "印度", "韓國", "挪威", "無國籍", "其他"]
OCCS = ["公務人員", "教師", "移工", "就學", "未滿十五歲者"]


def make_nat_doc(years: list[str], seed: int = 3) -> dict:
    rnd = random.Random(seed)
    rows, cells = [], {}
    for y in years:
        for sex in ["性別總計", "男", "女"]:
            for occ in ["職業別總計"] + OCCS:
                rows.append([f"{int(y)}年", f"{sex}/{occ}"])
        for n in NATS:
            for occ in OCCS:
                m = rnd.randint(0, 20) if n in ("挪威", "無國籍") else rnd.randint(50, 50000)
                f = rnd.randint(0, 20) if n in ("挪威", "無國籍") else rnd.randint(50, 50000)
                cells[(y, "男", occ, n)], cells[(y, "女", occ, n)] = m, f
    def val(y, sex, occ, n):
        sexes = ["男", "女"] if sex == "性別總計" else [sex]
        occs = OCCS if occ == "職業別總計" else [occ]
        ns = NATS if n == "總計" else [n]
        return sum(cells[(y, s, o, x)] for s in sexes for o in occs for x in ns)
    cols = [["總計", "", ""]] + [[n, "", ""] for n in NATS]
    data = []
    for c in cols:
        data.append([val(r[0][:-1].zfill(3), *r[1].split("/"), c[0]) for r in rows])
    return {"col": cols, "row": rows, "orgdata": data}


def test_nationality_parse_and_validate():
    recs = fn.parse(make_nat_doc(["113", "114"]))
    assert sorted(recs) == ["113", "114"]
    r = recs["114"]
    assert sum(r["by_nationality"].values()) == r["total"] == sum(r["by_occupation"].values())
    bad = make_nat_doc(["114"])
    bad["orgdata"][3][0] += 1  # 某國籍總數多 1，與總計對不上
    with pytest.raises(fn.NationalityError):
        fn.parse(bad)


def test_nationality_run_writes_years(tmp_path):
    doc = make_nat_doc(["113", "114"])
    assert fn.run("113", "115", tmp_path, get=lambda u: doc) == ["2024", "2025"]  # 115 年尚未發布
    assert fn.run("113", "114", tmp_path, get=lambda u: doc) == []


def test_nationality_view_national_only_and_latest_year(tmp_path):
    fn.run("113", "114", tmp_path, get=lambda u: make_nat_doc(["113", "114"]))
    nat = residency_real._read_dir(tmp_path)
    view = residency_real.nationality_view(nat, ["2023", "2024", "2025", "2026"])
    assert "2023" not in view  # 沒有不晚於該年的資料
    assert view["2026"]["year"] == 2025  # 當年度用最新一年
    v = view["2025"]
    names = [k for k, _ in v["top"]]
    assert names[-1] == "其他" and "挪威" not in names[:-1] and "無國籍" not in names[:-1]
    assert sum(n for _, n in v["top"] if n) <= v["total"]


def test_moi_get_json_retries_then_explains(monkeypatch):
    import moi_stat
    pages = [(b"<html>maintenance</html>", "text/html"), (b'{"col":[]}', "application/json")]
    monkeypatch.setattr(moi_stat, "get_bytes", lambda url: pages.pop(0))
    monkeypatch.setattr(moi_stat.time, "sleep", lambda s: None)
    assert moi_stat.get_json("u") == {"col": []}
    monkeypatch.setattr(moi_stat, "get_bytes", lambda url: (b"<html>blocked</html>", "text/html"))
    with pytest.raises(moi_stat.MoiError, match="blocked"):
        moi_stat.get_json("u")
