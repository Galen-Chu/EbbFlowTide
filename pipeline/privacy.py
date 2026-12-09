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


def protect_breakdown(total: int, parts: dict[str, int]) -> dict[str, int | None]:
    """子項抑制後若只剩一格被藏，就再多藏一格（次小者），避免被推回。"""
    out = {k: suppress(v) for k, v in parts.items()}
    if not check_differencing(total, list(out.values())):
        visible = sorted((v, k) for k, v in out.items() if v is not None)
        if visible:
            out[visible[0][1]] = None
    return out
