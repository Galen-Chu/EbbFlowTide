"""網站端對端測試：在真的瀏覽器裡載入 site/，檢查三個模式、時間軸與可及性。

需要 playwright（pip install playwright && playwright install chromium）。
沒有安裝時整個檔案跳過，所以一般的 pytest 不受影響。

環境變數：
  LOCAL_LIBS  若連不到 cdnjs，指向含 d3/dist/d3.min.js、topojson/dist/topojson.min.js
              的 node_modules 資料夾，改由本機提供
  AXE_PATH    axe-core 的 axe.min.js 路徑；有設定才做可及性檢查
"""
from __future__ import annotations

import csv
import functools
import http.server
import io
import json
import os
import socketserver
import threading
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")

SITE = Path(__file__).resolve().parents[2] / "site"


@pytest.fixture(scope="module")
def base_url():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(SITE))
    with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        yield f"http://127.0.0.1:{httpd.server_address[1]}/index.html"
        httpd.shutdown()


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser, base_url):
    pg = browser.new_page(viewport={"width": 1280, "height": 900})
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        pg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        pg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        pg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    pg.goto(base_url)
    pg.wait_for_selector("path.county", timeout=15000)
    pg.errors = errors
    yield pg
    pg.close()


def towns_data() -> dict:
    p = SITE / "data" / "towns-data.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def flows() -> dict:
    return json.loads((SITE / "data" / "flows.json").read_text(encoding="utf-8"))


def set_year(pg, year: int) -> None:
    pg.evaluate("""y=>{const r=document.getElementById('slider');r.value=y;
                      r.dispatchEvent(new Event('input'))}""", year)


def test_loads_without_errors(page):
    assert page.locator("path.county").count() == 22
    assert page.is_hidden("#load") or page.locator("#load").inner_text() == ""
    assert page.errors == []


def test_each_mode_shows_source(page):
    for tab in ["t-migration", "t-immigration", "t-tide"]:
        page.click(f"#{tab}")
        assert page.get_attribute(f"#{tab}", "aria-selected") == "true"
        assert page.inner_text("#src").strip(), f"{tab} 沒有來源標示"
    assert page.errors == []


def test_migration_timeline_matches_data(page):
    m = flows()["migration"]
    years = [int(y) for y in m["years"]]
    page.click("#t-migration")
    assert int(page.get_attribute("#slider", "min")) == years[0]
    assert int(page.get_attribute("#slider", "max")) == years[-1]
    for y in years:
        set_year(page, y)
        assert page.inner_text("#yr") == str(y)
        total = sum(m["ins"][str(y)].values())
        assert f"{total:,}" in page.inner_text("#selNote")
    assert page.errors == []


def test_scope_note_on_municipal_years(page):
    m = flows()["migration"]
    scope = m.get("scope") or {}
    page.click("#t-migration")
    for y, s in scope.items():
        set_year(page, int(y))
        note = page.inner_text("#yrNote") if page.is_visible("#yrNote") else ""
        if s == "municipal":
            assert "六都" in note, y
        else:
            assert "六都" not in note, y


def test_select_county_shows_net(page):
    page.click("#t-migration")
    # 點面積最大的縣市（離島的小框可能被其他圖層擋住）
    i = page.evaluate("""()=>{const ps=[...document.querySelectorAll('path.county')];
        const a=ps.map(p=>{const b=p.getBBox();return b.width*b.height});
        return a.indexOf(Math.max(...a))}""")
    page.locator("path.county").nth(i).dispatch_event("click")
    assert page.inner_text("#selName") != "全台"
    assert "淨" in page.inner_text("#selNote")


def test_accessibility(browser, base_url):
    axe = os.environ.get("AXE_PATH")
    if not axe:
        pytest.skip("未設定 AXE_PATH")
    # 網站的 CSP 會擋下注入的 axe，只有這個測試略過 CSP；其他測試都在 CSP 下執行
    ctx = browser.new_context(bypass_csp=True)
    page = ctx.new_page()
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        page.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        page.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        page.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    page.goto(base_url)
    page.wait_for_selector("path.county")
    page.add_script_tag(path=axe)
    res = page.evaluate("async()=>await axe.run(document,{resultTypes:['violations']})")
    bad = [(v["id"], v["impact"], len(v["nodes"])) for v in res["violations"]
           if v["impact"] in ("serious", "critical")]
    assert bad == [], bad


def test_keyboard_select_county(page):
    page.click("#t-migration")
    counties = page.locator("path.county")
    assert counties.first.get_attribute("tabindex") == "0"
    counties.first.focus()
    first = page.evaluate("document.activeElement.getAttribute('aria-label')")
    page.keyboard.press("Tab")
    second = page.evaluate("document.activeElement.getAttribute('aria-label')")
    assert first and second and first != second
    page.keyboard.press("Enter")
    assert page.inner_text("#selName") == second
    assert page.evaluate("document.activeElement.getAttribute('aria-pressed')") == "true"
    assert page.evaluate("document.getElementById('tip').style.opacity") == "1"
    page.keyboard.press("Escape")
    assert page.inner_text("#selName") == "全台"
    page.keyboard.press(" ")
    assert page.inner_text("#selName") == second
    assert page.errors == []


def test_tab_order_north_to_south(page):
    ys = page.evaluate("""()=>[...document.querySelectorAll('path.county')].slice(0,20)
        .map(p=>{const b=p.getBoundingClientRect();return b.top+b.height/2})""")
    # 本島縣市大致由北到南（容許相鄰縣市中心點的小幅交錯）
    assert ys[0] < ys[-1]
    assert sum(b < a - 40 for a, b in zip(ys, ys[1:])) == 0


def test_immigration_timeline_and_totals(page):
    im = flows()["immigration"]
    page.click("#t-immigration")
    years = im["years"]
    assert int(page.get_attribute("#slider", "min")) == years[0]
    assert int(page.get_attribute("#slider", "max")) == years[-1]
    for y in (years[0], years[-1]):
        set_year(page, y)
        assert f"{im['national'][str(y)]['total']:,}" in page.inner_text("#selNote")
        if im["months"][str(y)] < 12 and im["source"] == "real":
            assert "月底" in page.inner_text("#yrNote")
    page.locator("path.county").first.focus()
    page.keyboard.press("Enter")
    assert "每千人" in page.inner_text("#selNote")
    assert page.errors == []


def test_tide_mode(page):
    t = flows()["tide"]
    page.click("#t-tide")
    assert page.is_hidden("#yearBox") and page.is_visible("#tideBox")
    if t["source"] == "real":
        assert t["period"][:4] in page.inner_text("#tideNote")
    page.click("#day")
    assert page.get_attribute("#day", "aria-pressed") == "true"
    page.locator("path.county").first.focus()
    page.keyboard.press("Enter")
    note = page.inner_text("#selNote")
    assert "夜間" in note and "日間" in note
    if t["source"] == "real":
        assert "戶籍" in note
    assert page.errors == []


def test_tide_town_drilldown_keyboard(page):
    t = {**flows()["tide"], "towns": towns_data().get("tide") or {}}
    if not t["towns"] or not t.get("hasTowns"):
        pytest.skip("沒有鄉鎮資料")
    page.click("#t-tide")
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='臺北市')")
    page.locator("path.county").nth(i).focus()
    page.keyboard.press("Enter")
    page.click("#townBtn")
    page.wait_for_selector("path.town")
    n = sum(1 for v in t["towns"].values() if v["c"] == "A")
    assert page.locator("path.town").count() == n == 12
    assert page.evaluate("document.activeElement.id") == "townBack"
    assert page.is_hidden("#tideBox .seg")
    page.locator("path.town").first.focus()
    page.keyboard.press("Enter")
    assert page.inner_text("#selName").startswith("臺北市 ")
    page.keyboard.press("Escape")   # 取消鄉鎮選取
    assert page.inner_text("#selName") == "臺北市・鄉鎮市區"
    page.keyboard.press("Escape")   # 返回縣市
    assert page.locator("path.town").count() == 0
    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "臺北市"
    assert page.errors == []


def test_migration_town_drilldown(page):
    m = {**flows()["migration"], "towns": towns_data().get("migration") or {}}
    y = str(m["years"][-1])
    if not m["towns"].get(y) or int(y) not in m.get("townYears", []):
        pytest.skip("沒有鄉鎮遷徙資料")
    page.click("#t-migration")
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='新竹縣')")
    page.locator("path.county").nth(i).focus()
    page.keyboard.press("Enter")
    page.click("#townBtn")
    page.wait_for_selector("path.town")
    assert page.locator("path.town").count() == 13
    assert page.locator("path.arc").count() == 0 or page.is_hidden("path.arc")
    assert "每千人淨遷入" in page.inner_text("#selNote")
    page.locator("path.town").first.focus()
    page.keyboard.press("Enter")
    assert page.inner_text("#selName").startswith("新竹縣 ")
    assert "遷入" in page.inner_text("#selNote")
    # 換到沒有鄉鎮資料的年份：自動回到縣市
    first = str(m["years"][0])
    if first not in m["towns"]:
        set_year(page, int(first))
        assert page.locator("path.town").count() == 0
    assert page.errors == []


def test_initial_load_skips_town_files(browser, base_url):
    """首次載入不應抓鄉鎮邊界與鄉鎮資料；下鑽時才抓。"""
    pg = browser.new_page()
    urls: list[str] = []
    pg.on("request", lambda r: urls.append(r.url))
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        pg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        pg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        pg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    pg.goto(base_url)
    pg.wait_for_selector("path.county")
    assert not any(u.endswith(("towns.json", "towns-data.json")) for u in urls)
    assert sum(u.endswith("flows.json") for u in urls) == 1  # preload 與 fetch 共用同一次下載
    pg.close()


def open_hash(browser, base_url, h):
    pg = browser.new_page(viewport={"width": 1280, "height": 900})
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        pg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        pg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        pg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    pg.goto(base_url + h)
    pg.wait_for_selector("path.county", state="attached")  # 鄉鎮畫面時縣市圖層是隱藏的
    return pg


def test_url_state_roundtrip(page, browser, base_url):
    m = flows()["migration"]
    y = m["years"][-2]
    page.click("#t-migration")
    set_year(page, y)
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='桃園市')")
    page.locator("path.county").nth(i).dispatch_event("click")
    h = page.evaluate("location.hash")
    assert "mode=migration" in h and f"y={y}" in h and "c=H" in h
    pg = open_hash(browser, base_url, h)  # 另開一頁貼上同一個網址
    assert pg.inner_text("#yr") == str(y) and pg.inner_text("#selName") == "桃園市"
    assert pg.evaluate("location.hash") == h and pg.errors == []
    pg.close()


def test_url_state_old_hash_and_town(browser, base_url):
    pg = open_hash(browser, base_url, "#tide")  # 舊網址仍可用
    assert pg.get_attribute("#t-tide", "aria-selected") == "true"
    pg.close()
    if not (towns_data().get("tide") or {}).get("63000050"):
        pytest.skip("沒有鄉鎮資料")
    pg = open_hash(browser, base_url, "#mode=tide&c=A&town=1&t=63000050&k=day&w=weekend")
    pg.wait_for_selector("path.town")
    assert pg.inner_text("#selName") == "臺北市 中正區"
    assert pg.get_attribute("#weekend", "aria-pressed") == "true"
    assert "假日" in pg.inner_text("#selNote")
    assert pg.errors == []
    pg.close()


def test_weekend_toggle_changes_values(page):
    t = flows()["tide"]
    if t["source"] != "real":
        pytest.skip("示意資料沒有假日數字")
    page.click("#t-tide")
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='宜蘭縣')")
    page.locator("path.county").nth(i).dispatch_event("click")
    work = page.inner_text("#selNote")
    page.click("#weekend")
    weekend = page.inner_text("#selNote")
    assert work.startswith("平日") and weekend.startswith("假日") and work != weekend
    c = t["counties"]["G"]
    assert f"{c['night_weekend']:,}" in weekend
    assert "w=weekend" in page.evaluate("location.hash")
    assert page.errors == []



def test_csp_present_and_no_violations(page):
    csp = page.get_attribute('meta[http-equiv="Content-Security-Policy"]', "content")
    assert "script-src 'self' https://cdnjs.cloudflare.com" in csp and "unsafe-inline" not in csp.split("style-src")[0]
    for tab in ["t-immigration", "t-tide", "t-migration"]:
        page.click(f"#{tab}")
    assert not [e for e in page.errors if "Content Security Policy" in e]


def test_clicks_pass_through_flow_lines(page):
    """點在流線密集處（臺中市中心）也要選到縣市，不被流線或圓圈攔下。"""
    page.click("#t-migration")
    x, y = page.evaluate("""()=>{const p=[...document.querySelectorAll('path.county')].find(p=>p.getAttribute('aria-label')==='臺中市');
        const b=p.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]}""")
    hit = page.evaluate("([x,y])=>document.elementFromPoint(x,y).getAttribute('class')", [x, y])
    assert hit != "arc"
    page.mouse.click(x, y)
    assert page.inner_text("#selName") == "臺中市"
    page.click("#t-tide")
    x, y = page.evaluate("""()=>{const p=[...document.querySelectorAll('path.county')].find(p=>p.getAttribute('aria-label')==='新北市');
        const b=p.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]}""")
    assert page.evaluate("([x,y])=>document.elementFromPoint(x,y).getAttribute('class')", [x, y]) != "bubble"


def test_mobile_layout_and_tap(browser, base_url):
    """手機：控制項在地圖上方、結果在地圖下方；點縣市可選取並短暫顯示提示框；標籤不重疊。"""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        pg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        pg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        pg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    pg.goto(base_url)
    pg.wait_for_selector("path.county")
    top = lambda sel: pg.evaluate(f"document.querySelector('{sel}').getBoundingClientRect().top")  # noqa: E731
    assert top(".tabs") < top("#fig") < top("#selName")
    name = "臺中市"
    pg.evaluate("n=>[...document.querySelectorAll('path.county')].find(p=>p.getAttribute('aria-label')===n).scrollIntoView({block:'center'})", name)
    x, y = pg.evaluate("""n=>{const b=[...document.querySelectorAll('path.county')].find(p=>p.getAttribute('aria-label')===n)
        .getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]}""", name)
    pg.touchscreen.tap(x, y)
    assert pg.inner_text("#selName") == name
    assert pg.evaluate("document.getElementById('tip').style.opacity") == "1"
    boxes = pg.evaluate("[...document.querySelectorAll('text.lbl')].filter(t=>t.textContent).map(t=>{const b=t.getBoundingClientRect();return[b.left,b.top,b.right,b.bottom]})")
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            assert not (a[0] < b[2] - 1 and a[2] > b[0] + 1 and a[1] < b[3] - 1 and a[3] > b[1] + 1), (a, b)
    assert errors == []
    ctx.close()


def test_natural_increase_view(page):
    m = flows()["migration"]
    change = m.get("change") or {}
    if not change:
        pytest.skip("沒有出生死亡資料")
    page.click("#t-migration")
    y = max(change)
    set_year(page, int(y))
    assert page.is_visible("#viewBox")
    arcs_before = page.locator("path.arc").count()
    page.click("#v-nat")
    assert page.get_attribute("#v-nat", "aria-pressed") == "true"
    assert "v=nat" in page.url
    births = sum(c[0] or 0 for c in change[y].values())
    note = page.inner_text("#selNote")
    assert f"出生 {births:,}" in note and "自然增加" in note
    assert "每千人自然增加" in page.inner_text("#legend")
    assert arcs_before > 0 and page.locator("path.arc").count() == 0  # 自然增加不畫流線
    # 選縣市：自然 + 社會 = 合計
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='臺北市')")
    page.locator("path.county").nth(i).dispatch_event("click")
    side = page.inner_text("#side")
    assert "人口增減組成" in side and "社會增加＝遷入－遷出" in side
    b, d, s = change[y]["A"]
    assert f"{b - d + s:+,}".replace("-", "−") in side
    # 年份缺出生死亡：切換鈕隱藏、加註說明，地圖回到淨遷徙
    for gy in (m.get("changeGaps") or {}):
        set_year(page, int(gy))
        assert page.is_hidden("#viewBox")
        assert "出生、死亡資料官方查無" in page.inner_text("#yrNote")
        assert "每千人自然增加" not in page.inner_text("#legend")
    page.click("#v-mig") if page.is_visible("#v-mig") else None
    assert page.errors == []


def test_natural_increase_town_drilldown(browser, base_url):
    m = flows()["migration"]
    T = towns_data().get("migration") or {}
    ys = [y for y in (m.get("change") or {}) if any(len(t) > 3 for t in T.get(y, {}).values())]
    if not ys:
        pytest.skip("沒有鄉鎮出生死亡資料")
    pg = browser.new_page(viewport={"width": 1280, "height": 900})
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        pg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        pg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        pg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    y = max(ys)
    pg.goto(f"{base_url}#mode=migration&y={y}&v=nat&c=J&town=1")
    pg.wait_for_selector("path.town", timeout=15000)
    assert pg.get_attribute("#v-nat", "aria-pressed") == "true"
    assert "每千人自然增加" in pg.inner_text("#selNote")
    assert "自然減少最多" in pg.inner_text("#side")
    pg.locator("path.town").first.focus()
    pg.keyboard.press("Enter")
    assert "出生" in pg.inner_text("#selNote")
    assert "社會增加含縣市內跨鄉鎮" in pg.inner_text("#side") or "小於 10" in pg.inner_text("#side")
    pg.close()


def test_english_ui_toggle_and_modes(page):
    assert page.evaluate("document.documentElement.lang") == "zh-Hant-TW"
    page.click("#langBtn")
    assert page.evaluate("document.documentElement.lang") == "en"
    assert page.inner_text("#langBtn") == "中文"
    assert page.inner_text("#t-migration") == "Migration"
    assert page.inner_text("#t-immigration") == "Residency"
    assert page.inner_text("#t-tide") == "Day/Night"
    assert page.inner_text("#selName") == "All Taiwan"
    assert "inter-county moves" in page.inner_text("#selNote")
    assert "Official data |" in page.inner_text("#src")
    assert "lang=en" in page.evaluate("location.hash")
    # 選縣市（臺北市 -> Taipei City）
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='Taipei City')")
    assert i >= 0
    page.locator("path.county").nth(i).dispatch_event("click")
    assert page.inner_text("#selName") == "Taipei City"
    assert "Top origins" in page.inner_text("#side")
    # 切換到自然增加
    if page.is_visible("#v-nat"):
        page.click("#v-nat")
        assert "Natural change" in page.inner_text("#selNote")
        assert "Population change breakdown" in page.inner_text("#side")
    # 移民居留模式
    page.click("#t-immigration")
    assert "foreign residents" in page.inner_text("#selNote")
    assert "People from Mainland China" in page.inner_text("#side")
    # 日夜潮汐模式與鄉鎮下鑽
    page.click("#t-tide")
    assert "Nighttime:" in page.inner_text("#selNote")
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='Taipei City')")
    page.locator("path.county").nth(i).dispatch_event("click")
    page.click("#townBtn")
    page.wait_for_selector("path.town")
    assert page.inner_text("#selName") == "Taipei City · Townships"
    assert page.locator("path.town").first.get_attribute("aria-label")  # TOWNENG
    # 切回中文
    page.click("#langBtn")
    assert page.evaluate("document.documentElement.lang") == "zh-Hant-TW"
    assert "lang=" not in page.evaluate("location.hash")
    assert page.inner_text("#selName") == "臺北市・鄉鎮市區"
    assert page.errors == []


def test_english_url_hash_roundtrip_and_axe(browser, base_url):
    pg = open_hash(browser, base_url, "#mode=tide&c=A&town=1&t=63000050&w=weekend&lang=en")
    pg.wait_for_selector("path.town")
    assert pg.evaluate("document.documentElement.lang") == "en"
    assert "Taipei City" in pg.inner_text("#selName") and "Zhongzheng" in pg.inner_text("#selName")
    assert "Weekend" in pg.inner_text("#selNote")
    assert pg.errors == []
    pg.close()
    # 390px 手機版英文標籤不重疊
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    mpg = ctx.new_page()
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        mpg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        mpg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        mpg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    mpg.goto(base_url + "#mode=migration&lang=en")
    mpg.wait_for_selector("path.county")
    boxes = mpg.evaluate("[...document.querySelectorAll('text.lbl')].filter(t=>t.textContent).map(t=>{const b=t.getBoundingClientRect();return[b.left,b.top,b.right,b.bottom]})")
    for idx, a in enumerate(boxes):
        for b in boxes[idx + 1:]:
            assert not (a[0] < b[2] - 1 and a[2] > b[0] + 1 and a[1] < b[3] - 1 and a[3] > b[1] + 1), (a, b)
    ctx.close()
    # axe 可及性檢查（英文版）
    axe = os.environ.get("AXE_PATH")
    if axe:
        actx = browser.new_context(bypass_csp=True)
        apg = actx.new_page()
        if libs:
            apg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
            apg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
            apg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
        apg.goto(base_url + "#mode=migration&lang=en")
        apg.wait_for_selector("path.county")
        apg.add_script_tag(path=axe)
        res = apg.evaluate("async()=>await axe.run(document,{resultTypes:['violations']})")
        bad = [(v["id"], v["impact"], len(v["nodes"])) for v in res["violations"]
               if v["impact"] in ("serious", "critical")]
        assert bad == [], bad
        actx.close()


def _download_csv(pg):
    with pg.expect_download() as dl_info:
        pg.click("#csvBtn")
    dl = dl_info.value
    raw = Path(dl.path()).read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), "CSV 應含 UTF-8 BOM 供試算表正確開啟中文"
    text = raw.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    return dl.suggested_filename, rows


def test_csv_download_all_modes_and_privacy(page):
    d = flows()
    # 1. 國內遷徙（全台縣市摘要）
    page.click("#t-migration")
    y = str(d["migration"]["years"][-1])
    name, rows = _download_csv(page)
    assert name == f"ebbflow-migration-{y}-counties.csv"
    assert len(rows) == 22
    tp = next(r for r in rows if r["county_id"] == "A")
    assert int(tp["in_migration"]) == d["migration"]["ins"][y]["A"]
    assert int(tp["out_migration"]) == d["migration"]["outs"][y]["A"]

    # 2. 國內遷徙（選連江縣 Z，驗證小格與次級抑制保留 <10）
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='連江縣')")
    page.locator("path.county").nth(i).dispatch_event("click")
    name, rows = _download_csv(page)
    assert name == f"ebbflow-migration-{y}-Z-od.csv"
    assert rows and all(r["origin_id"] == "Z" or r["dest_id"] == "Z" for r in rows)
    od = d["migration"]["od"][y]
    suppressed_in_json = sum(
        v is None for o, row in od.items() for dest, v in row.items() if o == "Z" or dest == "Z"
    )
    suppressed_in_csv = sum(r["count"] == "<10" for r in rows)
    assert suppressed_in_csv == suppressed_in_json
    if suppressed_in_json > 0:
        assert any(r["count"] == "<10" for r in rows)

    # 3. 國內遷徙鄉鎮下鑽
    page.click("#townBtn")
    page.wait_for_selector("path.town")
    name, rows = _download_csv(page)
    assert name == f"ebbflow-migration-{y}-Z-towns.csv"
    assert len(rows) == 4  # 連江縣 4 鄉

    # 4. 移民居留（驗證隱私粒度：縣市只有 total，身分別與國籍只給 nation）
    page.click("#t-immigration")
    iy = str(d["immigration"]["years"][-1])
    name, rows = _download_csv(page)
    assert name == f"ebbflow-immigration-{iy}.csv"
    county_rows = [r for r in rows if r["level"] == "county"]
    nation_rows = [r for r in rows if r["level"] == "nation"]
    assert len(county_rows) == 22
    assert all(r["category"] == "total" for r in county_rows)
    assert any(r["category"].startswith("status:") for r in nation_rows)
    assert any(r["category"].startswith("nationality(") for r in nation_rows)
    assert not any(r["level"] == "county" and r["category"] != "total" for r in rows)

    # 5. 日夜潮汐（縣市假日＋鄉鎮下鑽）
    page.click("#t-tide")
    page.click("#weekend")
    name, rows = _download_csv(page)
    assert name == f"ebbflow-tide-{d['tide']['period']}-weekend-counties.csv"
    assert len(rows) == 22
    tp_t = next(r for r in rows if r["county_id"] == "A")
    assert int(tp_t["night_stay"]) == d["tide"]["counties"]["A"]["night_weekend"]
    i = page.evaluate("[...document.querySelectorAll('path.county')].findIndex(p=>p.getAttribute('aria-label')==='臺北市')")
    page.locator("path.county").nth(i).dispatch_event("click")
    page.click("#townBtn")
    page.wait_for_selector("path.town")
    name, rows = _download_csv(page)
    assert name == f"ebbflow-tide-{d['tide']['period']}-weekend-A-towns.csv"
    assert len(rows) == 12

    # 6. 英文版按鈕文案
    page.click("#langBtn")
    assert page.inner_text("#csvBtn") == "Download data (CSV)"
    assert page.errors == []


def test_hillshade_lazy_load_toggle_and_roundtrip(browser, base_url):
    pg = browser.new_page(viewport={"width": 1280, "height": 900})
    errors: list[str] = []
    urls: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.on("request", lambda r: urls.append(r.url))
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        pg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        pg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        pg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    pg.goto(base_url)
    pg.wait_for_selector("path.county")
    # 首次載入不抓山影底圖，維持首屏效能
    assert pg.get_attribute("#hillBtn", "aria-pressed") == "false"
    assert not any(u.endswith(("hillshade.json", "hillshade.webp")) for u in urls)
    assert pg.locator("image.hill").count() == 0

    # 開啟山影底圖：延遲載入並疊加在縣市上、不擋點擊
    pg.click("#hillBtn")
    pg.wait_for_selector("image.hill")
    assert pg.get_attribute("#hillBtn", "aria-pressed") == "true"
    assert "h=1" in pg.evaluate("location.hash")
    assert pg.get_attribute("image.hill", "clip-path") == "url(#clipLand)"
    assert float(pg.get_attribute("image.hill", "width")) > 50
    # 點選臺中市不被山影圖層攔截
    x, y = pg.evaluate("""()=>{const p=[...document.querySelectorAll('path.county')].find(p=>p.getAttribute('aria-label')==='臺中市');
        const b=p.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]}""")
    pg.mouse.click(x, y)
    assert pg.inner_text("#selName") == "臺中市"
    # 下鑽到鄉鎮時山影改裁切到 #clipTown
    pg.click("#townBtn")
    pg.wait_for_selector("path.town")
    assert pg.get_attribute("image.hill", "clip-path") == "url(#clipTown)"
    # 英文版文案與關閉山影
    pg.click("#langBtn")
    assert pg.inner_text("#hillBtn") == "20m Hillshade"
    pg.click("#hillBtn")
    assert pg.get_attribute("#hillBtn", "aria-pressed") == "false"
    assert pg.locator("image.hill").count() == 0
    assert "h=" not in pg.evaluate("location.hash")
    assert errors == []
    pg.close()

    # 網址 #mode=migration&h=1 來回還原
    pg2 = open_hash(browser, base_url, "#mode=migration&h=1")
    pg2.wait_for_selector("image.hill")
    assert pg2.get_attribute("#hillBtn", "aria-pressed") == "true"
    assert pg2.errors == []
    pg2.close()


# ---- 海流（氣候平均表層流）----

SEA_PAINTED = """()=>{const c=document.getElementById('sea');if(c.hidden||!c.width)return 0;
  const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;
  for(let i=3;i<d.length;i+=4)if(d[i]>0)n++;return n}"""
SEA_DIGEST = """()=>{const c=document.getElementById('sea'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  let h=0;for(let i=3;i<d.length;i+=16)h=(h*31+d[i])|0;return h}"""
COUNTY_WIDTH = """id=>{const p=[...document.querySelectorAll('path.county')].find(p=>p.__data__&&p.__data__.id===id);
  return p.getBoundingClientRect().width}"""


def open_sea_page(browser, base_url, h="", urls=None, **kw):
    pg = browser.new_page(viewport=kw.pop("viewport", {"width": 1280, "height": 900}), **kw)
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)
    if urls is not None:
        pg.on("request", lambda r: urls.append(r.url))
    libs = os.environ.get("LOCAL_LIBS")
    if libs:
        pg.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
        pg.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
        pg.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
    pg.goto(base_url + h)
    pg.wait_for_selector("path.county", state="attached")
    return pg


def test_sea_lazy_load_expand_animate_and_toggle(browser, base_url):
    urls: list[str] = []
    pg = open_sea_page(browser, base_url, urls=urls)
    # 預設關閉：不抓 currents.json、畫布隱藏、月份選單隱藏
    assert pg.get_attribute("#seaBtn", "aria-pressed") == "false"
    assert not any(u.endswith("currents.json") for u in urls)
    assert pg.is_hidden("#sea") and pg.is_hidden("#seaBox")
    w0 = pg.evaluate(COUNTY_WIDTH, "B")

    pg.click("#seaBtn")
    pg.wait_for_function("document.getElementById('sea').dataset.anim==='live'")
    pg.wait_for_function(f"({SEA_PAINTED})()>500")
    assert any(u.endswith("currents.json") for u in urls)
    assert pg.get_attribute("#seaBtn", "aria-pressed") == "true"
    assert pg.is_visible("#seaBox")
    assert "sea=1" in pg.evaluate("location.hash")
    # 同一張地圖往外擴：陸地變小
    w1 = pg.evaluate(COUNTY_WIDTH, "B")
    assert w1 < w0 * 0.9, (w0, w1)
    note = pg.inner_text("#seaNote")
    assert "全年平均" in note and "黑潮" in note and "公分/秒" in note and "不是哪一年的實況" in note
    # 動畫有在跑：隔一段時間畫面不同
    d1 = pg.evaluate(SEA_DIGEST)
    pg.wait_for_timeout(400)
    assert pg.evaluate(SEA_DIGEST) != d1
    # 流線不擋點擊
    x, y = pg.evaluate("""()=>{const p=[...document.querySelectorAll('path.county')].find(p=>p.getAttribute('aria-label')==='臺中市');
        const b=p.getBoundingClientRect();return[b.x+b.width/2,b.y+b.height/2]}""")
    pg.mouse.click(x, y)
    assert pg.inner_text("#selName") == "臺中市"

    # 切換月份
    pg.select_option("#seaMon", "7")
    pg.wait_for_function("document.getElementById('sea').dataset.month==='7'")
    assert "sm=7" in pg.evaluate("location.hash")
    assert "7 月平均" in pg.inner_text("#seaNote")
    pg.wait_for_function(f"({SEA_PAINTED})()>500")

    # 鄉鎮下鑽時不顯示海流，返回後恢復
    pg.click("#townBtn")
    pg.wait_for_selector("path.town")
    assert pg.is_hidden("#sea")
    assert "鄉鎮" in pg.inner_text("#seaNote")
    pg.click("#townBack")
    pg.wait_for_function("!document.getElementById('sea').hidden")

    # 英文介面
    pg.click("#langBtn")
    assert pg.inner_text("#seaBtn") == "Surface currents"
    assert "Kuroshio" in pg.inner_text("#seaNote") and "Jul mean" in pg.inner_text("#seaNote")
    assert pg.eval_on_selector("#seaMon", "s=>s.options[7].textContent") == "Jul"

    # 關閉：畫布隱藏、網址清掉、地圖回到原本範圍
    pg.click("#seaBtn")
    assert pg.is_hidden("#sea") and pg.is_hidden("#seaBox")
    assert "sea=" not in pg.evaluate("location.hash") and "sm=" not in pg.evaluate("location.hash")
    assert abs(pg.evaluate(COUNTY_WIDTH, "B") - w0) < 1
    assert pg.errors == []
    pg.close()


def test_sea_url_roundtrip_reduced_motion_and_month_play(browser, base_url):
    pg = open_sea_page(browser, base_url, "#mode=tide&sea=1&sm=2", reduced_motion="reduce")
    # 減少動態效果：改畫靜態流線
    pg.wait_for_function("document.getElementById('sea').dataset.anim==='static'")
    assert pg.evaluate(SEA_PAINTED) > 200
    d1 = pg.evaluate(SEA_DIGEST)
    pg.wait_for_timeout(300)
    assert pg.evaluate(SEA_DIGEST) == d1
    assert pg.get_attribute("#seaBtn", "aria-pressed") == "true"
    assert pg.eval_on_selector("#seaMon", "s=>s.value") == "2"
    assert pg.get_attribute("#t-tide", "aria-selected") == "true"
    h = pg.evaluate("location.hash")
    assert "sea=1" in h and "sm=2" in h and "mode=tide" in h

    # 逐月播放：往下一個月，按鈕狀態與文字跟著變，再按一次停止
    pg.click("#seaPlay")
    assert pg.get_attribute("#seaPlay", "aria-pressed") == "true"
    assert pg.inner_text("#seaPlay") == "暫停"
    pg.wait_for_function("document.getElementById('sea').dataset.month==='3'")
    pg.click("#seaPlay")
    assert pg.get_attribute("#seaPlay", "aria-pressed") == "false"
    assert pg.inner_text("#seaPlay") == "逐月播放"
    m = pg.eval_on_selector("#seaMon", "s=>s.value")
    pg.wait_for_timeout(2000)
    assert pg.eval_on_selector("#seaMon", "s=>s.value") == m
    # 無效的月份參數回到全年
    pg.evaluate("location.hash='#mode=migration&sea=1&sm=13'")
    pg.wait_for_function("document.getElementById('sea').dataset.month==='0'")
    assert pg.errors == []
    pg.close()


def test_sea_mobile_layout(browser, base_url):
    pg = open_sea_page(browser, base_url, "#sea=1", viewport={"width": 390, "height": 844})
    pg.wait_for_function(f"({SEA_PAINTED})()>200")
    assert pg.is_visible("#seaMon") and pg.is_visible("#seaPlay")
    assert pg.evaluate("document.documentElement.scrollWidth") <= 390
    # 手機版：控制項在地圖上方
    ctrl = pg.eval_on_selector("#ctrlPanel", "e=>e.getBoundingClientRect().top")
    fig = pg.eval_on_selector("#fig", "e=>e.getBoundingClientRect().top")
    assert ctrl < fig
    assert pg.errors == []
    pg.close()


def test_sea_accessibility(browser, base_url):
    axe = os.environ.get("AXE_PATH")
    if not axe:
        pytest.skip("未設定 AXE_PATH")
    ctx = browser.new_context(bypass_csp=True)
    libs = os.environ.get("LOCAL_LIBS")
    for h in ("#sea=1&sm=8", "#sea=1&lang=en"):
        page = ctx.new_page()
        if libs:
            page.route("**/d3.min.js", lambda r: r.fulfill(path=f"{libs}/d3/dist/d3.min.js"))
            page.route("**/topojson.min.js", lambda r: r.fulfill(path=f"{libs}/topojson/dist/topojson.min.js"))
            page.route("**/fonts.googleapis.com/**", lambda r: r.fulfill(body="", content_type="text/css"))
        page.goto(base_url + h)
        page.wait_for_function("document.getElementById('sea').dataset.anim")
        page.add_script_tag(path=axe)
        res = page.evaluate("async()=>await axe.run(document,{resultTypes:['violations']})")
        bad = [(v["id"], v["impact"], len(v["nodes"])) for v in res["violations"]
               if v["impact"] in ("serious", "critical")]
        assert bad == [], (h, bad)
    ctx.close()



