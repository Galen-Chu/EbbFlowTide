"""驗證靜態 20 公尺 DTM 山影底圖的中繼資料與雜湊完整性。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "site" / "data" / "hillshade.webp"
META = ROOT / "site" / "data" / "hillshade.json"


def test_hillshade_assets_exist_and_match_sha256():
    assert IMG.is_file(), "缺少 site/data/hillshade.webp"
    assert META.is_file(), "缺少 site/data/hillshade.json"
    meta = json.loads(META.read_text(encoding="utf-8"))
    west, south, east, north = meta["bounds"]
    assert 119.0 <= west < east <= 123.0
    assert 21.0 <= south < north <= 26.0
    assert meta["projection"] == "EPSG:3857"
    assert meta["width"] > 0 and meta["height"] > 0
    assert meta["source"]["agency"] == "內政部國土測繪中心"
    digest = hashlib.sha256(IMG.read_bytes()).hexdigest()
    assert meta["sha256"] == digest
    # 控制檔案體積（靜態底圖維持輕量，不影響網站效能）
    assert IMG.stat().st_size < 120 * 1024
