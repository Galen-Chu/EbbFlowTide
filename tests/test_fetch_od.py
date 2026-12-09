import json
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import fetch_od  # noqa: E402

HEADER = "統計年月,區域別代碼,區域別,村里名稱,性別,遷入地,人數\n"


def test_period_ranges():
    assert fetch_od.roc_periods("11211", "11302") == ["11211", "11212", "11301", "11302"]
    assert fetch_od.recent_periods(date(2026, 1, 20)) == ["11410", "11411", "11412"]
    with pytest.raises(ValueError):
        fetch_od.roc_periods("11505", "11501")


def test_urls_from_json_any_shape():
    doc = {"result": {"distribution": [
        {"resourceDescription": "11505各直轄市、縣(市)間遷徙人口數按性別分", "resourceDownloadUrl": "https://x.example/dl?id=1"},
        {"desc": "說明文件", "url": "https://x.example/readme"},
        {"title": "某資料", "link": "https://x.example/opendata11208M100.csv"},
    ]}}
    assert fetch_od.urls_from_json(doc) == {
        "11505": "https://x.example/dl?id=1",
        "11208": "https://x.example/opendata11208M100.csv",
    }


def test_urls_from_html_period_in_href_or_nearby_text():
    page = """
    <li><span>11301各直轄市、縣(市)間遷徙人口數按性別分</span> <a href="/download/abc">CSV</a></li>
    <li><a href="https://y.example/files/opendata11505M100.csv">下載</a></li>
    <a href="/about">關於</a>
    """
    got = fetch_od.urls_from_html(page, "https://y.example/dataset/1")
    assert got == {"11301": "https://y.example/download/abc", "11505": "https://y.example/files/opendata11505M100.csv"}


def _csv(tmp_path, yyymm, rows, name=None):
    p = tmp_path / (name or f"src{yyymm}.csv")
    p.write_text("﻿" + HEADER + "".join(r + "\n" for r in rows), encoding="utf-8")
    return p.as_uri()


def _setup(tmp_path, monkeypatch, urls):
    manual = tmp_path / "od_urls.json"
    manual.write_text(json.dumps(urls), encoding="utf-8")
    monkeypatch.setattr(fetch_od, "MANUAL_URLS", manual)
    monkeypatch.setattr(fetch_od, "CATALOGS", [])
    monkeypatch.setattr(fetch_od, "DOWNLOAD_PAUSE_SEC", 0)
    out = tmp_path / "out"
    return out


ROWS_11505 = ["11505,63000010001,臺北市松山區,某里,男,新北市,3", "11505,63000010001,臺北市松山區,某里,女,新北市,2"]


def test_fetch_writes_period_file_and_skips_existing(tmp_path, monkeypatch):
    out = _setup(tmp_path, monkeypatch, {"11505": _csv(tmp_path, "11505", ROWS_11505)})
    assert fetch_od.main(["--start", "11504", "--end", "11505", "--out-dir", str(out)]) == 0
    rec = json.loads((out / "2026-05.json").read_text(encoding="utf-8"))
    assert rec["od"] == {"A": {"F": 5}} and rec["total"] == 5 and len(rec["sha256"]) == 64
    assert not (out / "2026-04.json").exists()  # 11504 找不到網址 → 尚未發布，不算失敗
    mtime = (out / "2026-05.json").stat().st_mtime_ns
    assert fetch_od.main(["--start", "11505", "--out-dir", str(out)]) == 0
    assert (out / "2026-05.json").stat().st_mtime_ns == mtime  # 已存在 → 略過


def test_one_bad_period_writes_nothing(tmp_path, monkeypatch):
    bad = _csv(tmp_path, "11506", ["11506,63000010001,臺北市松山區,某里,男,火星市,1", "11506,63000010001,臺北市松山區,某里,女,新北市,1"])
    out = _setup(tmp_path, monkeypatch, {"11505": _csv(tmp_path, "11505", ROWS_11505), "11506": bad})
    assert fetch_od.main(["--start", "11505", "--end", "11506", "--out-dir", str(out)]) == 1
    assert not list(out.glob("*.json"))


def test_rejects_file_whose_period_differs_from_url_period(tmp_path, monkeypatch):
    out = _setup(tmp_path, monkeypatch, {"11506": _csv(tmp_path, "11505", ROWS_11505, name="wrong.csv")})
    assert fetch_od.main(["--start", "11506", "--out-dir", str(out)]) == 1


def test_max_periods_caps_batch(tmp_path, monkeypatch):
    urls = {}
    for ym in ["11501", "11502", "11503"]:
        rows = [f"{ym},63000010001,臺北市松山區,某里,男,新北市,1", f"{ym},63000010001,臺北市松山區,某里,女,新北市,1"]
        urls[ym] = _csv(tmp_path, ym, rows)
    out = _setup(tmp_path, monkeypatch, urls)
    assert fetch_od.main(["--start", "11501", "--end", "11503", "--max-periods", "2", "--out-dir", str(out)]) == 0
    assert sorted(f.name for f in out.glob("*.json")) == ["2026-01.json", "2026-02.json"]
