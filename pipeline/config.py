"""島流 資料管線設定。

所有「能公開到什麼粒度」的規則都集中在這裡，由程式強制執行，
不靠發布前人工檢查。改規則 = 改這個檔案 + code review。
"""

# ---- 隱私 / 社群安全規則 -------------------------------------------------
# 任何格子（cell）數值小於此門檻就不公開，改為 None 並在前端顯示「<10」
SMALL_CELL_THRESHOLD = 10

# 各資料層允許公開的最細行政層級
#   county = 直轄市/縣市, town = 鄉鎮市區, village = 村里
MAX_GRANULARITY = {
    "domestic_migration": "town",      # 國內戶籍遷徙：可到鄉鎮
    "international_migration": "county",  # 國際遷入遷出：只到縣市
    "foreign_residents": "county",     # 外來人口居留：只到縣市
    "foreign_by_nationality": "nation",  # 依國籍細分：只給全國總量
    "overstay": "nation",              # 逾期居留：只給全國趨勢，不上地圖
    "signaling_population": "town",    # 電信信令日夜人口：鄉鎮
}

# OD 流量在前端只畫前 N 條，避免把小流量放大成可辨識的個案
MAX_ARCS_PER_VIEW = 40

# ---- 資料來源 -----------------------------------------------------------
SOURCES = {
    # 戶政司 現住人口遷入、遷出登記統計（村里，按月）。yyymm = 民國年月，例 11409
    "ris_inout_village": "https://www.ris.gov.tw/rs-opendata/api/v1/datastore/ODRP011/{yyymm}",
    # 各直轄市、縣(市)間遷徙人口數按性別分（data.gov.tw 168209）
    # 資源下載網址會隨月份變動，請到資料集頁面複製最新 CSV 連結填入
    "county_od_page": "https://data.gov.tw/dataset/168209",
    "county_od_csv": None,
    # 外來人口在臺居留人數─按區域別、性別分（data.gov.tw 14372）
    "foreign_residents_page": "https://data.gov.tw/dataset/14372",
    # 全國各縣市 / 鄉鎮 電信信令人口統計（夜間停留、日間活動、旅次）
    "signaling_county_night": "https://data.gov.tw/dataset/160179",
    "signaling_town_night": "https://data.gov.tw/dataset/162908",
    "signaling_county_day": "https://data.gov.tw/dataset/160180",
}

# 國內遷徙的資料異常註記（人工撰寫，顯示在網站對應年份）。修改需經 review。
MIGRATION_NOTES = {
    "2023": "只有 8 到 12 月的資料（官方縣市間遷徙統計自 2023 年 8 月起公布）。",
    "2025": "2 月、3 月、5 月的遷徙量遠高於其他月份（3 月達 81,742 人次），原因尚待查明，全年數字因此偏高。",
    "2026": "目前只到 11 月。10 月、11 月的遷徙量為各期最低，11 月起官方檔案格式也有變動，原因尚待查明。",
}

LICENSE_NOTE ="資料來源：內政部、內政部移民署，依政府資料開放授權條款第1版使用。"
