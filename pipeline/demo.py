"""示意資料產生器（沒有網路或還沒接真實資料時使用）。

產出的數字是「重力模型 + 趨勢假設」算出來的，人口規模取約略量級，
用來驗證前端與管線，**不是官方統計，不可引用**。
"""
from __future__ import annotations

import math
import random

# id = 內政部縣市代碼字母（與 taiwan-atlas 的 COUNTYID 相同）
# pop：約略人口（萬人），lon/lat：約略中心，trend：每 10 年吸引力變化（示意）
COUNTIES = [
    ("A", "臺北市", 248, 121.56, 25.06, -0.35), ("F", "新北市", 404, 121.55, 24.95, 0.05),
    ("C", "基隆市", 36, 121.72, 25.12, -0.25), ("H", "桃園市", 233, 121.25, 24.93, 0.40),
    ("O", "新竹市", 46, 120.96, 24.80, 0.15), ("J", "新竹縣", 59, 121.10, 24.75, 0.45),
    ("K", "苗栗縣", 53, 120.90, 24.50, -0.10), ("B", "臺中市", 285, 120.70, 24.18, 0.30),
    ("N", "彰化縣", 124, 120.48, 24.00, -0.10), ("M", "南投縣", 48, 120.85, 23.85, -0.20),
    ("P", "雲林縣", 66, 120.40, 23.70, -0.20), ("I", "嘉義市", 26, 120.45, 23.48, -0.05),
    ("Q", "嘉義縣", 48, 120.35, 23.45, -0.20), ("D", "臺南市", 185, 120.25, 23.05, 0.15),
    ("E", "高雄市", 273, 120.40, 22.70, 0.00), ("T", "屏東縣", 79, 120.60, 22.50, -0.20),
    ("G", "宜蘭縣", 45, 121.70, 24.65, 0.05), ("U", "花蓮縣", 32, 121.45, 23.75, -0.10),
    ("V", "臺東縣", 21, 121.10, 22.85, -0.10), ("X", "澎湖縣", 11, 119.60, 23.57, 0.00),
    ("W", "金門縣", 14, 118.35, 24.44, 0.05), ("Z", "連江縣", 1.4, 119.95, 26.16, 0.00),
]
YEARS = list(range(2015, 2026))
PAIR_BOOST = {("A", "F"): 3.0, ("F", "A"): 3.0, ("O", "J"): 2.2, ("J", "O"): 2.2,
              ("I", "Q"): 2.0, ("Q", "I"): 2.0, ("F", "C"): 1.6, ("C", "F"): 1.6,
              ("F", "H"): 1.5, ("H", "F"): 1.4, ("A", "H"): 1.2}
FOREIGN_BASE = dict(H=140, B=125, F=120, N=70, D=70, E=70, A=55, J=40, K=35, P=30, T=30,
                    O=20, Q=20, M=15, G=15, C=8, U=7, I=6, V=4, X=3, W=3, Z=0.6)  # 千人
DAY_RATIO = dict(A=1.18, O=1.08, I=1.10, F=0.93, C=0.92, J=1.03, Q=0.94, N=0.97, K=0.98,
                 M=0.98, P=0.97, T=0.97)


def dist_km(a, b):
    dx = (a[3] - b[3]) * 101
    dy = (a[4] - b[4]) * 111
    return max(math.hypot(dx, dy), 12)


def make(seed: int = 7) -> dict:
    rnd = random.Random(seed)
    od, foreign, nationality = {}, {}, {}
    for y in YEARS:
        t = (y - 2015) / 10
        raw = {}
        for o in COUNTIES:
            for d in COUNTIES:
                if o[0] == d[0]:
                    continue
                pull = math.exp(d[5] * t * 0.9) * math.exp(-o[5] * 0.15)
                g = (o[2] ** 0.85) * (d[2] ** 0.85) / dist_km(o, d) ** 1.5 * pull
                g *= PAIR_BOOST.get((o[0], d[0]), 1.0) * rnd.uniform(0.92, 1.08)
                raw[(o[0], d[0])] = g
        scale = 520_000 / sum(raw.values())  # 全年跨縣市遷徙約 52 萬人（示意量級）
        od[y] = {}
        for (o, d), g in raw.items():
            od[y].setdefault(o, {})[d] = round(g * scale)

        growth = 1 + 0.42 * t + rnd.uniform(-0.02, 0.02)
        foreign[y] = {}
        for cid, base in FOREIGN_BASE.items():
            total = round(base * 1000 * growth * rnd.uniform(0.97, 1.03))
            parts = {
                "外國人": round(total * 0.905),
                "大陸地區人民": round(total * 0.05),
                "香港澳門居民": round(total * 0.033),
                "無戶籍國民": round(total * 0.012),
            }
            foreign[y][cid] = {"total": total, "parts": parts}
        nat_total = sum(v["total"] for v in foreign[y].values())
        mix = {"印尼": 0.31, "越南": 0.30, "菲律賓": 0.17, "泰國": 0.08, "其他": 0.14}
        mix["越南"] += 0.03 * t
        mix["印尼"] -= 0.03 * t
        nationality[y] = {k: round(nat_total * v) for k, v in mix.items()}

    tide = {}
    for c in COUNTIES:
        night = round(c[2] * 10_000)
        day = round(night * DAY_RATIO.get(c[0], 1.0))
        trips = [round(night * f * rnd.uniform(0.9, 1.1)) for f in (0.42, 0.21, 0.33, 0.27)]
        tide[c[0]] = {"night": night, "day": day, "trips": trips}

    return {
        "counties": [{"id": c[0], "name": c[1], "pop": round(c[2] * 10_000)} for c in COUNTIES],
        "years": YEARS, "od": od, "foreign": foreign, "nationality": nationality, "tide": tide,
    }
