"""管線與工具的文字檔讀寫一律指定編碼。

沒有指定時 Python 用系統預設編碼：Linux 是 UTF-8，Windows 常是 cp1252／cp950。
build.py 曾因此在 Windows 上寫 flows.json 到一半崩潰，留下空檔。
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILES = sorted([*(ROOT / "pipeline").glob("*.py"), *(ROOT / "tools").glob("*.py")])


def _mode(call: ast.Call) -> str:
    if len(call.args) > 1 and isinstance(call.args[1], ast.Constant):
        return str(call.args[1].value)
    for k in call.keywords:
        if k.arg == "mode" and isinstance(k.value, ast.Constant):
            return str(k.value.value)
    return "r"


def text_io_without_encoding(src: str) -> list[str]:
    bad = []
    for n in ast.walk(ast.parse(src)):
        if not isinstance(n, ast.Call):
            continue
        kw = {k.arg for k in n.keywords}
        if "encoding" in kw:
            continue
        f = n.func
        if isinstance(f, ast.Attribute) and f.attr in ("read_text", "write_text"):
            bad.append(f"{n.lineno}: .{f.attr}()")
        elif isinstance(f, ast.Name) and f.id == "open" and "b" not in _mode(n):
            bad.append(f"{n.lineno}: open(mode={_mode(n)!r})")
        elif isinstance(f, ast.Attribute) and f.attr == "open":
            # Path.open()：沒有參數，或第一個位置參數是模式字串（ZipFile.open(名稱) 之類不算）
            first = n.args[0] if n.args else None
            if first is None:
                m = next((str(k.value.value) for k in n.keywords
                          if k.arg == "mode" and isinstance(k.value, ast.Constant)), "r")
            elif isinstance(first, ast.Constant) and isinstance(first.value, str) and set(first.value) <= set("rwxabt+"):
                m = first.value
            else:
                continue
            if "b" not in m:
                bad.append(f"{n.lineno}: .open(mode={m!r})")
    return bad


def test_detector_flags_missing_encoding():
    src = "p.write_text(s)\np.read_text()\nopen('a','w')\np.open('w')\n"
    assert len(text_io_without_encoding(src)) == 4
    ok = "p.write_text(s, encoding='utf-8')\nopen('a','rb')\np.open('wb')\nopen('a', encoding='utf-8')\n"
    assert text_io_without_encoding(ok) == []


@pytest.mark.parametrize("path", FILES, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_text_file_io_specifies_encoding(path):
    bad = text_io_without_encoding(path.read_text(encoding="utf-8"))
    assert bad == [], f"{path.relative_to(ROOT)} 的文字讀寫沒有指定 encoding：{bad}"
