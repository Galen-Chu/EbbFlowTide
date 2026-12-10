"""隱私與社群安全規則的實作。build.py 輸出前一律經過這裡。"""
from __future__ import annotations

from config import MAX_GRANULARITY, SMALL_CELL_THRESHOLD

LEVEL_RANK = {"nation": 0, "county": 1, "town": 2, "village": 3}


def suppress(value: int | None, threshold: int = SMALL_CELL_THRESHOLD):
    """小格抑制：小於門檻的數字不公開。0 也照樣抑制（0 本身也透露資訊）。"""
    if value is None:
        return None
    return value if value >= threshold else None


def suppress_od(od: dict[str, dict[str, int]]) -> dict[str, dict[str, int | None]]:
    return {o: {d: suppress(v) for d, v in row.items()} for o, row in od.items()}


def assert_granularity(layer: str, level: str) -> None:
    """若某層資料被要求輸出到比規則更細的層級，直接讓建置失敗。"""
    allowed = MAX_GRANULARITY[layer]
    if LEVEL_RANK[level] > LEVEL_RANK[allowed]:
        raise ValueError(
            f"[privacy] {layer} 最細只能到 {allowed}，但嘗試輸出 {level}。"
            " 請改用較粗的層級，或修改 config.py 並經 review。"
        )


def check_differencing(total: int | None, parts: list[int | None]) -> bool:
    """防相減攻擊：若總數已公開、而只有一個子項被抑制，
    就能用 總數 - 其他子項 推回被抑制的值。回傳 True 代表安全。"""
    hidden = [p for p in parts if p is None]
    return total is None or len(hidden) != 1


def protect_od(raw: dict[str, dict[str, int]], ids: list[str],
               threshold: int = SMALL_CELL_THRESHOLD,
               known: set[tuple[str, str]] | None = None) -> dict[str, dict[str, int | None]]:
    """OD 矩陣的小格抑制加上次級抑制。

    網站會公開各縣市遷入、遷出總數，若某列（或某欄）只藏了一格，
    用總數減掉其餘可見格就能推回被藏的值。所以只要某列或某欄恰好藏一格，
    就再藏起該列（欄）中原始值最小的可見格，重複到沒有這種列或欄為止。

    known：只有部分流向已知時（2023 年以前只有與六都相關的流向），傳入已知的 (起點, 終點)。
    未知的格子不輸出；只有「所有格子都已知」的列或欄才可能被總數推回，次級抑制只看這些列或欄。
    """
    pairs = {(o, d) for o in ids for d in ids if o != d}
    cells = pairs if known is None else pairs & known

    def val(o: str, d: str) -> int:
        return raw.get(o, {}).get(d, 0)

    out: dict[str, dict[str, int | None]] = {o: {} for o in ids}
    for o, d in cells:
        out[o][d] = val(o, d) if val(o, d) >= threshold else None

    lines = [[(o, d) for d in ids if d != o] for o in ids] + [[(o, d) for o in ids if o != d] for d in ids]
    lines = [line for line in lines if all(c in cells for c in line)]
    changed = True
    while changed:
        changed = False
        for line in lines:
            hidden = [c for c in line if out[c[0]][c[1]] is None]
            visible = [c for c in line if out[c[0]][c[1]] is not None]
            if len(hidden) == 1 and visible:
                o, d = min(visible, key=lambda c: val(*c))
                out[o][d] = None
                changed = True
    return {o: dict(sorted(r.items())) for o, r in out.items()}


def protect_breakdown(total: int, parts: dict[str, int]) -> dict[str, int | None]:
    """子項抑制後若只剩一格被藏，就再多藏一格（次小者），避免被推回。"""
    out = {k: suppress(v) for k, v in parts.items()}
    if not check_differencing(total, list(out.values())):
        visible = sorted((v, k) for k, v in out.items() if v is not None)
        if visible:
            out[visible[0][1]] = None
    return out


def protect_table(raw: dict[str, dict[str, int]],
                  threshold: int = SMALL_CELL_THRESHOLD) -> dict[str, dict[str, int | None]]:
    """二維表（例如 縣市 × 身分別）的小格抑制加上次級抑制。

    列總數（各縣市總數）與欄總數（全國各身分別人數）都會公開，所以任一列或欄
    只藏了一格時，就再藏起該列（欄）中原始值最小的可見格，重複到沒有這種列或欄為止。
    """
    out = {r: {c: (v if v >= threshold else None) for c, v in row.items()} for r, row in raw.items()}
    cols = sorted({c for row in raw.values() for c in row})
    lines = [[(r, c) for c in row] for r, row in raw.items()]
    lines += [[(r, c) for r in raw if c in raw[r]] for c in cols]
    changed = True
    while changed:
        changed = False
        for line in lines:
            hidden = [rc for rc in line if out[rc[0]][rc[1]] is None]
            visible = [rc for rc in line if out[rc[0]][rc[1]] is not None]
            if len(hidden) == 1 and visible:
                r, c = min(visible, key=lambda rc: (raw[rc[0]][rc[1]], rc))
                out[r][c] = None
                changed = True
    return out
