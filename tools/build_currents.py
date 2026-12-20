#!/usr/bin/env python3
"""從中央氣象署「西北太平洋海域 0.25 度網格氣候平均海流」產生網站用的海流底圖資料。

資料集：C-A0090-001（data.gov.tw 166543），政府資料開放授權條款第 1 版。
  說明頁：https://data.gov.tw/dataset/166543
  公開檔案：https://cwaopendata.s3.ap-northeast-1.amazonaws.com/Climate/C-A0090-001.zip
  （氣象資料開放平臺的公開 S3 儲存桶，不需授權碼）

資料包內是 13 組 GeoTIFF：amscclim_{u,v}.tif 為全年平均，mmscclim_{1..12}_{u,v}.tif 為各月平均；
u 為向東、v 為向北的表層流速（m/s），float64、未壓縮、EPSG:4326、RasterPixelIsArea。

這是長期氣候平均，沒有逐年資料，網站只當靜態底圖，不進時間軸。
格式和預期不同就直接失敗，不猜測、不內插補值；無資料的格子輸出 null。

只用標準函式庫。用法：
    python tools/build_currents.py
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import struct
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "currents.json"

ZIP_URL = "https://cwaopendata.s3.ap-northeast-1.amazonaws.com/Climate/C-A0090-001.zip"
USER_AGENT = "EbbFlowTide/1.0 (+https://github.com/Galen-Chu/EbbFlowTide)"

# 裁切範圍（格子邊界，需落在 0.25 度格線上）：涵蓋臺灣海峽、東岸外海的黑潮與巴士海峽北緣
BBOX = (117.5, 20.0, 125.0, 27.5)  # (west, south, east, north)
RES = 0.25
MAX_SPEED = 5.0  # 原檔 valid_max；超過即視為格式錯誤
MONTHS = range(1, 13)

# GeoTIFF 標籤
T_WIDTH, T_HEIGHT, T_BITS, T_COMPRESSION = 256, 257, 258, 259
T_STRIP_OFFSETS, T_SPP, T_ROWS_PER_STRIP, T_STRIP_BYTES = 273, 277, 278, 279
T_PLANAR, T_SAMPLE_FORMAT = 284, 339
T_PIXEL_SCALE, T_TIEPOINT, T_GEOKEYS = 33550, 33922, 34735
TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 11: 4, 12: 8, 16: 8}
TYPE_FMT = {1: "B", 3: "H", 4: "I", 11: "f", 12: "d", 16: "Q"}


class FormatError(ValueError):
    """原始檔格式和預期不同。"""


def _tags(b: bytes) -> dict[int, tuple]:
    if b[:4] != b"II*\x00":
        raise FormatError("不是 little-endian 的標準 TIFF")
    off = struct.unpack_from("<I", b, 4)[0]
    n = struct.unpack_from("<H", b, off)[0]
    tags: dict[int, tuple] = {}
    for i in range(n):
        tag, typ, cnt, raw = struct.unpack_from("<HHI4s", b, off + 2 + 12 * i)
        size = TYPE_SIZE.get(typ, 1) * cnt
        data = raw[:size] if size <= 4 else b[struct.unpack("<I", raw)[0]:struct.unpack("<I", raw)[0] + size]
        if typ in TYPE_FMT:
            tags[tag] = struct.unpack("<%d%s" % (cnt, TYPE_FMT[typ]), data)
        else:
            tags[tag] = (data,)
    return tags


def parse_geotiff(b: bytes) -> dict:
    """讀單波段 float64 GeoTIFF，回傳格網定義與由北到南、由西到東排列的數值。"""
    t = _tags(b)
    need = (T_WIDTH, T_HEIGHT, T_BITS, T_COMPRESSION, T_STRIP_OFFSETS, T_STRIP_BYTES,
            T_SAMPLE_FORMAT, T_PIXEL_SCALE, T_TIEPOINT, T_GEOKEYS)
    missing = [k for k in need if k not in t]
    if missing:
        raise FormatError(f"缺少 TIFF 標籤 {missing}")
    w, h = t[T_WIDTH][0], t[T_HEIGHT][0]
    if t[T_COMPRESSION][0] != 1:
        raise FormatError(f"預期未壓縮，實際 compression={t[T_COMPRESSION][0]}")
    if t[T_BITS][0] != 64 or t[T_SAMPLE_FORMAT][0] != 3:
        raise FormatError("預期 64 位元浮點數")
    if t.get(T_SPP, (1,))[0] != 1 or t.get(T_PLANAR, (1,))[0] != 1:
        raise FormatError("預期單一波段")
    sx, sy = t[T_PIXEL_SCALE][:2]
    if abs(sx - RES) > 1e-9 or abs(sy - RES) > 1e-9:
        raise FormatError(f"預期 {RES} 度網格，實際 {sx}x{sy}")
    i0, j0, _, lon_tie, lat_tie, _ = t[T_TIEPOINT][:6]
    if i0 != 0 or j0 != 0:
        raise FormatError("預期 tiepoint 對齊左上角像素")
    keys = t[T_GEOKEYS]
    geokeys = {keys[k]: keys[k + 3] for k in range(4, 4 + 4 * keys[3], 4) if keys[k + 1] == 0}
    if geokeys.get(2048) != 4326:
        raise FormatError(f"預期 EPSG:4326，實際 {geokeys.get(2048)}")
    # 1=PixelIsArea：tiepoint 是左上像素的角點；2=PixelIsPoint：是中心
    if geokeys.get(1025, 1) == 1:
        lon0, lat0 = lon_tie + RES / 2, lat_tie - RES / 2
    else:
        lon0, lat0 = lon_tie, lat_tie
    raw = b"".join(b[o:o + c] for o, c in zip(t[T_STRIP_OFFSETS], t[T_STRIP_BYTES]))
    if len(raw) < 8 * w * h:
        raise FormatError("像素資料長度不足")
    values = struct.unpack("<%dd" % (w * h), raw[:8 * w * h])
    return {"w": w, "h": h, "lon0": lon0, "lat0": lat0, "values": values}


def subset(grid: dict, bbox=BBOX) -> tuple[dict, list[float]]:
    """取出 bbox 內的格子（格子中心落在範圍內），由北到南、由西到東。"""
    west, south, east, north = bbox
    nx, ny = round((east - west) / RES), round((north - south) / RES)
    lon_first, lat_first = west + RES / 2, north - RES / 2
    ci = round((lon_first - grid["lon0"]) / RES)
    rj = round((grid["lat0"] - lat_first) / RES)
    if abs(grid["lon0"] + ci * RES - lon_first) > 1e-6 or abs(grid["lat0"] - rj * RES - lat_first) > 1e-6:
        raise FormatError("裁切範圍沒有對齊原始格網")
    if ci < 0 or rj < 0 or ci + nx > grid["w"] or rj + ny > grid["h"]:
        raise FormatError("裁切範圍超出原始資料")
    out = [grid["values"][(rj + j) * grid["w"] + ci + i] for j in range(ny) for i in range(nx)]
    return {"lon0": lon_first, "lat0": lat_first, "dx": RES, "dy": RES, "nx": nx, "ny": ny}, out


def to_cm(values: list[float]) -> list[int | None]:
    """m/s 換成整數 cm/s；NaN 為 null。"""
    out: list[int | None] = []
    for v in values:
        if math.isnan(v):
            out.append(None)
            continue
        if abs(v) > MAX_SPEED:
            raise FormatError(f"流速 {v} m/s 超出合理範圍")
        out.append(round(v * 100))
    return out


def field_names(key: int) -> tuple[str, str]:
    base = "scclim/amscclim" if key == 0 else f"scclim/mmscclim_{key}"
    return f"{base}_u.tif", f"{base}_v.tif"


def build_payload(zip_bytes: bytes, built: str | None = None) -> dict:
    zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    names = set(zf.namelist())
    fields: dict[str, dict] = {}
    grid_def = None
    for key in [0, *MONTHS]:
        uname, vname = field_names(key)
        for n in (uname, vname):
            if n not in names:
                raise FormatError(f"資料包缺少 {n}")
        gdef_u, u = subset(parse_geotiff(zf.read(uname)))
        gdef_v, v = subset(parse_geotiff(zf.read(vname)))
        if gdef_u != gdef_v or (grid_def and gdef_u != grid_def):
            raise FormatError("各檔格網不一致")
        grid_def = gdef_u
        uc, vc = to_cm(u), to_cm(v)
        # u、v 只有一個有值時視為無資料，避免畫出單一分量的假流向
        both = [a is not None and b is not None for a, b in zip(uc, vc)]
        fields[str(key)] = {"u": [a if ok else None for a, ok in zip(uc, both)],
                            "v": [b if ok else None for b, ok in zip(vc, both)]}
    return {
        "grid": grid_def,
        "unit": "cm/s",
        "fields": fields,
        "note": "0 為全年平均，1–12 為各月平均；u 向東、v 向北；null 為無資料（陸地或觀測不足）",
        "source": {
            "name": "西北太平洋海域 0.25 度網格氣候平均海流",
            "name_en": "Northwest Pacific 0.25° Climatological Surface Currents",
            "dataset_id": "C-A0090-001",
            "agency": "交通部中央氣象署",
            "agency_en": "Central Weather Administration",
            "url": "https://data.gov.tw/dataset/166543",
            "file": ZIP_URL,
            "license": "政府資料開放授權條款第 1 版",
        },
        "zip_sha256": hashlib.sha256(zip_bytes).hexdigest(),
        "built": built or date.today().isoformat(),
    }


def download(url: str = ZIP_URL, retries: int = 3) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == retries - 1:
                raise RuntimeError(f"無法下載 {url}: {exc}") from exc
            time.sleep(2 * (attempt + 1))
    raise AssertionError("unreachable")


def main() -> None:
    zip_bytes = download()
    payload = build_payload(zip_bytes)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text(text + "\n", encoding="utf-8")
    g = payload["grid"]
    print(f"wrote {OUT} ({len(text.encode()) / 1024:.1f} KB, {g['nx']}x{g['ny']} cells, "
          f"zip {len(zip_bytes) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
