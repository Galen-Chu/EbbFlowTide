"""海流底圖：GeoTIFF 解析、裁切換算，以及已提交的 site/data/currents.json 結構與合理性。"""
from __future__ import annotations

import importlib.util
import io
import json
import math
import struct
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "currents.json"

_spec = importlib.util.spec_from_file_location("build_currents", ROOT / "tools" / "build_currents.py")
bc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bc)


def make_tiff(w: int, h: int, values, *, lon_tie=99.75, lat_tie=55.0, res=0.25,
              compression=1, bits=64, raster_type=1, epsg=4326) -> bytes:
    """產生最小的單波段 float64 GeoTIFF（每列一個 strip），格式同氣象署原檔。"""
    pix = struct.pack("<%dd" % (w * h), *values)
    geokeys = (1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, raster_type, 2048, 0, 1, epsg)
    entries = []  # (tag, type, count, payload bytes)
    entries.append((256, 3, 1, struct.pack("<H", w)))
    entries.append((257, 3, 1, struct.pack("<H", h)))
    entries.append((258, 3, 1, struct.pack("<H", bits)))
    entries.append((259, 3, 1, struct.pack("<H", compression)))
    entries.append((273, 4, h, None))  # 之後填入
    entries.append((277, 3, 1, struct.pack("<H", 1)))
    entries.append((278, 3, 1, struct.pack("<H", 1)))
    entries.append((279, 4, h, struct.pack("<%dI" % h, *([8 * w] * h))))
    entries.append((284, 3, 1, struct.pack("<H", 1)))
    entries.append((339, 3, 1, struct.pack("<H", 3)))
    entries.append((33550, 12, 3, struct.pack("<3d", res, res, 0.0)))
    entries.append((33922, 12, 6, struct.pack("<6d", 0, 0, 0, lon_tie, lat_tie, 0)))
    entries.append((34735, 3, len(geokeys), struct.pack("<%dH" % len(geokeys), *geokeys)))
    n = len(entries)
    ifd_size = 2 + 12 * n + 4
    extra_at = 8 + ifd_size
    blobs = b""
    pix_at = None
    # 先排好額外資料位置，像素放最後
    sizes = {}
    for tag, typ, cnt, payload in entries:
        size = bc.TYPE_SIZE[typ] * cnt
        sizes[tag] = size
    cursor = extra_at
    places = {}
    for tag, typ, cnt, payload in entries:
        if sizes[tag] > 4:
            places[tag] = cursor
            cursor += sizes[tag]
    pix_at = cursor
    offsets = struct.pack("<%dI" % h, *[pix_at + 8 * w * r for r in range(h)])
    ifd = struct.pack("<H", n)
    for tag, typ, cnt, payload in entries:
        if tag == 273:
            payload = offsets
        if sizes[tag] > 4:
            ifd += struct.pack("<HHII", tag, typ, cnt, places[tag])
            blobs += payload
        else:
            ifd += struct.pack("<HHI", tag, typ, cnt) + payload.ljust(4, b"\x00")
    ifd += b"\x00\x00\x00\x00"
    return b"II*\x00" + struct.pack("<I", 8) + ifd + blobs + pix


# 合成格網：西北角 (117.5, 27.5)，涵蓋整個 BBOX 再往外多一格
W_LON, N_LAT = 117.25, 27.75
NX, NY = 32, 32


def synthetic_values(fill):
    vals = []
    for j in range(NY):
        for i in range(NX):
            lon = W_LON + 0.125 + i * 0.25
            lat = N_LAT - 0.125 - j * 0.25
            vals.append(fill(lon, lat))
    return vals


def test_parse_geotiff_reads_grid_and_cell_centers():
    vals = [float(i) for i in range(6)]
    g = bc.parse_geotiff(make_tiff(3, 2, vals, lon_tie=100.0, lat_tie=30.0))
    assert (g["w"], g["h"]) == (3, 2)
    assert g["lon0"] == pytest.approx(100.125) and g["lat0"] == pytest.approx(29.875)
    assert list(g["values"]) == vals


def test_parse_geotiff_pixel_is_point_uses_tiepoint_as_center():
    g = bc.parse_geotiff(make_tiff(2, 2, [0.0] * 4, lon_tie=100.0, lat_tie=30.0, raster_type=2))
    assert g["lon0"] == pytest.approx(100.0) and g["lat0"] == pytest.approx(30.0)


@pytest.mark.parametrize("kw,msg", [
    ({"compression": 5}, "未壓縮"),
    ({"res": 0.5}, "網格"),
    ({"epsg": 3857}, "4326"),
])
def test_parse_geotiff_rejects_unexpected_format(kw, msg):
    with pytest.raises(bc.FormatError, match=msg):
        bc.parse_geotiff(make_tiff(2, 2, [0.0] * 4, **kw))


def test_subset_picks_cells_inside_bbox_north_to_south():
    tif = make_tiff(NX, NY, synthetic_values(lambda lon, lat: lon * 1000 + lat), lon_tie=W_LON, lat_tie=N_LAT)
    gdef, out = bc.subset(bc.parse_geotiff(tif))
    west, south, east, north = bc.BBOX
    assert gdef["nx"] == round((east - west) / 0.25) and gdef["ny"] == round((north - south) / 0.25)
    assert gdef["lon0"] == pytest.approx(west + 0.125) and gdef["lat0"] == pytest.approx(north - 0.125)
    assert out[0] == pytest.approx((west + 0.125) * 1000 + north - 0.125)
    last = (east - 0.125) * 1000 + south + 0.125
    assert out[-1] == pytest.approx(last)


def test_subset_rejects_bbox_outside_source():
    tif = make_tiff(4, 4, [0.0] * 16, lon_tie=120.0, lat_tie=24.0)
    with pytest.raises(bc.FormatError, match="超出"):
        bc.subset(bc.parse_geotiff(tif))


def test_to_cm_rounds_and_keeps_nan_as_null():
    assert bc.to_cm([0.123, -0.456, float("nan")]) == [12, -46, None]
    with pytest.raises(bc.FormatError):
        bc.to_cm([6.0])


def synthetic_zip(u_fill, v_fill, drop=None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for key in [0, *range(1, 13)]:
            un, vn = bc.field_names(key)
            for name, fill in ((un, u_fill), (vn, v_fill)):
                if name == drop:
                    continue
                z.writestr(name, make_tiff(NX, NY, synthetic_values(fill), lon_tie=W_LON, lat_tie=N_LAT))
    return buf.getvalue()


def test_build_payload_shape_and_single_component_masked():
    nan = float("nan")
    # 東經 121 度以西 u 有值但 v 無資料：兩個分量都要變成 null
    payload = bc.build_payload(
        synthetic_zip(lambda lon, lat: 0.5, lambda lon, lat: nan if lon < 121 else 1.0), built="2026-12-20")
    assert set(payload["fields"]) == {str(k) for k in range(13)}
    g = payload["grid"]
    for f in payload["fields"].values():
        assert len(f["u"]) == len(f["v"]) == g["nx"] * g["ny"]
    f = payload["fields"]["0"]
    west_idx = 0  # 117.625E
    east_idx = g["nx"] - 1  # 124.875E
    assert f["u"][west_idx] is None and f["v"][west_idx] is None
    assert (f["u"][east_idx], f["v"][east_idx]) == (50, 100)
    assert payload["unit"] == "cm/s" and payload["built"] == "2026-12-20"
    assert len(payload["zip_sha256"]) == 64


def test_build_payload_requires_every_month():
    with pytest.raises(bc.FormatError, match="mmscclim_7_v"):
        bc.build_payload(synthetic_zip(lambda lo, la: 0.1, lambda lo, la: 0.1, drop="scclim/mmscclim_7_v.tif"))


# ---- 已提交的網站資料 ----

def load_out() -> dict:
    assert OUT.is_file(), "缺少 site/data/currents.json，請執行 python tools/build_currents.py"
    return json.loads(OUT.read_text(encoding="utf-8"))


def test_currents_json_structure_and_size():
    d = load_out()
    g = d["grid"]
    assert g["dx"] == g["dy"] == 0.25
    assert set(d["fields"]) == {str(k) for k in range(13)}
    for f in d["fields"].values():
        assert len(f["u"]) == len(f["v"]) == g["nx"] * g["ny"]
        assert all((a is None) == (b is None) for a, b in zip(f["u"], f["v"]))
        assert all(abs(a) <= 500 for a in f["u"] if a is not None)
    assert d["source"]["dataset_id"] == "C-A0090-001"
    assert d["source"]["agency"] == "交通部中央氣象署"
    # 網站只在開啟海流時延遲載入；體積維持輕量
    assert OUT.stat().st_size < 120 * 1024


def test_currents_cover_the_expanded_map_view():
    """前端開啟海流時的地圖範圍（app.js 的 SEA_VIEW）必須落在資料範圍內。"""
    g = load_out()["grid"]
    west, north = g["lon0"] - 0.125, g["lat0"] + 0.125
    east, south = west + g["nx"] * 0.25, north - g["ny"] * 0.25
    app = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    import re
    m = re.search(r"SEA_VIEW=\[([\d.]+),([\d.]+),([\d.]+),([\d.]+)\]", app)
    assert m, "app.js 找不到 SEA_VIEW"
    vw, vs, ve, vn = map(float, m.groups())
    assert west <= vw < ve <= east and south <= vs < vn <= north


def test_kuroshio_flows_north_off_east_taiwan():
    """合理性：全年平均最快的流在臺灣東方外海，且往北（黑潮）。"""
    d = load_out()
    g, f = d["grid"], d["fields"]["0"]
    best = max(((math.hypot(u, v), i) for i, (u, v) in enumerate(zip(f["u"], f["v"])) if u is not None))
    speed, idx = best
    lon = g["lon0"] + (idx % g["nx"]) * g["dx"]
    lat = g["lat0"] - (idx // g["nx"]) * g["dy"]
    assert 121.0 <= lon <= 123.5 and 21.5 <= lat <= 25.5, (lon, lat)
    assert f["v"][idx] > 0 and 50 <= speed <= 200
