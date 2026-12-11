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
    "foreign_by_status": "nation",     # 依身分別（外國人、中國大陸地區人民…）細分：只給全國總量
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
    "2024": "9 至 11 月各類國內遷徙都偏高，2025 年 2、3、5 月更高；兩段時間都在房屋稅差別稅率 2.0 上路前後。",
    "2025": "2、3、5 月遷徙量異常高，主要是臺北市遷往新北市、桃園市。"
            "推測與房屋稅差別稅率 2.0 有關：自住優惠稅率須在 3 月 24 日前設籍（後延至 6 月 2 日），"
            "不少屋主因此遷移戶籍。戶籍遷徙不一定等於實際搬家。",
    "2026": "全年明顯偏低，跨縣市、縣市內跨鄉鎮與同鄉鎮住址變更都少了兩到三成，自國外遷入與初設戶籍則正常。"
            "2024 到 2026 三年平均的跨縣市遷徙與 2018 到 2023 年平均幾乎相同，"
            "推測部分戶籍遷移因房屋稅新制提前到 2024 年底至 2025 年上半年；"
            "加上 2025 年起房市交易量降到近 9 年低點。兩者都是推論，官方尚未說明原因。",
}

# 網站顯示用的身分別名稱（官方原名 → 顯示名稱）。原始期別檔保留官方名稱。
STATUS_LABELS = {"大陸地區人民": "中國大陸地區人民"}

# 外來人口居留的官方數字勘誤（經 review 才能加）。列出的期別照官方原值寫入，另附 issues；
# 驗證只能確認「以全國數字推得該縣市的值」能讓所有總數對上；差額是否真的出在這個縣市，
# 要由加勘誤的人比對前後月份判斷，並寫在 note。
RESIDENCY_ERRATA: dict[str, dict[str, str]] = {
    "11104": {"county": "U",
              "note": "花蓮縣 2022 年 4 月官方數字為 4,735 人，前後月約 6,700 人，"
                      "全國總計比縣市加總多 2,036 人，疑為官方縣市欄數字錯誤。"},
}

# 移民居留的資料註記（人工撰寫，顯示在網站對應年份）。修改需經 review。
RESIDENCY_NOTES: dict[str, str] = {}

LICENSE_NOTE ="資料來源：內政部、內政部移民署，依政府資料開放授權條款第1版使用。"
