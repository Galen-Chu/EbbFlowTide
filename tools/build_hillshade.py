#!/usr/bin/env python3
"""從內政部國土測繪中心 WMTS（20 公尺網格 DTM 陰影圖 MOI_HILLSHADE）產生靜態山影底圖。

只產生靜態底圖供前端選擇性疊加（不做跨版本高程相減），以維持純靜態架構、
零執行期外部連線與 Lighthouse 效能門檻。

相依套件：Pillow（離線產圖工具，不在資料管線或網站執行期使用）。

用法：
    python3 tools/build_hillshade.py
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_IMG = ROOT / "site" / "data" / "hillshade.webp"
OUT_META = ROOT / "site" / "data" / "hillshade.json"

TILE_URL = "https://wmts.nlsc.gov.tw/wmts/MOI_HILLSHADE/default/GoogleMapsCompatible/{z}/{y}/{x}"
USER_AGENT = "EbbFlowTide/1.0 (+https://github.com/Galen-Chu/EbbFlowTide)"

# 臺灣本島與鄰近離島（龜山島、綠島、蘭嶼、小琉球）範圍（WGS84；對應 d3.geoMercator 主圖）
ZOOM = 9
BBOX = (119.95, 21.85, 122.05, 25.35)  # (west, south, east, north)
MAX_HEIGHT = 1100
WEBP_QUALITY = 76
REQUEST_DELAY_SEC = 0.15


def lon_to_x(lon: float, z: int) -> float:
    return (lon + 180.0) / 360.0 * (2**z)


def lat_to_y(lat: float, z: int) -> float:
    rad = math.radians(lat)
    return (1.0 - math.asinh(math.tan(rad)) / math.pi) / 2.0 * (2**z)


def x_to_lon(x: float, z: int) -> float:
    return x / (2**z) * 360.0 - 180.0


def y_to_lat(y: float, z: int) -> float:
    return math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * y / (2**z)))))


def fetch_tile(z: int, x: int, y: int, retries: int = 3) -> Image.Image:
    url = TILE_URL.format(z=z, x=x, y=y)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return Image.open(io.BytesIO(resp.read())).convert("RGBA")
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == retries - 1:
                raise RuntimeError(f"無法下載圖磚 {url}: {exc}") from exc
            time.sleep(1.5 * (attempt + 1))
    raise AssertionError("unreachable")


def build() -> None:
    west, south, east, north = BBOX
    x0_f, x1_f = lon_to_x(west, ZOOM), lon_to_x(east, ZOOM)
    y0_f, y1_f = lat_to_y(north, ZOOM), lat_to_y(south, ZOOM)
    tx0, tx1 = math.floor(x0_f), math.floor(x1_f)
    ty0, ty1 = math.floor(y0_f), math.floor(y1_f)

    cols = tx1 - tx0 + 1
    rows = ty1 - ty0 + 1
    canvas = Image.new("RGBA", (cols * 256, rows * 256), (255, 255, 255, 0))
    total = cols * rows
    fetched = 0
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            tile = fetch_tile(ZOOM, tx, ty)
            canvas.paste(tile, ((tx - tx0) * 256, (ty - ty0) * 256))
            fetched += 1
            if fetched < total:
                time.sleep(REQUEST_DELAY_SEC)

    # 依精確像素裁切並反算實際裁切後的 Web Mercator / WGS84 邊界
    px0 = int(round((x0_f - tx0) * 256))
    px1 = int(round((x1_f - tx0) * 256))
    py0 = int(round((y0_f - ty0) * 256))
    py1 = int(round((y1_f - ty0) * 256))
    cropped = canvas.crop((px0, py0, px1, py1))

    exact_west = x_to_lon(tx0 + px0 / 256.0, ZOOM)
    exact_east = x_to_lon(tx0 + px1 / 256.0, ZOOM)
    exact_north = y_to_lat(ty0 + py0 / 256.0, ZOOM)
    exact_south = y_to_lat(ty0 + py1 / 256.0, ZOOM)

    # 透明海域補白，並適度提亮平原灰階（~180 → ~230），讓 multiply 混色下
    # 平原區維持縣市色塊原色、山脈稜線與峽谷仍保有清晰立體感。
    white_bg = Image.new("RGBA", cropped.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(white_bg, cropped).convert("L")
    flat = flat.point(lambda v: min(255, round(v * 1.28)))

    if flat.height > MAX_HEIGHT:
        new_w = round(flat.width * MAX_HEIGHT / flat.height)
        flat = flat.resize((new_w, MAX_HEIGHT), Image.Resampling.LANCZOS)

    OUT_IMG.parent.mkdir(parents=True, exist_ok=True)
    flat.save(OUT_IMG, format="WEBP", quality=WEBP_QUALITY, method=6)

    sha256 = hashlib.sha256(OUT_IMG.read_bytes()).hexdigest()
    meta = {
        "bounds": [
            round(exact_west, 6),
            round(exact_south, 6),
            round(exact_east, 6),
            round(exact_north, 6),
        ],
        "width": flat.width,
        "height": flat.height,
        "zoom": ZOOM,
        "projection": "EPSG:3857",
        "source": {
            "name": "內政部 20 公尺網格數值地形模型陰影圖（MOI_HILLSHADE）",
            "name_en": "MOI 20m DTM Hillshade (MOI_HILLSHADE)",
            "agency": "內政部國土測繪中心",
            "agency_en": "National Land Surveying and Mapping Center, MOI",
            "url": "https://data.gov.tw/dataset/35430",
            "wmts": "https://wmts.nlsc.gov.tw/wmts",
            "license": "政府資料開放授權條款第 1 版",
        },
        "built": date.today().isoformat(),
        "sha256": sha256,
    }
    OUT_META.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"wrote {OUT_IMG} ({OUT_IMG.stat().st_size / 1024:.1f} KB, {flat.width}x{flat.height}) "
        f"and {OUT_META} from {total} WMTS tiles"
    )


if __name__ == "__main__":
    build()
