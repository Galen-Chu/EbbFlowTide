"""內政部統計查詢網（statis.moi.gov.tw/micst）的擷取與探查。

    python moi_stat.py probe c0930105 11410 11410   # 印出回應格式與開頭內容

查詢網址的參數照 data.gov.tw 資料集備註：funid 為統計表代碼，ym、ymt 為起訖民國年月。
"""
from __future__ import annotations

import json
import re
import sys
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://statis.moi.gov.tw/micst/webMain.aspx"
UA = {"User-Agent": "EbbFlowTide-pipeline/0.3 (+https://github.com/Galen-Chu/EbbFlowTide)"}

# 外來人口在臺居留人數─按區域別、性別分（data.gov.tw 14372）
RESIDENCY = dict(sys="220", kind="21", type="1", funid="c0930105", cycle="41", outmode="12",
                 utf="1", compmode="0", outkind="1", fldspc="0,5,", codspc0="0,32,",
                 codlst1="111", rdm="uetxlepb")


# 外僑居留人數─按國籍別職業別分（data.gov.tw 13504），年資料，只有全國
NATIONALITY = dict(sys="220", kind="21", type="1", funid="c0930103", cycle="4", outmode="8",
                   utf="1", compmode="0", outkind="3", fldspc="0,29,", codlst0="111",
                   codspc1="0,1,2,15,18,4,", rdm="ajdqUe3i")


def query_url(params: dict, ym: str, ymt: str, **override) -> str:
    q = {**params, **override, "ym": ym, "ymt": ymt}
    return f"{BASE}?{urlencode(q, safe=',')}"


def get_bytes(url: str, retries: int = 4, timeout: int = 120) -> tuple[bytes, str]:
    for i in range(retries):
        try:
            with urlopen(Request(url, headers=UA), timeout=timeout) as r:
                return r.read(), r.headers.get("Content-Type", "")
        except Exception:  # noqa: BLE001
            if i == retries - 1:
                raise
            time.sleep(2 ** (i + 1))
    raise RuntimeError("unreachable")


def probe_json(funid: str, ym: str, ymt: str) -> None:
    import json
    url = query_url({**RESIDENCY, "funid": funid}, ym, ymt, outmode="8")
    print(f"===== JSON {ym}-{ymt}\n{url}")
    doc = get_json(url)
    for k, v in doc.items():
        if k == "orgdata":
            print("orgdata: len", len(v), "first", v[:4], "last", v[-2:])
        else:
            print(k, ":", json.dumps(v, ensure_ascii=False)[:600])


class MoiError(RuntimeError):
    pass


def get_json(url: str, retries: int = 3, wait: float = 20.0) -> dict:
    """取 JSON；網站偶爾回傳維護頁或錯誤頁（HTML），遇到時等一下重試，仍失敗就說明回了什麼。"""
    last = ""
    for i in range(retries):
        body, ctype = get_bytes(url)
        text = body.decode("utf-8-sig", "replace").strip()
        if text[:1] in "{[":
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                pass
        plain = re.sub(r"\s+", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", text, flags=re.S | re.I)).strip()
        last = f"Content-Type {ctype!r}，{len(body)} bytes，文字：{plain[:200]!r}"
        if i < retries - 1:
            time.sleep(wait * (i + 1))
    raise MoiError(f"內政部統計查詢網回應不是 JSON（重試 {retries} 次）：{last}")


def probe_areas(ym: str, ymt: str) -> None:
    """印出各區域「總計／性別總計」在每個統計期的數值，用來檢查改制前欄位。"""
    import json
    url = query_url(RESIDENCY, ym, ymt, outmode="8")
    doc = get_json(url)
    print("rows:", [r[0] for r in doc["row"]])
    for ci, (status, area, sex) in enumerate(doc["col"]):
        if sex == "性別總計" and status in ("總計", "外國人"):
            print(status, area, doc["orgdata"][ci])


def probe(funid: str, ym: str, ymt: str) -> None:
    params = {**RESIDENCY, "funid": funid}
    for outmode in ("12", "8", "0"):
        url = query_url(params, ym, ymt, outmode=outmode)
        print(f"===== outmode={outmode}\n{url}")
        try:
            body, ctype = get_bytes(url)
        except Exception as e:  # noqa: BLE001
            print("失敗：", repr(e))
            continue
        print("Content-Type:", ctype, "bytes:", len(body))
        for enc in ("utf-8-sig", "big5", "cp950"):
            try:
                text = body.decode(enc)
                print("encoding:", enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            text = body.decode("utf-8", "replace")
        print(text[:4000])


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "probe-nat":
        import json
        doc = get_json(query_url(NATIONALITY, sys.argv[2], sys.argv[3]))
        print("rows:", [r for r in doc["row"]][:40])
        print("datalen:", doc.get("datalen"), "collen:", doc.get("collen"))
        for ci, c in enumerate(doc["col"]):
            print(ci, c, doc["orgdata"][ci][:6])
    elif len(sys.argv) >= 4 and sys.argv[1] == "probe-areas":
        probe_areas(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 5 and sys.argv[1] == "probe-json":
        probe_json(sys.argv[2], sys.argv[3], sys.argv[4])
    elif len(sys.argv) >= 5 and sys.argv[1] == "probe":
        probe(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        print(__doc__)
        sys.exit(2)
