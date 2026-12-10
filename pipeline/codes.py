"""縣市代碼對照。

戶政資料的「區域別代碼」為 11 碼：縣市 5 碼 + 鄉鎮市區 3 碼 + 村里 3 碼，
其中前 5 碼與地圖邊界（taiwan-atlas）的 COUNTYCODE 相同。
地圖與前端使用單一字母的 COUNTYID。
"""
from __future__ import annotations

# (戶政縣市代碼 5 碼, 地圖 COUNTYID, 正式名稱)
COUNTIES: list[tuple[str, str, str]] = [
    ("63000", "A", "臺北市"), ("65000", "F", "新北市"), ("10017", "C", "基隆市"),
    ("68000", "H", "桃園市"), ("10018", "O", "新竹市"), ("10004", "J", "新竹縣"),
    ("10005", "K", "苗栗縣"), ("66000", "B", "臺中市"), ("10007", "N", "彰化縣"),
    ("10008", "M", "南投縣"), ("10009", "P", "雲林縣"), ("10020", "I", "嘉義市"),
    ("10010", "Q", "嘉義縣"), ("67000", "D", "臺南市"), ("64000", "E", "高雄市"),
    ("10013", "T", "屏東縣"), ("10002", "G", "宜蘭縣"), ("10015", "U", "花蓮縣"),
    ("10014", "V", "臺東縣"), ("10016", "X", "澎湖縣"), ("09020", "W", "金門縣"),
    ("09007", "Z", "連江縣"),
]

BY_CODE = {code: cid for code, cid, _ in COUNTIES}
BY_NAME = {name: cid for _, cid, name in COUNTIES}
NAME_OF = {cid: name for _, cid, name in COUNTIES}


# 戶政統計的鄉鎮代碼曾把同一行政區按戶政事務所拆成兩碼；2020 年 3 月起才與地圖 TOWNCODE 一致。
# 期別檔保留官方代碼，建置網站時才併回現行行政區。
TOWN_MERGE = {
    "64000051": "64000050", "64000052": "64000050",  # 高雄市三民區（2020 年 2 月以前分兩碼）
    "64000121": "64000120", "64000122": "64000120",  # 高雄市鳳山區（同上）
}


def normalize_name(name: str) -> str:
    """統一「台／臺」並去除空白。"""
    return name.strip().replace("台", "臺")


def normalize_area_code(area_code: str) -> str:
    """補回被去掉的開頭 0。

    112 年 8 月等較早的檔案中，金門（09020）、連江（09007）的代碼少了開頭的 0，
    變成 10 碼。只處理「10 碼且以 9 開頭」這一種已知情況，其他長度一律交給呼叫端報錯。
    """
    code = area_code.strip()
    if len(code) == 10 and code.isdigit() and code.startswith("9"):
        return "0" + code
    return code


def county_from_area_code(area_code: str) -> str:
    """11 碼區域別代碼 → COUNTYID。不認得就拋出例外，不猜。"""
    code = normalize_area_code(area_code)
    if len(code) != 11 or not code.isdigit():
        raise ValueError(f"區域別代碼格式不符（應為 11 碼數字）：{area_code!r}")
    try:
        return BY_CODE[code[:5]]
    except KeyError:
        raise ValueError(f"未知的縣市代碼：{code[:5]}（來自 {area_code}）") from None


def county_from_name(name: str) -> str:
    try:
        return BY_NAME[normalize_name(name)]
    except KeyError:
        raise ValueError(f"未知的縣市名稱：{name!r}") from None


def roc_yyymm_to_iso(yyymm: str) -> str:
    """民國年月（如 11505）→ 西元 YYYY-MM（如 2026-05）。"""
    s = yyymm.strip()
    if len(s) != 5 or not s.isdigit() or not 1 <= int(s[3:]) <= 12:
        raise ValueError(f"統計年月格式不符：{yyymm!r}")
    return f"{int(s[:3]) + 1911:04d}-{s[3:]}"
